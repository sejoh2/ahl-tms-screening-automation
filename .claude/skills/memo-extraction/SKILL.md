---
name: memo-extraction
description: Field catalogue, citation rules and the exact LLM prompt for extracting deal data from an investment memo and financial statements into config/extraction_schema.json. Use when editing the prompt or schema, adding a field, or reviewing extraction output.
---

# Memo and financials extraction

## Contract

- Input: memo PDF and financial-statements PDF, sent inline and labelled `MEMO` and `FS`.
- **Two calls, run in parallel.** One schema covering everything exceeded Gemini's schema-complexity limit (HTTP 400 "too many states", 26 Nov 2026).
  - **Facts call** → `config/extraction_schema.json`: a flat list, one entry per fact:
    ```json
    {"key": "funding.amount_claims", "item": 0, "value_text": "$10 million in senior debt",
     "value_number": null, "doc": "MEMO", "page": 1, "quote": "verbatim text from that page"}
    ```
    Keys are `<group>.<field>` from the catalogue below (the exact list is `FACT_KEYS` in `engine/schema.py`). Repeated facts and list items repeat the key with `item` 0, 1, 2… Fields of one record (e.g. a person's name and role) share an `item`. Keys not found go in `not_found`.
  - **Financials call** → `config/financials_schema.json`: `financials` (units, years, the three statements, revenue mix) and `memo_selected_financials`.
- **Never infer, compute or fill from general knowledge.** A fact that isn't stated goes in `not_found`.

## Citation rules

1. `quote` is copied verbatim from the cited page, at most 30 words, and contains the value.
2. `page` is the 1-based physical page of the PDF.
3. If a fact is stated more than once with **different** values (for example the funding amount), return every statement in the `*_claims` array. Conflicts are a finding, not something to resolve.
4. Numbers are returned as printed in the source units: no conversion, no rounding, no sign change. Brackets `(450)` mean negative: return `-450`. A dash `—` or `(−)` means not reported: return `null` and copy the dash into `quote`.
5. Percent values are returned as numbers in percent (`44` for 44%).
6. Names of people are copied exactly. Do not infer gender, nationality or ethnicity from names. Gender is only extracted where the document states it.

## Field catalogue

| Group | Fields | Used for |
|---|---|---|
| `company` | name, legal_form, founded_year, hq_city, description (≤ 60 words, factual), sector, countries_operating[], countries_planned[], farmers_served, field_officers | TMS B3, B5, B6, B12, market rows |
| `funding` | amount_claims[], debt_amount, equity_amount, use_of_proceeds[] {item, amount, instrument}, security_offered, collateral_liquidation_months | B8, B15, C15 |
| `team` | people[] {name, role, years_experience, prior_employers[]}, team_tenure_years, in_market_statement | rows 24–26, B13 |
| `governance` | board_composition, independent_directors, investor_representatives[], board_meeting_frequency, charter_documented, reputation_statement | rows 27–28 |
| `capital` | shareholders[] {holder, pct, type}, other_lenders_statement, overdue_debt_statement, deal_source | rows 23, 29, B15 |
| `model` | revenue_streams[], loan_tenor_months, repayment_mechanism, retention_claim, processor_partners_count, moat_claims[] | rows 32, 37, 38 |
| `impact` | women_clients_pct, youth_clients_pct, women_reached, youth_reached, climate_loans_pct, climate_examples[], yield_uplift_claim, income_uplift_claim, sdgs[], produce_marketed_tonnes, gender_2x_claim | B9–B11 |
| `market` | addressable_market_claims[], growth_plans[], pilots[] | rows 41, 44 |
| `memo_claims` | country_tier_claims[] {country, tier}, capital_efficiency_claim, gross_margin_claim, leverage_claim, fx_rate_claim, loan_book_claims[] | claim checks in `financial-tieout` |
| `financials` | units, years[], income_statement[], balance_sheet[], cash_flow[], revenue_mix[] | Financial Overview |

Each `financials` row is `{"label": "as printed", "values": [..one per year..], "doc": "FS", "page": n, "quote": "row label as printed"}`. Keep the **order of rows as printed** and include subtotal rows: they are what the tie-out checks compare against.

## Prompt (sent verbatim; edit only here and bump `prompt_version`)

```
prompt_version: 2026-11-26.1

You are extracting facts for an investment screening template. Two documents follow,
labelled MEMO and FS. Return JSON that matches the schema exactly.

Rules:
- Use only what the documents state. If a fact is not stated, set found=false and value=null.
- For every value give doc, the 1-based PDF page, and a verbatim quote (max 30 words) that contains it.
- Copy numbers in the units printed. Brackets mean negative. A dash means not reported (null).
- If the same fact appears more than once with different values, list every occurrence in the
  matching *_claims array. Do not pick one.
- Do not calculate ratios, totals or growth rates.
- Do not infer gender, nationality or ethnicity from names.
- Financial tables: return every row in printed order, including subtotals, one value per year column.
```

## Reviewing an extraction

- Open `output/<run_id>/extraction.json` next to the `quote_check` section of `checks.json`. Any quote below 90 fuzzy match is either a page-number error or invented text: fix it by hand and re-run from the saved extraction.
- Each financial number is also checked against the page text of its table (`number-on-page`). A failure there means the model misread a cell.
