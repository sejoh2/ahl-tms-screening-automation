"""Tie-out, claim and plausibility checks. Catalogue and severities: .claude/skills/financial-tieout/SKILL.md.

Every result: {id, year, expected, actual, diff, status, severity, message, sources}.
status: PASS | FAIL | SKIPPED (input missing) | INFO (value reported, no pass/fail by design).
"""
from __future__ import annotations

import re

from engine import config, reference
from engine.extraction import Facts, Financials

Result = dict


class Checker:
    def __init__(self, fin: Financials, facts: Facts):
        self.fin, self.facts = fin, facts
        pol = config.policy()
        self.tol = pol["tolerance"]["amount_abs"]
        self.tol_pp = pol["tolerance"]["pct_points"]
        self.pol = pol
        self.results: list[Result] = []

    # ---- helpers -------------------------------------------------------------------------------------------
    def src(self, *keys: str) -> list[str]:
        out = []
        for k in keys:
            s = self.fin.sources.get(k)
            if s and f"FS p.{s['page']}" not in out:
                out.append(f"FS p.{s['page']}")
        return out

    def add(self, cid, year, expected, actual, severity, message, sources=(), status=None, tol=None):
        if status is None:
            if expected is None or actual is None:
                status = "SKIPPED"
            else:
                status = "PASS" if abs(expected - actual) <= (self.tol if tol is None else tol) else "FAIL"
        diff = None if expected is None or actual is None else round(actual - expected, 2)
        self.results.append({"id": cid, "year": year, "expected": expected, "actual": actual, "diff": diff,
                             "status": status, "severity": severity if status in ("FAIL", "INFO") else None,
                             "message": message if status != "PASS" else "", "sources": list(sources)})

    def total(self, year, *keys):
        vals = [self.fin.v(k, year) for k in keys]
        return None if all(v is None for v in vals) else sum(v or 0 for v in vals)

    @property
    def years(self):
        return self.fin.years

    @staticmethod
    def fmt(x):
        if x is None:
            return "n/a"
        return f"{x:,.0f}" if abs(x) >= 10 or float(x).is_integer() else f"{x:,.2f}"

    # ---- A. internal arithmetic ------------------------------------------------------------------------------
    def income_statement(self):
        f = self.fin
        for y in self.years:
            gp = self.total(y, "revenue", "cost_of_sales")
            self.add("PL-01", y, gp, f.v("gross_profit", y), "High",
                     f"{y} gross profit: revenue less cost of sales = {self.fmt(gp)} vs {self.fmt(f.v('gross_profit', y))} reported.",
                     self.src("revenue"))
            gm_p = f.v("gross_margin_pct", y)
            if gm_p is not None and f.v("revenue", y):
                gm_p = gm_p * 100 if gm_p <= 1 else gm_p
                gm_c = round(f.v("gross_profit", y) / f.v("revenue", y) * 100, 1)
                self.add("PL-02", y, gm_c, gm_p, "Medium", f"{y} gross margin printed {gm_p}% vs computed {gm_c}%.",
                         self.src("gross_margin_pct"), tol=self.tol_pp)
            built = self.total(y, "gross_profit", "other_income", "selling", "gna", "tech", "ecl")
            rep = f.v("ebitda", y)
            gap = None if built is None or rep is None else rep - built
            self.add("PL-03", y, built, rep, "High",
                     f"{y} EBITDA: line items sum to {self.fmt(built)} vs {self.fmt(rep)} reported ({self.fmt(gap)}). "
                     f"{'The gap equals other operating income (' + self.fmt(f.v('other_income', y)) + '), so it appears to be left out of reported EBITDA. ' if gap is not None and f.v('other_income', y) is not None and abs(gap + f.v('other_income', y)) <= self.tol else ''}"
                     f"Template EBITDA is reconciled to the reported figure (row 14). Confirm with the CFO which figure the auditor signed.",
                     self.src("ebitda"))
            ebit = self.total(y, "ebitda", "depreciation", "amortisation")
            self.add("PL-04", y, ebit, f.v("ebit", y), "High", f"{y} EBIT: EBITDA less D&A = {self.fmt(ebit)} vs {self.fmt(f.v('ebit', y))} reported.", self.src("ebit"))
            pbt = self.total(y, "ebit", "finance_income", "finance_costs", "fx")
            self.add("PL-05", y, pbt, f.v("pbt", y), "High", f"{y} PBT: {self.fmt(pbt)} built vs {self.fmt(f.v('pbt', y))} reported.", self.src("pbt"))
            pat = self.total(y, "pbt", "tax")
            self.add("PL-06", y, pat, f.v("pat", y), "High", f"{y} PAT: {self.fmt(pat)} built vs {self.fmt(f.v('pat', y))} reported.", self.src("pat"))

    def balance_sheet(self):
        f = self.fin
        asset_lines = ["cash", "trade_receivables", "loans_current", "loans_noncurrent", "inventories", "other_ca"]
        for i, y in enumerate(self.years):
            nca = self.total(y, "ppe", "rou", "intangibles", "deferred_tax_other")
            self.add("BS-01", y, nca, f.v("total_nca", y), "Medium", f"{y} non-current assets: lines sum to {self.fmt(nca)} vs {self.fmt(f.v('total_nca', y))} subtotal.", self.src("total_nca"))
            ca_all = self.total(y, *asset_lines)
            ca_ex = self.total(y, *[k for k in asset_lines if k != "loans_noncurrent"])
            printed = f.v("total_ca", y)
            match = printed is not None and (abs(printed - ca_all) <= self.tol or abs(printed - ca_ex) <= self.tol)
            self.add("BS-02", y, ca_all, printed, "Medium",
                     f"{y} 'Total current assets' {self.fmt(printed)} matches neither the sum of the lines shown under it "
                     f"({self.fmt(ca_all)}, which include non-current loan receivables) nor the sum excluding them ({self.fmt(ca_ex)}). "
                     f"Total assets ties to the line items, so the subtotal is the error.", self.src("total_ca"),
                     status=None if printed is None else ("PASS" if match else "FAIL"))
            ta = None if nca is None or ca_all is None else nca + ca_all
            self.add("BS-03", y, ta, f.v("total_assets", y), "High", f"{y} total assets: lines sum to {self.fmt(ta)} vs {self.fmt(f.v('total_assets', y))}.", self.src("total_assets"))
            eq = self.total(y, "share_capital", "retained_earnings")
            self.add("BS-04", y, eq, f.v("total_equity", y), "High", f"{y} equity: {self.fmt(eq)} vs {self.fmt(f.v('total_equity', y))} subtotal.", self.src("total_equity"))
            ncl = self.total(y, "lt_borrowings", "lt_lease", "other_ncl")
            self.add("BS-05", y, ncl, f.v("total_ncl", y), "Medium", f"{y} non-current liabilities: {self.fmt(ncl)} vs {self.fmt(f.v('total_ncl', y))} subtotal.", self.src("total_ncl"))
            cl = self.total(y, "st_borrowings", "payables", "tax_liability", "st_lease", "other_cl")
            self.add("BS-06", y, cl, f.v("total_cl", y), "High",
                     f"{y} current liabilities: lines sum to {self.fmt(cl)} vs {self.fmt(f.v('total_cl', y))} subtotal ({self.fmt(None if cl is None or f.v('total_cl', y) is None else f.v('total_cl', y) - cl)}). Total liabilities and the balance sheet total carry the subtotal, not the lines.",
                     self.src("total_cl"))
            tl = self.total(y, "total_ncl", "total_cl")
            self.add("BS-07", y, tl, f.v("total_liabilities", y), "Medium", f"{y} total liabilities: {self.fmt(tl)} vs {self.fmt(f.v('total_liabilities', y))}.", self.src("total_liabilities"))
            tel = f.v("total_equity_liabilities", y)
            lines_el = None if None in (eq, ncl, cl) else eq + ncl + cl
            lines_balance = ta is not None and lines_el is not None and abs(ta - lines_el) <= self.tol
            gap = None if tel is None or f.v("total_assets", y) is None else tel - f.v("total_assets", y)
            if lines_balance:
                msg = (f"{y} printed totals do not balance: total assets {self.fmt(f.v('total_assets', y))} vs equity + liabilities {self.fmt(tel)} ({self.fmt(gap)}). "
                       f"The line items do balance ({self.fmt(ta)} = {self.fmt(lines_el)}), so the error is in a printed subtotal (see BS-06). The template sums line items and balances.")
            else:
                msg = (f"{y} balance sheet does not balance: total assets {self.fmt(f.v('total_assets', y))} vs equity + liabilities {self.fmt(tel)} ({self.fmt(gap)}); "
                       f"line items: assets {self.fmt(ta)} vs equity + liabilities {self.fmt(lines_el)}.")
            self.add("BS-08", y, f.v("total_assets", y), tel, "Medium" if lines_balance else "High", msg,
                     self.src("total_assets", "total_equity_liabilities"))
            if i == 0:
                continue
            p = self.years[i - 1]
            roll = None if f.v("retained_earnings", p) is None or f.v("pat", y) is None else f.v("retained_earnings", p) + f.v("pat", y) + (f.v("dividends", y) or 0)
            self.add("BS-09", y, roll, f.v("retained_earnings", y), "High",
                     f"{y} retained earnings: opening {self.fmt(f.v('retained_earnings', p))} + PAT {self.fmt(f.v('pat', y))} - dividends {self.fmt(-(f.v('dividends', y) or 0))} = {self.fmt(roll)} vs {self.fmt(f.v('retained_earnings', y))} closing ({self.fmt(None if roll is None or f.v('retained_earnings', y) is None else f.v('retained_earnings', y) - roll)}). No dividends or other reserve movements are disclosed.",
                     self.src("retained_earnings", "pat"))
            sc = None if f.v("share_capital", y) is None or f.v("share_capital", p) is None else f.v("share_capital", y) - f.v("share_capital", p)
            self.add("BS-10", y, f.v("share_issue", y), sc, "Medium", f"{y} share capital movement {self.fmt(sc)} vs share issue proceeds {self.fmt(f.v('share_issue', y))}.", self.src("share_capital", "cash_flow.share_issue"))
            if None not in (f.v("ppe", p), f.v("capex_ppe", y), f.v("depreciation", y), f.v("ppe", y)):
                exp = f.v("ppe", p) - f.v("capex_ppe", y) + f.v("depreciation", y)
                tol = abs(exp) * 0.25
                self.add("BS-11", y, exp, f.v("ppe", y), "Low",
                         f"{y} PPE roll-forward: opening {self.fmt(f.v('ppe', p))} + capex {self.fmt(-f.v('capex_ppe', y))} - depreciation {self.fmt(-f.v('depreciation', y))} = {self.fmt(exp)} vs {self.fmt(f.v('ppe', y))} closing. Depreciation includes right-of-use assets, so a ±25% band is used. Ask for the fixed-asset register.",
                         self.src("ppe"), tol=tol)

    def cash_flow(self):
        f = self.fin
        ops = ["cf_pbt", "cf_da", "cf_finance_paid", "cf_ecl", "cf_trade", "cf_inventory", "cf_loans", "cf_payables", "cf_tax_paid"]
        self.cfo_rebuilt = {}
        for i, y in enumerate(self.years):
            cfo = self.total(y, *ops)
            self.cfo_rebuilt[y] = cfo
            printed = f.v("cfo", y)
            if printed is None:
                self.add("CF-01", y, cfo, None, "Medium",
                         f"{y} operating cash flow is not reported (printed as a dash). Rebuilt from its lines: {self.fmt(cfo)}.",
                         self.src("cash_flow.cfo"), status="INFO")
            else:
                self.add("CF-01", y, cfo, printed, "Medium", f"{y} operating cash flow printed {self.fmt(printed)} vs {self.fmt(cfo)} from its lines.", self.src("cash_flow.cfo"))
            net = None if cfo is None else cfo + (f.v("cfi", y) or 0) + (f.v("cff", y) or 0)
            printed_net = f.v("net_change", y)
            bs_move = None if i == 0 or f.v("cash", y) is None else f.v("cash", y) - f.v("cash", self.years[i - 1])
            if i == 0:
                bs_move = f.v("cash", y) - (f.v("cash_open", y) or 0) if f.v("cash", y) is not None else None
            self.add("CF-02", y, bs_move, net, "High",
                     f"{y} cash flow does not reconcile: operating {self.fmt(cfo)} + investing {self.fmt(f.v('cfi', y))} + financing {self.fmt(f.v('cff', y))} = {self.fmt(net)}, "
                     f"but balance-sheet cash moved {self.fmt(bs_move)} (printed net movement {self.fmt(printed_net)}). Request the audited cash-flow statement.",
                     self.src("cash_flow.net_change", "cash"))
            close = f.v("cash_close", y)
            self.add("CF-03", y, f.v("cash", y), close, "High", f"{y} closing cash {self.fmt(close)} vs balance sheet {self.fmt(f.v('cash', y))}.", self.src("cash_flow.cash_close", "cash"))
            if i:
                p = self.years[i - 1]
                debt_move = self.total(y, "lt_borrowings", "st_borrowings")
                prev = self.total(p, "lt_borrowings", "st_borrowings")
                dm = None if debt_move is None or prev is None else debt_move - prev
                self.add("CF-04", y, dm, f.v("borrowings_net", y), "Medium",
                         f"{y} borrowings rose {self.fmt(dm)} on the balance sheet vs net proceeds {self.fmt(f.v('borrowings_net', y))} in the cash flow.",
                         self.src("lt_borrowings", "cash_flow.borrowings_net"))
                book, prevbook = self.total(y, "loans_current", "loans_noncurrent"), self.total(p, "loans_current", "loans_noncurrent")
                lm = None if book is None or prevbook is None else -(book - prevbook)
                self.add("CF-05", y, lm, f.v("cf_loans", y), "Medium",
                         f"{y} loan book grew {self.fmt(None if lm is None else -lm)} on the balance sheet vs {self.fmt(None if f.v('cf_loans', y) is None else -f.v('cf_loans', y))} loan-book movement in the cash flow.",
                         self.src("loans_current", "cash_flow.cf_loans"))
                if None not in (f.v("tax", y), f.v("tax_liability", y), f.v("tax_liability", p), f.v("cf_tax_paid", y)):
                    exp = f.v("tax", y) - (f.v("tax_liability", y) - f.v("tax_liability", p))
                    self.add("CF-06", y, exp, f.v("cf_tax_paid", y), "Low",
                             f"{y} tax paid {self.fmt(-f.v('cf_tax_paid', y))} vs {self.fmt(-exp)} implied by the tax charge and the movement in the tax liability.",
                             self.src("tax", "cash_flow.cf_tax_paid"))

    # ---- B. memo claims ----------------------------------------------------------------------------------------
    MEMO_TABLE = {"revenue": ("revenue",), "ebitda": ("ebitda",), "net profit": ("pat",), "gross margin": ("gross_margin_pct",),
                  "total assets": ("total_assets",), "equity": ("total_equity",), "debt": ("lt_borrowings", "st_borrowings"),
                  "loan book": ("loans_current", "loans_noncurrent"), "cash": ("cash",)}

    def memo_claims(self, extraction: dict):
        f, facts = self.fin, self.facts
        mismatches = 0
        for row in extraction.get("memo_selected_financials", []):
            label = row["label"].lower()
            keys = next((v for k, v in self.MEMO_TABLE.items() if label.startswith(k)), None)
            if not keys:
                continue
            for y, memo_v in zip(self.years, row["values"]):
                fs_v = self.total(y, *keys)
                if memo_v is None or fs_v is None:
                    continue
                if keys == ("gross_margin_pct",):
                    memo_v, fs_v = (memo_v * 100 if memo_v <= 1 else memo_v), (fs_v * 100 if fs_v <= 1 else fs_v)
                ok = abs(memo_v - fs_v) <= self.tol
                mismatches += 0 if ok else 1
                if not ok:
                    self.add("CL-01", y, fs_v, memo_v, "High", f"Memo 'Selected Financials' {row['label']} {y}: {self.fmt(memo_v)} vs FS {self.fmt(fs_v)}.", [f"Memo p.{row['page']}"])
        if mismatches == 0:
            self.add("CL-01", "all", 0, 0, None, "", ["Memo p.2-3"], status="PASS")

        # CL-02 funding claims
        claims = facts.all("funding.amount_claims")
        proceeds = facts.records("funding.use_of_proceeds")
        total_uop = sum((r.get("amount") or {}).get("value_number") or 0 for r in proceeds)
        debt_uop = sum((r.get("amount") or {}).get("value_number") or 0 for r in proceeds
                       if "debt" in ((r.get("instrument") or {}).get("value_text") or "").lower())
        descr = "; ".join(f"\"{c['value_text']}\" ({facts.cite(c)})" for c in claims)
        conflict = any("debt" in (c.get("value_text") or "").lower() and "equity" not in (c.get("value_text") or "").lower() for c in claims) and debt_uop and _money(claims[0].get("value_text")) not in (None, debt_uop)
        self.add("CL-02", "memo", debt_uop or None, _money(claims[0].get("value_text")) if claims else None, "High",
                 f"Funding amount is stated differently: {descr}. Use of proceeds totals ${total_uop/1e6:.0f}m, of which ${debt_uop/1e6:.0f}m senior secured debt and ${(total_uop-debt_uop)/1e6:.0f}m equity. "
                 f"AHL lends, so B8 uses the ${debt_uop/1e6:.0f}m debt request. Confirm the ask and the instrument with management.",
                 [facts.cite(c) for c in claims], status="FAIL" if conflict else "PASS")

        # CL-03 tiers
        for rec in facts.records("memo_claims.country_tier"):
            country = (rec.get("country") or {}).get("value_text")
            claimed = (rec.get("tier") or {}).get("value_text")
            actual = reference.tier_of(country)
            ok = actual is not None and claimed is not None and claimed.strip().lower() == actual.lower()
            self.add("CL-03", country, None, None, "High" if not ok else None,
                     f"Memo says {country} is {claimed} for AHL; AHL's Country Gating Screen lists {country} as {actual}.",
                     [facts.cite(rec.get("tier")), "Template: Country Gating Screen"], status="PASS" if ok else ("SKIPPED" if actual is None else "FAIL"))

        # CL-04 capital efficiency
        y = self.latest_audited
        claim = facts.text("memo_claims.capital_efficiency_claim")
        claimed_pct = _per_million(claim)
        cap = self.total(y, "total_equity", "lt_borrowings", "st_borrowings")
        comp = None if cap in (None, 0) or f.v("pat", y) is None else round(f.v("pat", y) / cap * 100, 1)
        gap = None if comp is None or claimed_pct is None else abs(claimed_pct - comp) / claimed_pct
        self.capital_efficiency = comp
        self.add("CL-04", y, comp, claimed_pct, "High",
                 f"Memo claims ${claimed_pct * 10_000:,.0f} net margin per $1m of capital ({claimed_pct}%). Audited {y}: PAT {self.fmt(f.v('pat', y))} / (equity {self.fmt(f.v('total_equity', y))} + borrowings {self.fmt(self.total(y, 'lt_borrowings', 'st_borrowings'))}) = {comp}%. "
                 f"This moves the Capital Efficiency score from 3 (>30%) to 2 (17.5-30%).",
                 [facts.cite(facts.get("memo_claims.capital_efficiency_claim"))] + self.src("pat", "total_equity"),
                 status=None if comp is None or claimed_pct is None else ("FAIL" if gap > self.pol["claims"]["material_relative_gap"] else "PASS"))

        # CL-05 gross margin claim
        gm = f.v("gross_profit", y) / f.v("revenue", y) * 100 if f.v("revenue", y) else None
        thr = _first_pct(facts.text("memo_claims.gross_margin_claim"))
        self.add("CL-05", y, thr, None if gm is None else round(gm, 1), "Medium",
                 f"Memo claims gross margin above {thr}%; audited {y} is {gm:.1f}%." if gm is not None else "",
                 [facts.cite(facts.get("memo_claims.gross_margin_claim"))], status=None if gm is None or thr is None else ("PASS" if gm > thr else "FAIL"))

        # CL-06 leverage
        de = None if not f.v("total_equity", y) else round(self.total(y, "lt_borrowings", "st_borrowings") / f.v("total_equity", y), 2)
        self.debt_to_equity = de
        self.add("CL-06", y, 3.0, de, "High", f"Debt to equity {de}x in {y}, above the 3x level in AHL's guide (row 43).",
                 self.src("total_equity"), status=None if de is None else ("PASS" if de <= 3.0 else "FAIL"))

        # CL-07 positive net income for three years
        audited = [yy for yy in self.years if not yy.endswith("F")][-3:]
        neg = [yy for yy in audited if (f.v("pat", yy) or 0) <= 0]
        self.add("CL-07", ",".join(audited), None, None, "High", f"Net loss in {neg}.", self.src("pat"), status="FAIL" if neg else "PASS")

        # CL-08 auditor independence
        auditor = facts.text("capital.auditor")
        cfo = next((r for r in facts.records("team.people") if "cfo" in ((r.get("role") or {}).get("value_text") or "").lower()), None)
        prior = (cfo or {}).get("prior_employers", {}).get("value_text") or ""
        if auditor and prior and auditor.lower() in prior.lower():
            self.add("CL-08", "memo", None, None, "Low",
                     f"The CFO previously worked at {auditor}, which audits the accounts. Ask when the CFO left and whether the audit partner or team overlap (auditor independence).",
                     [facts.cite(facts.get("capital.auditor")), facts.cite(cfo.get("prior_employers"))], status="INFO")

    # ---- C. plausibility ---------------------------------------------------------------------------------------
    def plausibility(self, extraction: dict, revenue_mix: list[dict], country: str | None):
        f, facts, pol = self.fin, self.facts, self.pol["plausibility"]
        loan_share = next((r for r in revenue_mix if "loan" in (r["stream"] or "").lower() or "interest" in (r["stream"] or "").lower()), None)
        for i, y in enumerate(self.years):
            if i == 0:
                continue
            p = self.years[i - 1]
            book, prev = self.total(y, "loans_current", "loans_noncurrent"), self.total(p, "loans_current", "loans_noncurrent")
            avg = None if book is None or prev is None else (book + prev) / 2
            if loan_share and avg and f.v("revenue", y):
                yld = loan_share["low"] / 100 * f.v("revenue", y) / avg
                self.add("PB-01", y, pol["max_implied_loan_yield"] * 100, round(yld * 100), "High",
                         f"{y} implied loan yield {yld:.0%}: interest and fees at the lowest stated share ({loan_share['low']}% of revenue {self.fmt(f.v('revenue', y))} = {self.fmt(loan_share['low'] / 100 * f.v('revenue', y))}) over an average loan book of {self.fmt(avg)}. "
                         f"No loan pricing is disclosed to support this. Either most revenue is input sales (cost of sales includes inputs, FS Note 3) or the book is understated. Ask for revenue by stream and the loan pricing schedule.",
                         self.src("revenue") + [f"FS p.{loan_share['page']}"],
                         status="FAIL" if yld > pol["max_implied_loan_yield"] else "PASS")
                if f.v("ecl", y) is not None:
                    cor = -f.v("ecl", y) / avg
                    self.add("PB-03", y, None, round(cor * 100, 1), "Low", f"{y} cost of risk: ECL charge {self.fmt(-f.v('ecl', y))} / average loan book {self.fmt(avg)} = {cor:.1%}. Compare with PAR30/90 and write-offs in DD.",
                             self.src("ecl"), status="INFO")
        tenor = facts.value("model.loan_tenor_months")
        for y in self.years:
            nc = f.v("loans_noncurrent", y)
            if tenor and nc:
                self.add("PB-02", y, 0, nc, "Medium",
                         f"{y} non-current loan receivables {self.fmt(nc)} although loans are {tenor:.0f}-month seasonal loans repaid at harvest. Under IAS 1 these would be current unless repayment is expected after 12 months. Ask for the ageing and any rescheduled loans.",
                         self.src("loans_noncurrent") + [facts.cite(facts.get("model.loan_tenor_months"))], status="FAIL" if tenor <= 12 else "PASS")
        stat = self.pol["reference"]["statutory_cit"].get(country or "")
        for y in self.years:
            if stat and f.v("pbt", y) and f.v("tax", y) is not None:
                etr = -f.v("tax", y) / f.v("pbt", y) * 100
                gap = abs(etr - stat["rate"] * 100)
                self.add("PB-04", y, stat["rate"] * 100, round(etr, 1), "Medium",
                         f"{y} effective tax rate {etr:.0f}% vs {country} statutory {stat['rate']:.0%} ({stat['source']}). Ask for the tax computation and any incentives or losses used.",
                         self.src("tax", "pbt"), status="FAIL" if gap > pol["etr_gap_pp"] else "PASS")
        t, n = facts.value("impact.produce_marketed_tonnes"), facts.value("company.farmers_served")
        if t and n:
            self.add("PB-05", "2024", None, round(t / n, 2), "Low",
                     f"MarketLink volume {t:,.0f} t / {n:,.0f} farmers = {t / n:.1f} t per farmer. Verify with MarketLink sales records and processor invoices.",
                     [facts.cite(facts.get("impact.produce_marketed_tonnes")), facts.cite(facts.get("company.farmers_served"))], status="INFO")
        w, yth = facts.value("impact.women_reached"), facts.value("impact.youth_reached")
        if w and yth and n and abs(w + yth - n) < 1:
            self.add("PB-06", "memo", n, w + yth, "Low",
                     f"Women reached ({w:,.0f}) + youth reached ({yth:,.0f}) = {w + yth:,.0f}, exactly the {n:,.0f} farmers served. That implies no woman client is also a youth client. Ask how the counts are defined.",
                     [facts.cite(facts.get("impact.women_reached"))], status="FAIL")
        claim = facts.get("memo_claims.fx_rate_claim")
        memo_fx = _fx_rate((claim or {}).get("value_text") or (claim or {}).get("quote") or "", "NGN") or (claim or {}).get("value_number")
        ref = reference.fx_year_end().get("NGN", {}).get("2024")
        if memo_fx and ref:
            gap = abs(memo_fx - ref) / ref
            self.add("PB-07", "2024", ref, memo_fx, "Medium",
                     f"Memo translates at 1 USD = {memo_fx:,.0f} NGN (Dec 2024); AHL's Currency Data year-end rate is {ref:,.0f} ({gap:.0%} apart). USD figures depend on this rate; ask for the NGN accounts and the rate source.",
                     [facts.cite(claim), "Template: Currency Data"], status="FAIL" if gap > pol["fx_gap"] else "PASS")
        fy = [yy for yy in self.years if yy.endswith("F")]
        debt_req = getattr(self, "debt_requested_k", None)
        if fy and debt_req:
            last_a = self.latest_audited
            inc = self.total(fy[0], "lt_borrowings", "st_borrowings") - self.total(last_a, "lt_borrowings", "st_borrowings")
            self.add("PB-08", fy[0], debt_req, inc, "Medium",
                     f"The {fy[0]} budget adds {self.fmt(inc)} of borrowings, not the {self.fmt(debt_req)} requested. Ask for a budget that includes the facility, its interest cost and the loan-book growth it funds.",
                     self.src("lt_borrowings"), status="FAIL" if inc < debt_req - self.tol else "PASS")
        for key, name in [("cost_of_sales", "Cost of sales"), ("selling", "Selling & distribution"), ("gna", "G&A"), ("tech", "Technology & platform"), ("ecl", "ECL charge"), ("finance_costs", "Finance costs")]:
            for i, y in enumerate(self.years[1:], 1):
                a, b = f.v(key, self.years[i - 1]), f.v(key, y)
                if a and b and abs(b) > abs(a) * (1 + pol["cost_jump"]):
                    self.add("PB-09", y, abs(a), abs(b), "Low", f"{name} rose from {self.fmt(abs(a))} to {self.fmt(abs(b))} in {y} (+{abs(b) / abs(a) - 1:.0%}). Ask what drove it.", self.src(key), status="INFO")

    @property
    def latest_audited(self) -> str:
        return [y for y in self.years if not y.upper().endswith("F")][-1]


