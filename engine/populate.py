"""Populate AHL's TMS template from verified data. Mapping: config/field_map.yaml. Writer: engine/populate_xml.py."""
from __future__ import annotations

import datetime as dt
import hashlib
import re

from engine import config
from engine.extraction import Facts, Financials
from engine.populate_xml import Workbook, integrity

FO, TMS, CUR = "Financial Overview", "TMS Assessment", "Currency Data"
SEV_ORDER = {"High": 0, "Medium": 1, "Low": 2, None: 3}


def _eval(expr: str, fin: Financials, year: str, extra: dict) -> float:
    """Evaluate 'a + b - c' over canonical lines (missing lines count as 0)."""
    total, sign = 0.0, 1
    for tok in re.findall(r"[+-]|[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?", expr):
        if tok in "+-":
            sign = 1 if tok == "+" else -1
            continue
        val = float(tok) if tok[0].isdigit() else extra.get(tok, {}).get(year, fin.z(tok, year))
        total += sign * val
        sign = 1
    return total


def fill(template: bytes, fin: Financials, facts: Facts, checks: dict, scores: dict[int, dict],
         header: dict[str, dict], dd: list[str], citations: dict, run_meta: dict, sensitivity: dict) -> tuple[bytes, dict]:
    fm = config.field_map()
    if hashlib.sha256(template).hexdigest() != fm["template"]["sha256"]:
        raise ValueError("Template differs from the version field_map.yaml was built for. Re-map before populating.")
    wb = Workbook(template)

    # ---- Financial Overview -----------------------------------------------------------------------------------
    wb.set(FO, fm["currency_cell"]["cell"], fm["currency_cell"]["value"], "Accounts prepared in USD (Memo p.2)")
    years = fm["years"]
    for ref in fm["year_header_cells"]:
        col = re.match(r"[A-Z]+", ref).group()
        wb.set(FO, ref, int(years[col][:4]), "Year (numeric, used by FX lookup)" + ("; budget" if years[col].endswith("F") else ""))
    for ref, y in fm["year_end_date_cells"].items():
        wb.set(FO, ref, dt.date(int(y[:4]), 12, 31), "Financial year end 31 December")

    recon = {}
    for y in fin.years:
        built = sum(fin.z(k, y) for k in ("gross_profit", "other_income", "selling", "gna", "tech", "ecl"))
        recon[y] = fin.z("ebitda", y) - built
    extra = {"ebitda_reconciling_item": recon}
    for item in fm["financial_overview"]:
        for col, y in years.items():
            wb.set(FO, f"{col}{item['row']}", _eval(item["expr"], fin, y, extra), item.get("note", item["expr"]))
    oc = fm["opening_cash"]
    wb.set(FO, oc["cell"], fin.z(oc["line"], oc["year"]) or fin.z("cash", str(int(oc["year"]) - 1)), "Opening cash 2022 = closing cash 2021 (FS p.3-4)")

    debt_usd = header["B8"]["value"] or 0
    wb.set(FO, fm["ahl_facility"]["cell"], debt_usd / 1000, "AHL loan amount, USD '000 (template input 'Insert AHL Loan Amount'; L102 follows)")

    # ---- template fixes ----------------------------------------------------------------------------------------
    fixes = []
    for fx in fm["template_fixes"]:
        if "find" in fx:
            for ref in fx["cells"]:
                f = wb.get_formula(fx["sheet"], ref)
                wb.set(fx["sheet"], ref, "=" + f.replace(fx["find"], fx["replace"]), fx["reason"])
            fixes.append((fx["sheet"], ", ".join(fx["cells"]), fx["reason"]))
        elif "formula" in fx:
            for ref in fx["cells"]:
                wb.set(fx["sheet"], ref, "=" + fx["formula"], fx["reason"])
            fixes.append((fx["sheet"], ", ".join(fx["cells"]), fx["reason"]))
        elif "values" in fx:
            for ref, v in fx["values"].items():
                wb.set(fx["sheet"], ref, v, fx["reason"])
            fixes.append((fx["sheet"], ", ".join(fx["values"]), fx["reason"]))
        elif "data_validation_sqref" in fx:
            ok = wb.set_dv_sqref(fx["sheet"], fx["data_validation_sqref"]["from"], fx["data_validation_sqref"]["to"])
            fixes.append((fx["sheet"], fx["data_validation_sqref"]["to"], fx["reason"] + ("" if ok else " (NOT APPLIED: range not found)")))
    wb.full_calc_on_load()
    fixes.append(("Workbook", "calcPr", "Full recalculation on open; stale calcChain removed"))
    for np_ in fm.get("not_populated", []):
        fixes.append((np_["sheet"], np_["cells"], "Not populated: " + np_["reason"]))

    # ---- TMS Assessment -------------------------------------------------------------------------------------------
    for ref, h in header.items():
        wb.set(TMS, ref, h["value"], "header field")
        if h.get("comment"):
            c_ref = "C" + ref[1:] if ref.startswith("B") and ref != "B3" else None
            if c_ref and ref not in ("B5", "B15"):
                wb.set(TMS, c_ref, h["comment"], "comment")
    for row, s in sorted(scores.items()):
        wb.set(TMS, f"D{row}", s["score"], f"{s['type']} score")
        tag = "" if s["type"] == "Rule" else "DRAFT (analyst to confirm). "
        wb.set(TMS, f"E{row}", tag + s["comment"], "evidence")
    start = 49
    wb.set(TMS, f"A{start}", "KEY DD AREAS (generated from failed checks; see 'Exceptions & Sources')", "DD header")
    for i, item in enumerate(dd, 1):
        wb.set(TMS, f"A{start + i}", f"{i}. {item}", "DD item")

    # ---- added sheets ----------------------------------------------------------------------------------------------
    st = wb.add_styles()
    _exceptions_sheet(wb, st, checks, fixes, citations, run_meta, sensitivity, header, scores)
    _source_sheet(wb, st, fin)

    out = wb.to_bytes()
    integ = integrity(template, out)
    if not integ["ok"]:
        raise RuntimeError(f"Template integrity check failed: {integ}")
    return out, {"cells_written": len(wb.changes), "changes": wb.changes, "template_fixes": fixes, "integrity": integ}


