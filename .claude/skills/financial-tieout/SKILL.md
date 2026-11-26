---
name: financial-tieout
description: Catalogue of arithmetic, cross-document and plausibility checks run on extracted financials and memo claims, with tolerances and severity rules. Use when adding or changing a check, reading checks.json, or explaining an exception.
---

# Financial tie-out and claim checks

Code runs these checks (`engine/tieout.py`) on the extraction. The model is never asked whether numbers tie.

## Conventions

- Units: as printed in the FS (USD '000). Tolerance **±1** for amounts (rounding) and **±0.5 pp** for percentages.
- A missing input makes the check `SKIPPED`, never `PASS`.
- Each result is recorded as `{id, year, expected, actual, diff, status, severity, message, sources[]}`.

## Severity

| Level | Rule | Effect |
|---|---|---|
| **High** | Changes a TMS score or a credit input (earnings, balance sheet, coverage, leverage), **or** a memo claim is off by more than 10% relative | Run status `NEEDS_REVIEW`. Listed first on the Exceptions sheet |
| **Medium** | Presentation or classification error that doesn't change a score | Listed. DD question raised |
| **Low** | Informational or a plausibility note | Listed |

## A. Internal arithmetic (FS)

| ID | Check | Severity if failed |
|---|---|---|
| PL-01 | Gross profit = Revenue − Cost of sales | High |
| PL-02 | Printed gross margin % = GP / Revenue | Medium |
| PL-03 | EBITDA = GP + other operating income − S&D − G&A − technology − ECL | High |
| PL-04 | EBIT = EBITDA − depreciation − amortisation | High |
| PL-05 | PBT = EBIT + finance income − finance costs + FX | High |
| PL-06 | PAT = PBT − tax | High |
| BS-01..07 | Each printed subtotal = sum of its lines (NCA, CA, TA, equity, NCL, CL, TL) | Medium (High if it feeds TA or TL) |
| BS-08 | Total assets = total equity + total liabilities | High |
| BS-09 | Retained earnings roll: RE(t) = RE(t−1) + PAT(t) − dividends(t) | High |
| BS-10 | Share capital movement = share-issue proceeds in the cash flow | Medium |
| BS-11 | PPE roll: PPE(t) ≈ PPE(t−1) + capex − depreciation (±25%, because depreciation includes ROU) | Low |
| CF-01 | CFO printed = sum of operating lines (blank printed CFO = SKIPPED, with the rebuilt value reported) | Medium |
| CF-02 | Net cash movement = CFO + CFI + CFF | High |
| CF-03 | Opening + movement = closing = balance-sheet cash | High |
| CF-04 | Δ total borrowings = net proceeds from borrowings | Medium |
| CF-05 | Δ loan receivables (BS) = loan-book movement in CF | Medium |
| CF-06 | Tax paid = tax expense − Δ current tax liability | Low |

## B. Memo claims vs audited figures and AHL reference data

| ID | Check | Reference |
|---|---|---|
| CL-01 | Memo "Selected Financials" table = FS for each line and year | FS |
| CL-02 | All funding amount claims agree with each other and with use of proceeds | Memo |
| CL-03 | Memo country tiers = AHL Country Gating Screen tiers | Template sheet "Country Gating Screen" |
| CL-04 | Capital-efficiency claim vs PAT / (equity + borrowings), latest audited year | FS |
| CL-05 | Gross-margin claim vs computed GM | FS |
| CL-06 | "Conservative" leverage claim vs debt : equity (flag if > 3.0x, AHL rubric row 43) | FS |
| CL-07 | "Positive net income for the past three years" vs PAT by year | FS |
| CL-08 | Auditor independence: CFO's previous employer = auditor | Memo + FS (Low) |

## C. Plausibility (a credit analyst's sanity checks)

There are two kinds of threshold, and they are never mixed:

- **Sourced**: a fact with a citation.
- **Policy**: a screening setting AHL can change in `config/policy.yaml`. The defaults are proposals and are labelled as such in every output. They are not facts.

| ID | Check | Threshold | Basis |
|---|---|---|---|
| PB-01 | Implied loan yield = (lowest stated loan-revenue share × revenue) / average loan book | > 100% p.a. → High | Policy. Interest above principal within a year on 9-month loans needs an explanation. No loan pricing is disclosed to test against |
| PB-02 | Stated loan tenor vs non-current loan receivables | Tenor ≤ 12 months and non-current balance > 0 → Medium | Sourced: IAS 1 current/non-current classification (realised within 12 months) |
| PB-03 | Cost of risk = ECL charge / average loan book | Reported, no pass/fail | Value goes to DD. No benchmark is sourced |
| PB-04 | Effective tax rate = tax / PBT vs statutory | Gap > 10 pp vs statutory → Medium | Sourced statutory rates: Nigeria 30% (Nigeria Tax Act 2025; PwC Worldwide Tax Summaries), Ghana 25% (PwC Worldwide Tax Summaries, Ghana) |
| PB-05 | Volume per customer = tonnes marketed / farmers | Reported, no pass/fail | DD item. No yield benchmark is sourced |
| PB-06 | Reach adds up: women + youth = total farmers | Exact equality → Low | Arithmetic: implies no woman is also youth |
| PB-07 | Memo FX rate vs AHL Currency Data (same year end) | > 10% gap → Medium | Policy. Reference rate from the template's "Currency Data" sheet |
| PB-08 | The forecast includes the requested funding | Forecast debt increase < requested debt → Medium | Arithmetic on FS + memo |
| PB-09 | A cost line more than doubles year on year | Low | Policy. Prompts an explanation, not a judgement |

## Output

`checks.json` holds the list of results plus a summary `{pass, fail, skipped, by_severity}`. The populate step writes every non-PASS result to the "Exceptions & Sources" sheet, sorted High → Low, with the plain-English message written to the `analyst-writing` rules.

## Message pattern

`<What>: <expected> vs <actual> (<diff>). <Why it matters>. <Next step>.`

Example: `2024 EBITDA: line items sum to 2,180 vs 2,100 reported (−80). Other operating income appears to be left out of reported EBITDA. Confirm with the CFO which figure the auditor signed.`
