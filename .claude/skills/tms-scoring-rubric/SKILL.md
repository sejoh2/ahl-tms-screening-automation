---
name: tms-scoring-rubric
description: How each TMS Assessment field and risk-matrix row is filled and scored, using AHL's own guide text, with the evidence required and which rows are rule-based (code) or judgement (draft for an analyst). Use when scoring a deal, changing a rule, or explaining a score.
---

# TMS scoring rubric

The guide text below is copied from AHL's template ("TMS Assessment", column C). It is the only scoring standard. Nothing here adds criteria AHL did not write. Where AHL's guide defines only levels 1 and 3, level 2 means "between the two" and the comment says what is missing for a 3.

## Rules for every row

1. **No information → blank score.** The template says: "Scoring (No information - blank, Low 1, Medium 2, High 3)". A blank is better than a guess, and the formula `COUNTA` leaves it out of the denominator.
2. **Every score has evidence.** Column E gets: `<score basis> | <evidence with doc + page> | <what would change it>`.
3. **Claims are not evidence of themselves.** A memo statement such as "governance is robust" counts as the company's claim. It supports a score only where it states facts (for example "two independent directors"), and the comment says "per memo, unverified".
4. **Rule-based rows are computed by code** from audited figures (latest audited year = 2024). **Judgement rows** are drafted by the model from the extraction and tagged `DRAFT`; an analyst confirms them.

## Header fields (B2–B15)

| Cell | Field | Source / rule | Allowed values |
|---|---|---|---|
| B2 | Deal leads (did management call) | Not in documents → "No – screening from memo only; call pending" | free text |
| B3 | Business description | `company.description` + countries + products, ≤ 60 words | free text |
| B4 | Competition with portfolio | Compare against AHL's portfolio. Public sources list Suminter Nigeria (agri) as an AHL debt investee; overlap must be confirmed against AHL's internal list | None/Low/Medium/High (dropdown) |
| B5 | Company name | `company.name` | text |
| B6 | Sector | `company.sector` as stated | text |
| B7 | Broad product alignment | Requested instrument vs AHL products. AHL Africa Credit Fund provides working capital, bridge and mezzanine debt (AVCA / ImpactAlpha announcements) | text |
| B8 | Funding requested (USD) | Senior debt amount from use of proceeds, in full USD. Comment lists every amount claim | number |
| B9 | Impact TOC | Yes if the memo states outcomes and tracks metrics | Yes/No/Maybe |
| B10 | Climate | "Yes, Adaptation" if resilience inputs are stated (e.g. drought-resistant seed); "Yes, Mitigation" only if emissions reduction is stated | dropdown |
| B11 | 2X alignment | 2X Reference Guide, Feb 2024 (see below) | Yes/No/Maybe |
| B12 | Project country | Main country of operations from the memo | must match "Country Gating Screen" list |
| B13 | Local founder | Only stated facts (founding city, where the team lives and works). Never inferred from names | Yes/No/Maybe |
| B14 | Country risk rating | Template formula (VLOOKUP). Not written by us | — |
| B15 | Workable security structuring | Yes if specific security is offered; C15 describes the security, other lenders and ranking questions | Yes/No/Maybe |

### 2X (B11): sourced rule

From the 2X Criteria Reference Guide (Feb 2024):

- **p.12:** An FI must meet Basic 2X ESG and minimum Governance & Accountability **and** at least one of Criteria 1–5 at FI level (or the portfolio threshold).
- **p.13, simplified FI thresholds:** Leadership 2A, women in senior management, 30% [40%]. Leadership 2B, women on the board or IC, 30% [40%].
- **p.67, footnote 1:** "Financial institutions (FIs) can align with this criteria if they … on-lend to individual women and these women compose the majority of the FI's customers."

Rule: women clients > 50% (stated) **or** women senior managers ≥ 30% (stated), then B11 = "Yes", with the comment "subject to Basic 2X ESG and G&A confirmation". No data either way: "Maybe".

The gender of managers counts only when the documents state it. Names are never used. If gender isn't stated, the comment says "Leadership criterion not assessable from documents".

## Risk matrix