def _exceptions_sheet(wb, st, checks, fixes, citations, meta, sens, header, scores):
    rows, rs = [], {}

    def add(row, style=None):
        if style is not None:
            rs[len(rows)] = style
        rows.append(row)

    add(["Exceptions & Sources"], st["title"])
    add([f"Run {meta['run_id']} | status {meta['status']} | generated {meta['generated_utc']} UTC | model {meta.get('model', 'n/a')}"])
    add(["DRAFT for analyst review. Scores marked DRAFT are model suggestions; every figure below links to its source page. Financial Overview values are USD '000."])
    add([])
    s = sens["as_populated"]
    add(["Score summary", "Overall", "Team", "Business model", "Scale", "Band"], st["header"])
    for name, v in [("As populated", sens["as_populated"]), ("Judgement rows one notch lower", sens["judgement_down_one"]), ("Rule-based rows only", sens["rule_rows_only"])]:
        add([name, f"{v['score']:.0%}", f"{v['sections']['team']:.0%}", f"{v['sections']['business']:.0%}", f"{v['sections']['scale']:.0%}", v["band"]])
    add([])
    add(["1. Exceptions (failed checks, High first)", "Check", "Year", "Finding and next step", "Source"], st["header"])
    res = sorted([r for r in checks["results"] if r["status"] in ("FAIL", "INFO")], key=lambda r: (SEV_ORDER.get(r["severity"]), r["id"], r["year"]))
    for r in res:
        add([r["severity"] if r["status"] == "FAIL" else f"Info ({r['severity']})", r["id"], r["year"], r["message"], ", ".join(r["sources"])])
    add([])
    sm = checks["summary"]
    add([f"Checks run: {sm['pass'] + sm['fail'] + sm['skipped'] + sm['info']} | passed {sm['pass']} | failed {sm['fail']} (High {sm['fail_by_severity']['High']}, Medium {sm['fail_by_severity']['Medium']}, Low {sm['fail_by_severity']['Low']}) | info {sm['info']} | skipped {sm['skipped']}"])
    add([])
    add(["2. Changes made to the template", "Sheet", "Cells", "Reason"], st["header"])
    for sheet, cells, reason in fixes:
        add(["Template fix", sheet, cells, reason])
    add([])
    add(["3. Citation checks", "Verified", "Total", "Rule"], st["header"])
    cs = citations["summary"]
    add(["Quotes found on the cited page", cs["quotes_verified"], cs["quotes_total"], "Fuzzy match >= 90 against the PDF text of that page"])
    add(["Financial numbers printed on the cited page", cs["numbers_verified"], cs["numbers_total"], "Exact number found on the cited page or the next"])
    add([])
    add(["4. TMS fields and scores", "Cell", "Value", "Basis and source"], st["header"])
    for ref, h in header.items():
        add(["Header", f"TMS Assessment!{ref}", h["value"], h.get("comment", "")])
    for row, sc in sorted(scores.items()):
        add([sc["type"], f"TMS Assessment!D{row}", "blank" if sc["score"] is None else sc["score"], sc["comment"]])
    wb.add_sheet("Exceptions & Sources", rows, [24, 14, 10, 110, 22], styles={3: st["wrap"]}, row_styles=rs)


def _source_sheet(wb, st, fin: Financials):
    rows = [["Source Extract (FS as extracted, USD '000; all years incl. 2021)"], [], ["Statement", "Line (as printed)", *fin.years, "FS page"]]
    rs = {0: st["title"], 2: st["header"]}
    for stmt in ("income_statement", "balance_sheet", "cash_flow"):
        for key, vals in fin.lines[stmt].items():
            src = fin.sources[f"{stmt}.{key}"]
            rows.append([stmt.replace("_", " ").title(), src["label"], *["" if v is None else v for v in vals], src["page"]])
    wb.add_sheet("Source Extract", rows, [18, 46] + [10] * len(fin.years) + [8], row_styles=rs)
