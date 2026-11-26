---
name: tms-screening
description: End-to-end procedure for screening a deal into AHL's TMS template from an investment memo and financial statements. Use when running, changing or debugging the screening pipeline, or when asked to screen a new company.
---

# TMS screening: end-to-end procedure

This skill is the contract for every screening run. The other skills hold the detail:

| Stage | Skill | Output |
|---|---|---|
| 2. Extract | `memo-extraction` | `extraction.json` |
| 3. Verify | `financial-tieout` | `checks.json` |
| 4. Score | `tms-scoring-rubric` | `scores.json` |
| 5–6. Write | `analyst-writing` | cell comments, exceptions text, handover note |

## Principles

1. **The model reads, code decides.** The LLM extracts values and quotes. Python computes every ratio, subtotal, tier lookup and rule-based score. The LLM never does arithmetic that lands in the template.
2. **Every value has a source.** Each populated cell traces to a document, page and verbatim quote, or to a named calculation over sourced values. No source means the cell stays blank and an exception is raised.
3. **Audited figures beat memo claims.** When the memo and the financial statements disagree, the template takes the audited figure and the exception log records the memo claim.
4. **The template is AHL's, not ours.** Write only mapped input cells. Never reformat, never drop parts (images, threaded comments, data validations). Any template fix is listed in the run report.
5. **A human signs off.** The output is a draft until an analyst clears every High exception. The workbook says so on the Exceptions sheet.

## Stages

| # | Stage | What happens | Fails when |
|---|---|---|---|
| 1 | Intake | Hash both PDFs (SHA-256) and extract page text with pdfplumber. Create `run_id` = UTC timestamp + first 8 chars of the memo hash. | PDF unreadable, or under 200 characters per page (scanned: needs OCR) |
| 2 | Extract | Send both PDFs to Gemini with `config/extraction_schema.json` and the prompt in `memo-extraction`. Save the raw response. | Invalid JSON, schema mismatch, or required field missing |
| 3 | Verify | Confirm each quote appears on its cited page (fuzzy ≥ 90). Run the tie-out and claim checks. | Never fails the run. Findings go to the exceptions log |
| 4 | Score | Apply the rubric. Rule-based rows come from code; judgement rows are model drafts marked `DRAFT` | — |
| 5 | Populate | Patch template XML through `config/field_map.yaml`, add the "Exceptions & Sources" sheet, and set full recalculation on open | Template hash differs from the known version (mapping may be stale) |
| 6 | Review gate | Status = `READY` if there are no High exceptions, otherwise `NEEDS_REVIEW` | — |
| 7 | Package | Write the xlsx, `exceptions.csv`, `extraction.json`, `run.json` and one line in `logs/runs.jsonl` | — |

## Commands

```bash
# Full stack (n8n + engine)
docker compose up -d                 # n8n on http://localhost:5678, engine on :8000
# Engine only, live Gemini calls (no n8n)
python -m engine.cli run --memo input/memo.pdf --fs input/financials.pdf
# Replay saved model output (no API call)
python -m engine.cli run --extraction output/runs/<run_id>/extraction.json --judgement output/runs/<run_id>/judgement.json
# Run-history summary (monitoring)
python -m engine.cli runs
# Tests
pytest -q
```

## Definition of done for a run

- [ ] Every Financial Overview input cell for the 4 mapped years is filled or has an exception.
- [ ] Balance-sheet check (row 58) and cash-flow check (row 85) values are either 0 or explained in the exceptions log.
- [ ] No `#N/A`, `#REF!` or `#DIV/0!` in TMS Assessment after recalculation.
- [ ] Every risk-matrix score has a comment with evidence and page reference, or a blank score with the reason.
- [ ] The template integrity check passes: image, threaded comment, comments and data validations are still present.
- [ ] `run.json` has been written with metrics (see Monitoring).

## Monitoring (written to `run.json` and appended to `logs/runs.jsonl`)

| Metric | Meaning | Alert if |
|---|---|---|
| `fields_extracted / fields_expected` | Extraction coverage | < 95% |
| `quotes_verified / quotes_total` | Citation accuracy | < 90% |
| `exceptions_by_severity` | High / Medium / Low counts | High > 0 → `NEEDS_REVIEW` |
| `template_integrity` | Parts preserved | false → fail the run |
| `duration_ms` by stage | Performance | extract > 120 s |
| `model`, `prompt_version`, `schema_version` | Reproducibility | — |

## When the template changes

1. Compute the new template hash and compare it with `field_map.yaml: template.sha256`.
2. Re-run the cell-discovery script (`python -m engine.cli discover-template`) to list the yellow input cells.
3. Update `field_map.yaml`, then run `pytest tests/test_populate.py`.
