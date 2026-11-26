"""Citation checks: is each quote really on the cited page, and is each financial number printed there?

This is what stops a wrong or invented figure reaching the template unnoticed.
"""
from __future__ import annotations

from rapidfuzz import fuzz

from engine.pdftext import normalise

QUOTE_PASS = 90  # partial-ratio score; set with the memo-extraction skill


def _pages(texts: dict[str, list[str]], doc: str) -> list[str]:
    return [normalise(t) for t in texts.get(doc, [])]


def check_quote(texts: dict[str, list[str]], doc: str, page: int | None, quote: str) -> dict:
    pages = _pages(texts, doc)
    q = normalise(quote or "")
    if not q:
        return {"status": "NO_QUOTE", "score": 0}
    if page and 1 <= page <= len(pages):
        s = fuzz.partial_ratio(q, pages[page - 1])
        if s >= QUOTE_PASS:
            return {"status": "PASS", "score": round(s)}
    best = max(((fuzz.partial_ratio(q, p), i + 1) for i, p in enumerate(pages)), default=(0, None))
    if best[0] >= QUOTE_PASS:
        return {"status": "WRONG_PAGE", "score": round(best[0]), "found_on": best[1]}
    return {"status": "NOT_FOUND", "score": round(best[0])}


def number_forms(x: float) -> list[str]:
    n = abs(x)
    s = f"{n:,.0f}" if float(n).is_integer() else f"{n:,}"
    return [s, s.replace(",", "")]


def check_number(texts: dict[str, list[str]], doc: str, page: int, value: float | None) -> str:
    """PASS if the printed number appears on the cited page or the next one (tables can run over a page)."""
    if value is None:
        return "NULL"
    pages = texts.get(doc, [])
    window = " ".join(pages[max(page - 1, 0): page + 1]) if pages else ""
    return "PASS" if any(f in window for f in number_forms(value)) else "NOT_ON_PAGE"


def run(extraction: dict, texts: dict[str, list[str]]) -> dict:
    facts_out = []
    for f in extraction.get("facts", []):
        r = check_quote(texts, f.get("doc", "MEMO"), f.get("page"), f.get("quote", ""))
        facts_out.append({"key": f["key"], "item": f.get("item"), **r})
    numbers_out = []
    tables = [("FS", st, extraction["financials"].get(st, [])) for st in ("income_statement", "balance_sheet", "cash_flow")]
    tables.append(("MEMO", "memo_selected_financials", extraction.get("memo_selected_financials", [])))
    for doc, st, rows in tables:
        for row in rows:
            for i, v in enumerate(row["values"]):
                if isinstance(v, (int, float)) and abs(v) < 1 and v != 0:
                    continue  # ratios printed as % (e.g. 0.44) are checked by tie-out instead
                st_num = check_number(texts, doc, row["page"], v)
                if st_num == "NOT_ON_PAGE" and doc == "FS" and isinstance(v, (int, float)):
                    st_num = check_number(texts, doc, row["page"], v * 100) if abs(v) < 100 else st_num
                numbers_out.append({"table": st, "label": row["label"], "col": i, "value": v, "page": row["page"], "status": st_num})
    q_total = len(facts_out)
    q_ok = sum(1 for r in facts_out if r["status"] == "PASS")
    n_total = sum(1 for r in numbers_out if r["status"] != "NULL")
    n_ok = sum(1 for r in numbers_out if r["status"] == "PASS")
    return {
        "facts": facts_out, "numbers": numbers_out,
        "summary": {"quotes_total": q_total, "quotes_verified": q_ok,
                    "numbers_total": n_total, "numbers_verified": n_ok},
    }