| Row | Item | Type | AHL guide (abridged; full text in template) | How we score |
|---|---|---|---|---|
| 23 | Deal origination | Judgement | 1 cold inbound … 3 trusted referral, no vested interest | Blank unless the source is stated |
| 24 | Breadth | Judgement | 1 single founder … 3 mature professional team, clear responsibilities | Count roles, years and documented responsibilities |
| 25 | In market | Judgement | 1 CEO outside market; 2 one C-suite outside; 3 everyone in market | Memo statement only. Comment flags if unverified |
| 26 | Team churn | Rule | 1 more than one SLT member joined in last 2 years; 3 all SLT > 2 years | `team_tenure_years` > 2 → 3 |
| 27 | Reputation | Judgement | 1 significant concerns … 3 no results | Memo claim only → score with "independent search required" |
| 28 | Governance | Judgement | 1 management-only board … 3 independent NEDs, charter, frequent formal meetings | Facts from memo: INED count, charter, meeting frequency |
| 29 | Stakeholders | Judgement | 1 limited dry powder … 3 large PE fund with significant dry powder | Named investors and stated fund capacity |
| 32 | Customer LTV | Judgement | 1 one-off … 3 repeat for multiple years / long-term contracts | Needs a retention number for a 3 |
| 33 | Revenue growth | **Rule** | 1 < 10% USD growth (L3Y avg); 3 > 30% | Mean of the last 3 audited YoY growth rates: < 10% → 1; 10–30% → 2; > 30% → 3 |
| 34 | Profitability | **Rule** | 1 audited PBT < $0.5m; 2 < $3m; 3 > $3m | Latest audited PBT |
| 35 | Unit profitability | **Rule** | Non-financial GM: < 20% → 1, > 20% → 2, > 40% → 3. Financial NIM: < 10% → 1, > 10% → 2, > 20% → 3 | A company whose primary revenue is lending is tested on NIM = (interest + fee income − finance costs) / average loan book. If NIM fails plausibility check PB-01, it is not reliable: **blank, per AHL's "no information" rule**. GM is shown in the comment for reference |
| 36 | Capital efficiency | **Rule** | Net margin per USD1m capital: < 17.5% → 1; 17.5–30% → 2; > 30% → 3 | PAT / (equity + borrowings), latest audited year |
| 37 | Customer focus | Judgement | 3 clear value proposition, tracks satisfaction | Customer-satisfaction tracking needed for a 3 |
| 38 | Competitive moat | Judgement | 1 few barriers … 3 high barriers | Contracts or tech stated but unverified → max 2 |
| 41 | New products/markets | Judgement | 1 small/low growth … 3 fast-growing with barriers | Stated plans + market size |
| 42 | Funding requirement | Judgement | 1 < $5m over 3 yrs … 3 credible plan to absorb $20m debt | From the funding ask + loan-book plan. Note the template comment on G42 |
| 43 | Use of leverage | **Rule** | 1 loss-making, weak cap table; 3 profitable and can absorb more debt (D:E within ~3x) | PAT > 0 and D:E < 3.0 → 3 |
| 44 | Market size | Judgement | 1 non-essential, single country; 3 essential, multi-country/export | Essential sector + number of countries |

## Evidence caps (code)

The model proposes judgement scores; `engine/scoring.py: evidence_caps` holds the parts of AHL's guide that code can test. A score above the cap is lowered and the comment starts `Capped 3 -> 2: <reason>`.

| Row | Level 3 needs (AHL guide) | Cap when the documents don't show it |
|---|---|---|
| 42 Funding requirement | Credible plan to absorb $20m of debt over 3 years | 2 (1 if the debt request is under $5m) |
| 32 Customer LTV | Multi-year repeat use or long-term contracts | 2 if retention is not quantified |
| 37 Customer focus | Management tracks customer satisfaction | 2 if no tracking is stated |
| 29 Stakeholders | Large PE fund with significant dry powder | 2 if no fund size or dry powder is stated |
| 41 New markets | Fast-growing market with barriers | 2 if no market growth rate is stated |
| 38 Competitive moat | High barriers | 2 while barriers are memo claims only |

Why: on 26 Nov 2026 a smaller fallback model (gemini-3.5-flash-lite) scored these rows 3 and lifted the total from 81.7% to 92.5%. With caps it gives 79.7%; the stronger model's draft is unchanged at 81.7%.

## Judgement prompt (sent verbatim; edit only here and bump `prompt_version`)

```
prompt_version: 2026-11-26.2

You are drafting scores for an investment screening risk matrix. The JSON that follows has:
- rubric: each row number, item, key question and AHL's scoring guide (levels 1-3),
- computed_facts: figures calculated by code from audited statements (treat as correct),
- extraction: facts from the memo (MEMO) and financial statements (FS), each with page and quote.

For each rubric row:
- Score 1, 2 or 3 only against AHL's guide text. Level 2 means between level 1 and level 3.
- If the documents give no information for the row, set score to null. Do not guess.
- Statements in the memo are the company's claims. Say "per memo, unverified" when a score rests on one.
- Evidence must cite doc, page and a quote taken from the extraction. Do not cite anything else.
- Do not infer gender, nationality or ethnicity from names.
- Start `basis` with the guide level met (e.g. "Level 2:"), then the facts behind it.
- Use only figures that appear in the extraction or computed_facts. Never add counts, cycles or totals of
  your own. If a figure is not stated, say "not stated".
- Write plainly. No adjectives such as robust, strong, compelling.
Also return a factual business description (max 60 words) and the customer value proposition as stated.
```

## Overall score

The template computes `Team × 0.35 + Business model × 0.50 + Scale × 0.15`. Bands from template G9:G11: < 50% do not proceed; 50–70% monitor passively; > 70% actively cultivate.

Always report:

1. The score as populated.
2. A **downside sensitivity**: every judgement row one notch lower (min 1).
3. A **rule-only view**: the score from rule-based rows only.

Together these show how much of the result rests on judgement.
