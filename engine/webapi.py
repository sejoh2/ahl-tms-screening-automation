"""Routes for the web app (engine/web). The web app is the front door for analysts:
upload a deal, follow a run, read the results, download the workbook, resume a failed run, check system health.

New screenings are handed to the n8n workflow through its webhook, so n8n stays the orchestrator.

  GET  /                          web app
  GET  /api/health                engine, n8n, template and (optionally) Gemini model status
  GET  /api/runs                  every run, newest first, with status and headline metrics
  GET  /api/runs/{id}             everything the run page shows
  POST /api/screenings            multipart memo + financials -> starts the n8n workflow, returns run_id
  POST /api/runs/{id}/resume      continue a failed run from its last saved stage (background)
"""
from __future__ import annotations

import asyncio
import json
import os
import threading
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from engine import __version__, auth, config, gemini, pipeline
from engine.extraction import STATEMENTS, build_financials

WEB = Path(__file__).parent / "web"
DIST = Path(__file__).parent / "app_dist"   # built by frontend/ (npm run build)
N8N_URL = os.environ.get("N8N_URL", "http://n8n:5678")
N8N_WEBHOOK = os.environ.get("N8N_WEBHOOK_URL", N8N_URL + "/webhook/ahl-screening")
_resuming: set[str] = set()


def _read(run_id: str, name: str):
    f = pipeline.run_dir(run_id) / name
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def _status(meta: dict) -> str:
    if meta.get("status"):
        return meta["status"]
    return "RUNNING"


def _summary(meta: dict) -> dict:
    m = meta.get("metrics") or {}
    checks = m.get("checks") or {}
    started, finished = meta.get("started_utc"), meta.get("finished_utc")
    return {
        "run_id": meta["run_id"], "company": meta.get("company"), "status": _status(meta), "stage": meta.get("stage"),
        "started_utc": started, "finished_utc": finished,
        "score": m.get("overall_score"), "band": m.get("band"), "score_down_one": m.get("score_judgement_down_one"),
        "fail_by_severity": checks.get("fail_by_severity"), "quotes_verified": m.get("quotes_verified"),
        "numbers_verified": m.get("numbers_verified"),
        "models": sorted({c.get("model") for c in meta.get("llm_calls", []) if c.get("model")}),
        "failed_stage": meta.get("failed_stage"), "error": meta.get("error"), "has_output": bool(meta.get("output")),
    }


