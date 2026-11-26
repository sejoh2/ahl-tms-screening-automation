"""The screening run, stage by stage. Used by the CLI, the HTTP API (called from n8n) and the tests.

Each stage writes its artefact to output/runs/<run_id>/ so any run can be inspected or resumed.
Stages: intake -> extract -> verify -> judge -> populate. See .claude/skills/tms-screening/SKILL.md.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from engine import __version__, citations, config, gemini, pdftext, populate, schema, scoring, tieout
from engine.extraction import Facts, build_financials, revenue_mix

RUNS = config.OUTPUT / "runs"


def run_dir(run_id: str) -> Path:
    d = RUNS / run_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def _save(run_id: str, name: str, data) -> None:
    (run_dir(run_id) / name).write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


def _load(run_id: str, name: str):
    return json.loads((run_dir(run_id) / name).read_text(encoding="utf-8"))


# ---- stage 1: intake ---------------------------------------------------------------------------------------------
STAGES = ["uploaded", "extracting", "verifying", "drafting_scores", "writing", "done"]


def stage(run_id: str, name: str) -> None:
    """Record the current stage and when it started (read by the web app for live progress)."""
    m = _load(run_id, "run.json")
    m["stage"] = name
    m.setdefault("stage_log", []).append({"stage": name, "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
    _save(run_id, "run.json", m)


def intake(memo: bytes, fs: bytes, n8n_execution_id: str | None = None) -> dict:
    h = pdftext.sha256(memo)
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + h[:8]
    texts = {"MEMO": pdftext.page_texts(memo), "FS": pdftext.page_texts(fs)}
    d = run_dir(run_id)
    (d / "memo.pdf").write_bytes(memo)
    (d / "financials.pdf").write_bytes(fs)
    meta = {"run_id": run_id, "engine_version": __version__, "schema_version": schema.SCHEMA_VERSION,
            "started_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "inputs": {"memo_sha256": h, "fs_sha256": pdftext.sha256(fs),
                       "memo_pages": len(texts["MEMO"]), "fs_pages": len(texts["FS"]),
                       "text_layer_ok": pdftext.is_text_pdf(texts["MEMO"]) and pdftext.is_text_pdf(texts["FS"])},
            "timings_ms": {}, "llm_calls": [], "n8n_execution_id": n8n_execution_id,
            "stage": "extracting", "stage_log": [{"stage": "uploaded", "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")},
                                                 {"stage": "extracting", "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}]}
    if not meta["inputs"]["text_layer_ok"]:
        meta["warnings"] = ["A PDF has pages with almost no text layer (scanned?). Quote checks will fail; OCR first."]
    _save(run_id, "texts.json", texts)
    _save(run_id, "run.json", meta)
    return meta


# ---- stage 2: extraction -------------------------------------------------------------------------------------------
def extraction_requests(run_id: str) -> dict:
    d = run_dir(run_id)
    memo, fs = (d / "memo.pdf").read_bytes(), (d / "financials.pdf").read_bytes()
    return {"facts": gemini.extraction_request(memo, fs, "facts"), "financials": gemini.extraction_request(memo, fs, "financials")}


def save_extraction(run_id: str, facts_part: dict, fin_part: dict, metas: list[dict] | None = None) -> dict:
    ex = {**facts_part, **fin_part}
    _save(run_id, "extraction.json", ex)
    meta = _load(run_id, "run.json")
    meta["llm_calls"] += metas or []
    _save(run_id, "run.json", meta)
    stage(run_id, "verifying")
    return ex


def extract(run_id: str) -> dict:
    t = time.time()
    reqs = extraction_requests(run_id)
    with ThreadPoolExecutor(2) as pool:
        (f_part, f_meta), (n_part, n_meta) = pool.map(gemini.call, [reqs["facts"], reqs["financials"]])
    ex = save_extraction(run_id, f_part, n_part, [dict(f_meta, call="extract_facts"), dict(n_meta, call="extract_financials")])
    _timing(run_id, "extract", t)
    return ex


# ---- stage 3: verification + rule scores ---------------------------------------------------------------------------
def verify(run_id: str) -> dict:
    t = time.time()
    ex, texts = _load(run_id, "extraction.json"), _load(run_id, "texts.json")
    fin, facts = build_financials(ex), Facts(ex)
    cit = citations.run(ex, texts)
    country = facts.text("company.countries_operating") or None
    debt = sum((r.get("amount") or {}).get("value_number") or 0 for r in facts.records("funding.use_of_proceeds")
               if "debt" in ((r.get("instrument") or {}).get("value_text") or "").lower()) or None
    checks = tieout.run(fin, facts, ex, revenue_mix(ex), country, debt)
    for r in cit["facts"] + cit["numbers"]:
        if r["status"] not in ("PASS", "NULL"):
            checks["results"].append({"id": "CIT-01", "year": "", "expected": None, "actual": None, "diff": None, "status": "FAIL",
                                      "severity": "High", "sources": [], "message": f"Citation not verified: {r.get('key') or r.get('label')} ({r['status']}). Check the value against the PDF before use."})
    rules = scoring.rule_scores(fin, facts, checks)
    _save(run_id, "citations.json", cit)
    _save(run_id, "checks.json", checks)
    _save(run_id, "rule_scores.json", rules)
    if fin.unmatched:
        checks["results"].append({"id": "MAP-01", "year": "", "status": "INFO", "severity": "Low", "sources": [], "expected": None, "actual": None, "diff": None,
                                  "message": f"Statement lines not mapped to the template: {fin.unmatched}"})
    _timing(run_id, "verify", t)
    stage(run_id, "drafting_scores")
    return {"checks": checks["summary"], "citations": cit["summary"], "rule_scores": rules}


def judgement_request(run_id: str) -> dict:
    ex, checks, rules = _load(run_id, "extraction.json"), _load(run_id, "checks.json"), _load(run_id, "rule_scores.json")
    rub = [r for r in scoring.rubric_rows() if r["row"] in schema.JUDGEMENT_ROWS]
    computed = {"rule_scores": rules, "metrics": checks["metrics"],
                "failed_checks": [{k: x[k] for k in ("id", "year", "severity", "message")} for x in checks["results"]
                                  if x["status"] == "FAIL" and x["severity"] == "High"]}
    return gemini.judgement_request(rub, {"facts": ex["facts"], "not_found": ex.get("not_found", [])}, computed)


# ---- stage 4: judgement --------------------------------------------------------------------------------------------
def save_judgement(run_id: str, judgement: dict, meta: dict | None = None) -> dict:
    _save(run_id, "judgement.json", judgement)
    stage(run_id, "writing")
    if meta:
        m = _load(run_id, "run.json")
        m["llm_calls"].append(dict(meta, call="judgement"))
        _save(run_id, "run.json", m)
    return judgement


def judge(run_id: str) -> dict:
    t = time.time()
    j, meta = gemini.call(judgement_request(run_id))
    save_judgement(run_id, j, meta)
    _timing(run_id, "judge", t)
    return j


def merge_judgement(judgement: dict, texts: dict) -> dict[int, dict]:
    out = {}
    for r in judgement.get("rows", []):
        row = r.get("row")
        if row not in schema.JUDGEMENT_ROWS:
            continue
        score = r.get("score")
        score = score if score in (1, 2, 3) else None
        cites, unverified = [], 0
        for e in r.get("evidence", []):
            ok = citations.check_quote(texts, e.get("doc", "MEMO"), e.get("page"), e.get("quote", ""))["status"] == "PASS"
            unverified += 0 if ok else 1
            cites.append(f"{'Memo' if e.get('doc') == 'MEMO' else 'FS'} p.{e.get('page')}")
        comment = (r.get("basis", "").strip() + (f" Source: {', '.join(dict.fromkeys(cites))}." if cites else " No source cited.")
                   + (f" Would change: {r['would_change'].strip()}" if r.get("would_change") else "")
                   + (f" [{unverified} quote(s) not found on the cited page]" if unverified else ""))
        if score is None:
            comment = "Blank (no information in the documents). " + comment
        out[row] = {"score": score, "type": "Judgement", "comment": comment, "unverified_quotes": unverified}
    return out


# ---- stage 5: populate ---------------------------------------------------------------------------------------------
def finish(run_id: str) -> dict:
    t = time.time()
    ex, texts = _load(run_id, "extraction.json"), _load(run_id, "texts.json")
    checks, cit = _load(run_id, "checks.json"), _load(run_id, "citations.json")
    judgement = _load(run_id, "judgement.json")
    fin, facts = build_financials(ex), Facts(ex)
    rules = {int(k): v for k, v in _load(run_id, "rule_scores.json").items()}
    scores = {**scoring.apply_caps(merge_judgement(judgement, texts), scoring.evidence_caps(facts)), **rules}
    header = scoring.header_fields(fin, facts, checks, judgement)
    dd = scoring.dd_items(checks, [{"row": r, **s} for r, s in scores.items() if s["type"] == "Judgement"])
    sens = scoring.sensitivity(scores)
    high = checks["summary"]["fail_by_severity"]["High"] + sum(1 for r in checks["results"] if r["id"] == "CIT-01")
    meta = _load(run_id, "run.json")
    status = "NEEDS_REVIEW" if high else "READY"
    model = ", ".join(sorted({c.get("model", "") for c in meta["llm_calls"] if c.get("model")})) or "replay"
    run_meta = {"run_id": run_id, "status": status, "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), "model": model}
    template = (config.ROOT / config.field_map()["template"]["file"]).read_bytes()
    xlsx, report = populate.fill(template, fin, facts, checks, scores, header, dd, cit, run_meta, sens)
    name = f"{(facts.text('company.name') or 'Company').replace(' ', '_')}_TMS_Screening_{run_id[:8]}.xlsx"
    (run_dir(run_id) / name).write_bytes(xlsx)
    _write_exceptions_csv(run_id, checks)
    _save(run_id, "populate_report.json", {k: v for k, v in report.items() if k != "changes"})
    _save(run_id, "scores.json", {str(k): v for k, v in sorted(scores.items())})
    _save(run_id, "header.json", header)
    _save(run_id, "dd.json", dd)
    _save(run_id, "sensitivity.json", sens)
    _save(run_id, "cell_changes.json", report["changes"])
    _timing(run_id, "populate", t)

    meta = _load(run_id, "run.json")
    cs = cit["summary"]
    expected = len(schema.fact_keys())
    found_keys = {f["key"] for f in ex["facts"]}
    meta.update({
        "finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "status": status, "output": name,
        "stage": "done", "company": facts.text("company.name"),
        "metrics": {
            "fact_key_coverage": round(len(found_keys & set(schema.fact_keys())) / expected, 3),
            "quotes_verified": f"{cs['quotes_verified']}/{cs['quotes_total']}",
            "numbers_verified": f"{cs['numbers_verified']}/{cs['numbers_total']}",
            "checks": checks["summary"], "judgement_unverified_quotes": sum(s.get("unverified_quotes", 0) for s in scores.values()),
            "overall_score": sens["as_populated"]["score"], "band": sens["as_populated"]["band"],
            "score_judgement_down_one": sens["judgement_down_one"]["score"],
            "template_integrity": report["integrity"]["ok"], "cells_written": report["cells_written"],
            "llm_tokens": sum(c.get("tokens") or 0 for c in meta["llm_calls"]),
        },
    })
    _save(run_id, "run.json", meta)
    _append_log(meta)
    return meta


def _write_exceptions_csv(run_id: str, checks: dict) -> None:
    with open(run_dir(run_id) / "exceptions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["severity", "status", "check", "year", "expected", "actual", "message", "sources"])
        for r in sorted(checks["results"], key=lambda r: ({"High": 0, "Medium": 1, "Low": 2}.get(r["severity"], 3), r["id"])):
            if r["status"] in ("FAIL", "INFO"):
                w.writerow([r["severity"], r["status"], r["id"], r["year"], r["expected"], r["actual"], r["message"], "; ".join(r["sources"])])


def note(run_id: str, key: str, value) -> None:
    m = _load(run_id, "run.json")
    m[key] = value
    _save(run_id, "run.json", m)


def _timing(run_id: str, stage: str, t0: float) -> None:
    m = _load(run_id, "run.json")
    m["timings_ms"][stage] = int((time.time() - t0) * 1000)
    _save(run_id, "run.json", m)


def _append_log(meta: dict) -> None:
    config.LOGS.mkdir(exist_ok=True)
    line = {k: meta.get(k) for k in ("run_id", "started_utc", "finished_utc", "status", "output", "timings_ms", "metrics")}
    line["models"] = sorted({c.get("model") for c in meta.get("llm_calls", []) if c.get("model")})
    with open(config.LOGS / "runs.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(line, default=str) + "\n")


def run_for_execution(execution_id: str) -> str | None:
    """Find the run created by an n8n execution (the error workflow only knows the execution id)."""
    for d in sorted(RUNS.glob("*"), reverse=True):
        f = d / "run.json"
        if f.exists():
            try:
                if str(json.loads(f.read_text(encoding="utf-8")).get("n8n_execution_id")) == str(execution_id):
                    return d.name
            except json.JSONDecodeError:
                continue
    return None


def fail(run_id: str, stage: str, error: str) -> None:
    """Record a failed run (called by the n8n error workflow and the CLI)."""
    if run_id.startswith("n8n-exec-"):
        run_id = run_for_execution(run_id.removeprefix("n8n-exec-")) or run_id
    try:
        meta = _load(run_id, "run.json")
    except FileNotFoundError:
        meta = {"run_id": run_id}
    meta.update({"status": "FAILED", "failed_stage": stage, "error": error[:500],
                 "finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
    if run_id:
        _save(run_id, "run.json", meta)
    _append_log(meta)


def resume(run_id: str) -> dict:
    """Continue a run from its last completed stage (e.g. after a Gemini outage). Re-uses saved artefacts,
    so no extraction quota is spent twice."""
    d = run_dir(run_id)
    if not (d / "memo.pdf").exists():
        raise FileNotFoundError(f"no intake for run {run_id}")
    meta = _load(run_id, "run.json")
    meta.pop("failed_stage", None), meta.pop("error", None)
    meta["status"] = "RESUMED"
    meta.setdefault("resumed_utc", []).append(dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
    _save(run_id, "run.json", meta)
    stage = "extract"
    try:
        if not (d / "extraction.json").exists():
            extract(run_id)
        stage = "verify"
        if not (d / "checks.json").exists():
            verify(run_id)
        stage = "judge"
        if not (d / "judgement.json").exists():
            judge(run_id)
        stage = "populate"
        return finish(run_id)
    except Exception as e:
        fail(run_id, stage, f"{type(e).__name__}: {e}")
        raise


def run_all(memo: bytes, fs: bytes, extraction: dict | None = None, judgement: dict | None = None) -> dict:
    meta = intake(memo, fs)
    rid = meta["run_id"]
    stage = "extract"
    try:
        if extraction:
            save_extraction(rid, extraction, {}, [{"call": "extract", "model": "replay"}])
        else:
            extract(rid)
        stage = "verify"
        verify(rid)
        stage = "judge"
        if judgement:
            save_judgement(rid, judgement, {"call": "judgement", "model": "replay"})
        else:
            judge(rid)
        stage = "populate"
        return finish(rid)
    except Exception as e:
        fail(rid, stage, f"{type(e).__name__}: {e}")
        raise
