"""Fill the TMS Assessment: header fields, rule-based scores (code) and judgement scores (model draft).

Rubric and rules: .claude/skills/tms-scoring-rubric/SKILL.md. AHL's guide text is read from the template itself.
"""
from __future__ import annotations

import warnings
from statistics import mean

import openpyxl

from engine import config, reference
from engine.extraction import Facts, Financials

RULE_ROWS = (26, 33, 34, 35, 36, 43)
SECTIONS = {"team": (range(23, 30), 0.35), "business": (range(32, 39), 0.50), "scale": (range(41, 45), 0.15)}
BANDS = [(0.50, "Do not proceed"), (0.70, "Monitor passively"), (1.01, "Actively cultivate relationship")]


def rubric_rows() -> list[dict]:
    """Row, item, key question and AHL guide text, straight from the template."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ws = openpyxl.load_workbook(config.ROOT / config.field_map()["template"]["file"], read_only=True)["TMS Assessment"]
    rows = []
    for r in list(range(23, 30)) + list(range(32, 39)) + list(range(41, 45)):
        a, b, c = (ws.cell(r, col).value for col in (1, 2, 3))
        rows.append({"row": r, "item": a, "question": b, "guide": c})
    return rows


def _band(x: float) -> str:
    return next(label for limit, label in BANDS if x < limit)


def rule_scores(fin: Financials, facts: Facts, checks: dict) -> dict[int, dict]:
    y = checks["metrics"]["latest_audited"]
    audited = [yy for yy in fin.years if not yy.upper().endswith("F")]
    out: dict[int, dict] = {}

    tenure = facts.get("team.team_tenure_years")
    if tenure and tenure.get("value_number") is not None:
        t = tenure["value_number"]
        out[26] = {"score": 3 if t > 2 else 1, "type": "Rule",
                   "comment": f"Rule: SLT together {t:.0f}+ years (> 2 years -> 3). Per memo, unverified ({Facts.cite(tenure)}). Would change if any SLT member joined in the last 2 years."}

    growth = [(fin.v("revenue", b) / fin.v("revenue", a) - 1) for a, b in zip(audited[-4:-1], audited[-3:])]
    g = mean(growth)
    out[33] = {"score": 1 if g < 0.10 else (3 if g > 0.30 else 2), "type": "Rule",
               "comment": f"Rule: L3Y average USD revenue growth {g:.1%} (> 30% -> 3). FS p.1: " +
                          ", ".join(f"{b} {x:.1%}" for b, x in zip(audited[-3:], growth)) + ". Accounts are in USD, so growth is in USD terms."}

    pbt = fin.v("pbt", y) * 1000
    out[34] = {"score": 1 if pbt < 500_000 else (2 if pbt < 3_000_000 else 3), "type": "Rule",
               "comment": f"Rule: audited {y} PBT ${pbt / 1e6:.1f}m (between $0.5m and $3m -> 2). FS p.1. Reaches 3 above $3m; the 2025 budget shows $2.15m."}

    pb01 = [r for r in checks["results"] if r["id"] == "PB-01" and r["year"] == y]
    gm = fin.v("gross_profit", y) / fin.v("revenue", y)
    if pb01 and pb01[0]["status"] == "FAIL":
        out[35] = {"score": None, "type": "Rule",
                   "comment": f"Blank (no reliable information). Lending is the primary revenue stream, so AHL's NIM test applies, but the implied {y} loan yield is {pb01[0]['actual']}% (check PB-01), so NIM can't be computed reliably. "
                              f"For reference, gross margin {gm:.0%} (FS p.1-2) would score 3 on the non-financial test. Needs revenue by stream and loan pricing."}
    else:
        out[35] = {"score": 1 if gm < 0.20 else (3 if gm > 0.40 else 2), "type": "Rule", "comment": f"Rule: gross margin {gm:.0%} ({y}, FS p.1)."}

    ce = checks["metrics"]["capital_efficiency_pct"]
    out[36] = {"score": 1 if ce < 17.5 else (2 if ce <= 30 else 3), "type": "Rule",
               "comment": f"Rule: {y} PAT / (equity + borrowings) = {ce}% (17.5-30% -> 2). FS p.1-3. The memo's '$320,000 per $1m' (32%) does not tie to the audited figures (check CL-04)."}

    de = checks["metrics"]["debt_to_equity"]
    pat = fin.v("pat", y)
    out[43] = {"score": 3 if pat > 0 and de is not None and de < 3 else (1 if pat <= 0 else 2), "type": "Rule",
               "comment": f"Rule: profitable ({y} PAT ${pat / 1000:.1f}m) and debt to equity {de}x, inside the ~3x level in AHL's key question. Retained earnings grew each audited year (FS p.3). "
                          f"Pro forma with the $6m facility: (2.0 + 6.0) / 3.5 = {(fin.v('lt_borrowings', y) + fin.v('st_borrowings', y) + 6000) / fin.v('total_equity', y):.1f}x."}
    return out


def _texts(facts: Facts, prefix: str = "") -> list[str]:
    return [((f.get("value_text") or "") + " " + (f.get("quote") or "")).lower()
            for f in facts.raw if f["key"].startswith(prefix)]


def evidence_caps(facts: Facts) -> dict[int, tuple[int, str]]:
    """Maximum judgement score per row when the evidence AHL's guide asks for is not in the documents.

    Added after a smaller fallback model scored rows 32, 37, 38, 41 and 42 at level 3 without that evidence
    (26 Nov 2026). The model proposes; these checks hold the parts of the guide that code can test.
    """
    caps: dict[int, tuple[int, str]] = {}
    debt = sum((r.get("amount") or {}).get("value_number") or 0 for r in facts.records("funding.use_of_proceeds")
               if "debt" in ((r.get("instrument") or {}).get("value_text") or "").lower())
    plans = " ".join(_texts(facts, "market.") + _texts(facts, "funding."))
    if debt and debt < 20_000_000 and "20 million" not in plans and "$20m" not in plans:
        caps[42] = (1 if debt < 5_000_000 else 2,
                    f"level 3 needs a credible plan to absorb $20m of debt over 3 years; the documents show a ${debt / 1e6:.0f}m debt request")
    retention = " ".join(_texts(facts, "model.retention"))
    if not any(ch.isdigit() for ch in retention):
        caps[32] = (2, "level 3 needs multi-year repeat use or long-term contracts; retention is claimed but not quantified")
    if not any(w in t for t in _texts(facts) for w in ("satisfaction", "nps", "net promoter")):
        caps[37] = (2, "level 3 needs management to track customer satisfaction; no such tracking is stated")
    holders = " ".join(_texts(facts, "capital.shareholders"))
    if not (("private equity" in holders or " fund" in holders) and "dry powder" in " ".join(_texts(facts, "capital."))):
        caps[29] = (2, "level 3 needs a large PE fund with significant dry powder; no investor's fund size or dry powder is stated")
    market = " ".join(_texts(facts, "market."))
    if "%" not in market and "growth rate" not in market and "cagr" not in market:
        caps[41] = (2, "level 3 needs a fast-growing market; no market growth rate is stated")
    caps[38] = (2, "barriers (exclusive contracts, proprietary scoring) are memo claims, not verified (rubric: unverified -> max 2)")
    return caps


def apply_caps(scores: dict[int, dict], caps: dict[int, tuple[int, str]]) -> dict[int, dict]:
    for row, (cap, why) in caps.items():
        s = scores.get(row)
        if s and s["type"] == "Judgement" and s["score"] is not None and s["score"] > cap:
            s["comment"] = f"Capped {s['score']} -> {cap}: {why}. Model draft: " + s["comment"]
            s["capped_from"] = s["score"]
            s["score"] = cap
    return scores


def overall(scores: dict[int, int | None]) -> dict:
    """Mirror of the template formula D47 (section %, weights 35/50/15). Blank rows are left out of the denominator."""
    parts = {}
    for name, (rows, w) in SECTIONS.items():
        vals = [scores.get(r) for r in rows if scores.get(r) is not None]
        parts[name] = (sum(vals) / (len(vals) * 3)) if vals else 0
    total = sum(parts[n] * SECTIONS[n][1] for n in parts)
    return {"sections": {k: round(v, 4) for k, v in parts.items()}, "score": round(total, 4), "band": _band(total)}


def sensitivity(scores: dict[int, dict]) -> dict:
    base = {r: s["score"] for r, s in scores.items()}
    down = {r: (max(1, s["score"] - 1) if s["score"] is not None and s["type"] != "Rule" else s["score"]) for r, s in scores.items()}
    rule_only = {r: (s["score"] if s["type"] == "Rule" else None) for r, s in scores.items()}
    return {"as_populated": overall(base), "judgement_down_one": overall(down), "rule_rows_only": overall(rule_only)}


def header_fields(fin: Financials, facts: Facts, checks: dict, judgement: dict) -> dict[str, dict]:
    """TMS Assessment B/C cells. Each entry: {value, comment}."""
    pol = config.policy()["reference"]
    y = checks["metrics"]["latest_audited"]
    country = facts.text("company.countries_operating") or "Nigeria"
    country_tpl = reference.template_country_name(country) or country
    debt = next((r for r in facts.records("funding.use_of_proceeds")
                 if "debt" in ((r.get("instrument") or {}).get("value_text") or "").lower()), {})
    debt_amt = (debt.get("amount") or {}).get("value_number")
    claims = facts.all("funding.amount_claims")
    women = facts.get("impact.women_clients_pct")
    climate = facts.get("impact.climate_loans_pct")
    sec = facts.get("funding.security_offered")
    liq = facts.get("funding.collateral_liquidation_months")
    book = fin.v("loans_current", y) + fin.v("loans_noncurrent", y)
    cash, debt_now = fin.v("cash", y), fin.v("lt_borrowings", y) + fin.v("st_borrowings", y)
    cover = (book + cash + debt_amt / 1000) / (debt_now + debt_amt / 1000) if debt_amt else None
    other_countries = [f["value_text"] for f in facts.all("company.countries_operating")[1:]] + [f["value_text"] for f in facts.all("company.countries_planned")]
    tiers = ", ".join(f"{c} {reference.tier_of(c)}" for c in other_countries if c)
    pf = pol["ahl_portfolio_public"][0]
    return {
        "B2": {"value": "No - screened from memo and financials only; management call pending"},
        "B3": {"value": judgement.get("business_description") or facts.text("company.description")},
        "B4": {"value": "Low", "comment": f"Provisional. The only public AHL agri investee in Nigeria is {pf['name']} ({pf['sector']}; {pf['source']}). Possible overlap in smallholder sourcing, not in input credit. Confirm against AHL's portfolio list."},
        "B5": {"value": facts.text("company.name")},
        "B6": {"value": facts.text("company.sector") or judgement.get("sector") or "", "comment": "" if facts.text("company.sector") else "Sector not stated as such; taken from the company's own description (Memo p.1)."},
        "B7": {"value": f"Yes - senior secured facility funding a short-term agri loan book fits AHL's working-capital debt ({pol['ahl_products']['source']}). The ${(sum((r.get('amount') or {}).get('value_number') or 0 for r in facts.records('funding.use_of_proceeds')) - (debt_amt or 0)) / 1e6:.0f}m equity is outside AHL's products."},
        "B8": {"value": debt_amt, "comment": "Senior secured debt from use of proceeds (Memo p.3). Other statements: " + "; ".join(f"\"{c['value_text']}\" ({Facts.cite(c)})" for c in claims) + "."},
        "B9": {"value": "Yes", "comment": "Outcome metrics tracked annually: yield and income uplift, women and youth reached, produce marketed (Memo p.3). Self-reported; method not described."},
        "B10": {"value": "Yes, Adaptation", "comment": f"{climate['value_number']:.0f}% of loans finance climate-resilient inputs such as drought-resistant seed and solar irrigation ({Facts.cite(climate)}). Mitigation is not claimed; emissions impact of solar irrigation not stated."} if climate else {"value": "Maybe"},
        "B11": {"value": "Yes" if women and women["value_number"] > 50 else "Maybe",
                "comment": f"2X Criterion 5 (Products & Services): {women['value_number']:.0f}% of clients are women ({Facts.cite(women)}); FIs that on-lend to individual women who are the majority of customers can align (2X Reference Guide, Feb 2024, p.67). "
                           f"Leadership criterion not assessable from documents. Alignment also needs Basic 2X ESG and Governance & Accountability (p.12)." if women else "No gender data in documents."},
        "B12": {"value": country_tpl, "comment": f"Largest market (Memo p.2). Other markets: {tiers} per AHL's Country Gating Screen; the memo calls Ghana Tier 2 (Memo p.4)."},
        "B13": {"value": "Maybe", "comment": "Founded in Lagos in 2017 (Memo p.1); memo states the management team is 'fully in-market' (Memo p.4). Founders' nationality and residency are not stated. Confirm on the management call."},
        "B15": {"value": "Yes"},
        "C15": {"value": f"Security offered: {sec['value_text'] if sec else 'not stated'} ({Facts.cite(sec)}); collateral said to be realisable within {liq['value_number']:.0f} months ({Facts.cite(liq)}). "
                         f"Existing borrowings ${debt_now / 1000:.1f}m at Dec {y} from local banks; their security and ranking are not disclosed, so an inter-creditor agreement is needed. "
                         f"Pro forma asset coverage at Dec {y} with ${debt_amt / 1e6:.0f}m drawn and held in cash: (loan book {book:,.0f} + cash {cash:,.0f} + {debt_amt / 1000:,.0f}) / (debt {debt_now:,.0f} + {debt_amt / 1000:,.0f}) = {cover:.2f}x." if debt_amt else "Not stated"},
    }


DD_BY_CHECK = {
    "PB-01": "Revenue by stream and loan pricing (rate, fees, tenor), to recompute yield and NIM on the loan book.",
    "PL-03": "Which EBITDA figure the auditor signed, and a reconciliation of reported EBITDA to the line items.",
    "BS-08": "Corrected forecast balance sheet (balance, subtotals and retained-earnings roll-forward).",
    "BS-09": "Movements in retained earnings not explained by profit (dividends, reserves, restatements).",
    "CF-02": "Audited cash-flow statements that reconcile to balance-sheet cash, with operating cash flow reported.",
    "PB-02": "Loan-book ageing, PAR30/90, restructured loans and write-offs; reason for non-current balances on short-tenor loans.",
    "CL-04": "Basis of the memo's capital-efficiency figure, which does not tie to the audited accounts.",
    "CL-02": "Confirmed funding ask: amount, instrument, tenor, currency and drawdown schedule.",
    "PB-08": "Forecast that includes the requested facility: drawdown, interest cost, loan-book growth and covenant headroom.",
    "PB-07": "Local-currency accounts and the translation rate used; currency of the loans and of the requested facility.",
    "PB-04": "Tax computations and any incentives or losses explaining the gap to the statutory rate.",
    "CL-08": "Auditor independence where a senior manager previously worked at the audit firm.",
    "PB-05": "Evidence for marketed volumes (sales records, processor invoices) and the terms of offtake contracts.",
    "CL-03": "Loan book by country and the plan for new markets.",
}


def dd_items(checks: dict, judgement_rows: list[dict]) -> list[str]:
    failed = {r["id"] for r in checks["results"] if r["status"] in ("FAIL",) and r["severity"] in ("High", "Medium")}
    info = {r["id"] for r in checks["results"] if r["status"] == "INFO"}
    items = [f"{text} (check {cid})" for cid, text in DD_BY_CHECK.items() if cid in failed or cid in info]
    items.append("Security: perfection of pledges over farmer-level receivables and produce inventory in Nigeria and Ghana; existing lenders' security and inter-creditor terms.")
    items.append("Independent background and media checks on the company, founders and SLT (memo states none found; not independently verified).")
    items.append("2X: Basic 2X ESG (E&S management system incl. GBVH) and Governance & Accountability evidence; women in senior management and on the board.")
    for j in judgement_rows:
        if j.get("score") is None:
            items.append(f"Row {j['row']}: {j.get('would_change') or 'information needed to score'}")
    return items