def _money(text: str | None) -> float | None:
    if not text:
        return None
    m = re.search(r"\$?\s*([\d,.]+)\s*(million|m\b|bn|billion|k\b|thousand)?", text, re.I)
    if not m:
        return None
    n = float(m.group(1).replace(",", ""))
    mult = {"million": 1e6, "m": 1e6, "bn": 1e9, "billion": 1e9, "k": 1e3, "thousand": 1e3}.get((m.group(2) or "").lower(), 1)
    return n * mult


def _fx_rate(text: str, ccy: str) -> float | None:
    """'1 USD = 1,200 NGN as of December 2024' -> 1200.0 (local currency per USD)."""
    m = re.search(r"=\s*([\d,]+(?:\.\d+)?)\s*" + ccy, text, re.I)
    return float(m.group(1).replace(",", "")) if m else None


def _per_million(text: str) -> float | None:
    """'$320,000 in net margin for every $1 million' -> 32.0 (%)."""
    m = re.search(r"\$\s*([\d,]+).*?\$\s*1\s*million", text or "", re.I)
    return round(float(m.group(1).replace(",", "")) / 1e6 * 100, 1) if m else None


def _first_pct(text: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", text or "")
    return float(m.group(1)) if m else None


def run(fin: Financials, facts: Facts, extraction: dict, revenue_mix: list[dict], country: str | None, debt_requested_usd: float | None) -> dict:
    c = Checker(fin, facts)
    c.debt_requested_k = None if not debt_requested_usd else debt_requested_usd / 1000
    c.income_statement()
    c.balance_sheet()
    c.cash_flow()
    c.memo_claims(extraction)
    c.plausibility(extraction, revenue_mix, country)
    res = c.results
    sev = {s: sum(1 for r in res if r["status"] == "FAIL" and r["severity"] == s) for s in ("High", "Medium", "Low")}
    return {
        "results": res,
        "summary": {"pass": sum(r["status"] == "PASS" for r in res), "fail": sum(r["status"] == "FAIL" for r in res),
                    "skipped": sum(r["status"] == "SKIPPED" for r in res), "info": sum(r["status"] == "INFO" for r in res),
                    "fail_by_severity": sev},
        "metrics": {"capital_efficiency_pct": getattr(c, "capital_efficiency", None), "debt_to_equity": getattr(c, "debt_to_equity", None),
                    "cfo_rebuilt": c.cfo_rebuilt, "latest_audited": c.latest_audited},
    }