def mount(app: FastAPI) -> None:
    auth.install(app)
    app.mount("/static", StaticFiles(directory=WEB), name="static")          # login page assets
    if (DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")   # React build

    def spa():
        # The React app handles its own routes; serve its shell for each of them.
        if (DIST / "index.html").exists():
            return FileResponse(DIST / "index.html")
        return HTMLResponse("<p>The web app is not built. Run <code>cd frontend && npm ci && npm run build</code>, or use Docker.</p>", 503)

    for path in ("/", "/new", "/system"):
        app.add_api_route(path, spa, include_in_schema=False)
    app.add_api_route("/runs/{run_id}", spa, include_in_schema=False, methods=["GET"])

    @app.get("/favicon.svg", include_in_schema=False)
    def favicon():
        return FileResponse(WEB / "favicon.svg")

    @app.get("/login", include_in_schema=False)
    def login_page():
        if not auth.enabled():
            return RedirectResponse("/")
        return FileResponse(WEB / "login.html")

    @app.get("/api/health")
    def health(probe: bool = False):
        n8n_ok, n8n_detail = False, ""
        try:
            with urllib.request.urlopen(N8N_URL + "/healthz", timeout=3) as r:
                n8n_ok = r.status == 200
        except Exception as e:  # noqa: BLE001
            n8n_detail = type(e).__name__
        runs = [_summary(m) for m in _all_meta()]
        out = {
            "engine": {"ok": True, "version": __version__},
            "n8n": {"ok": n8n_ok, "url": os.environ.get("N8N_PUBLIC_URL", "http://localhost:5678").rstrip("/"), "detail": n8n_detail},
            "template": {"sha256": config.field_map()["template"]["sha256"][:12], "file": config.field_map()["template"]["file"]},
            "models": gemini.models(),
            "runs": {"total": len(runs), "failed": sum(r["status"] == "FAILED" for r in runs),
                     "needs_review": sum(r["status"] == "NEEDS_REVIEW" for r in runs),
                     "ready": sum(r["status"] == "READY" for r in runs),
                     "running": sum(r["status"] in ("RUNNING", "RESUMED") for r in runs)},
        }
        if probe:
            model, probes = gemini.pick_model(ttl=0)
            out["gemini"] = {"selected": model, "probes": probes}
        return out

    @app.get("/api/runs")
    def list_runs():
        return [_summary(m) for m in _all_meta()]

    @app.get("/api/runs/{run_id}")
    def run_detail(run_id: str):
        meta = _read(run_id, "run.json")
        if not meta:
            raise HTTPException(404, "unknown run")
        out = {"summary": _summary(meta), "meta": {k: meta.get(k) for k in (
            "inputs", "timings_ms", "llm_calls", "model_probe", "stage_log", "resumed_utc", "n8n_execution_id",
            "fallback_facts", "fallback_financials", "fallback_judgement", "metrics", "warnings", "output")},
            "stages": pipeline.STAGES}
        checks = _read(run_id, "checks.json")
        if checks:
            out["checks"] = checks
        for name in ("scores", "header", "dd", "sensitivity", "populate_report"):
            data = _read(run_id, f"{name}.json")
            if data is not None:
                out[name] = data
        ex = _read(run_id, "extraction.json")
        cit = _read(run_id, "citations.json")
        if ex:
            status = {(c["key"], c.get("item")): c for c in (cit or {}).get("facts", [])}
            out["facts"] = [{**f, "check": status.get((f["key"], f.get("item")), {}).get("status")} for f in ex.get("facts", [])]
            out["not_found"] = ex.get("not_found", [])
            fin = build_financials(ex)
            out["financials"] = {"years": fin.years, "units": ex["financials"].get("units", {}).get("value"),
                                 "statements": {st: [{"key": k, "label": fin.sources[f"{st}.{k}"]["label"], "values": v,
                                                      "page": fin.sources[f"{st}.{k}"]["page"]}
                                                     for k, v in fin.lines[st].items()] for st in STATEMENTS}}
        if cit:
            out["citations"] = cit["summary"]
        out["rubric"] = _rubric()
        return out

    @app.post("/api/screenings")
    async def start_screening(memo: UploadFile = File(...), financials: UploadFile = File(...)):
        if auth.demo_mode():
            raise HTTPException(403, "This is a read-only demo. New screenings run on the full local system.")
        m, f = await memo.read(), await financials.read()
        if not m.startswith(b"%PDF") or not f.startswith(b"%PDF"):
            raise HTTPException(400, "Both files must be PDFs")
        body, ctype = _multipart({"memo": (memo.filename or "memo.pdf", m), "financials": (financials.filename or "financials.pdf", f)})
        req = urllib.request.Request(N8N_WEBHOOK, data=body, headers={"Content-Type": ctype}, method="POST")

        def send():
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read() or b"{}")
        try:
            # Run in a worker thread: n8n calls this engine back (POST /runs) before it answers,
            # so a blocking call on the event loop would deadlock until the timeout.
            resp = await asyncio.to_thread(send)
        except urllib.error.HTTPError as e:
            raise HTTPException(502, f"n8n returned HTTP {e.code}. Is the workflow published?") from e
        except Exception as e:  # noqa: BLE001
            raise HTTPException(503, f"n8n is not reachable ({type(e).__name__}). If it was asleep it is starting now; try again in a minute. Locally: docker compose up -d.") from e
        if not resp.get("run_id"):
            raise HTTPException(502, f"n8n did not return a run id: {str(resp)[:200]}")
        return {"run_id": resp["run_id"]}

    @app.post("/api/runs/{run_id}/resume")
    def resume(run_id: str):
        if auth.demo_mode():
            raise HTTPException(403, "This is a read-only demo.")
        meta = _read(run_id, "run.json")
        if not meta:
            raise HTTPException(404, "unknown run")
        if meta.get("status") != "FAILED":
            raise HTTPException(409, f"run is {_status(meta)}, only FAILED runs can be resumed")
        if run_id in _resuming:
            raise HTTPException(409, "already resuming")
        _resuming.add(run_id)

        def work():
            try:
                pipeline.resume(run_id)
            except Exception:  # noqa: BLE001  (resume() records the failure in run.json and the log)
                pass
            finally:
                _resuming.discard(run_id)

        threading.Thread(target=work, daemon=True).start()
        return {"resuming": run_id}


def _all_meta() -> list[dict]:
    out = []
    if pipeline.RUNS.exists():
        for d in pipeline.RUNS.iterdir():
            f = d / "run.json"
            if d.name.startswith("n8n-exec-") or not f.exists():
                continue
            try:
                m = json.loads(f.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            m.setdefault("run_id", d.name)
            out.append(m)
    return sorted(out, key=lambda m: m.get("started_utc") or "", reverse=True)


def _rubric() -> dict:
    from engine import scoring
    return {str(r["row"]): {"item": r["item"], "question": r["question"], "guide": r["guide"]} for r in scoring.rubric_rows()}


def _multipart(files: dict[str, tuple[str, bytes]]) -> tuple[bytes, str]:
    boundary = "----tms" + uuid.uuid4().hex
    parts = []
    for field, (name, data) in files.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{name}"\r\n'
                     f"Content-Type: application/pdf\r\n\r\n".encode() + data + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"
