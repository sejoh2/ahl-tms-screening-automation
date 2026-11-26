# Architecture

## Components

| Component | Runs as | Responsibility |
|---|---|---|
| Web app | Served by the engine: `localhost:8000`, hosted at https://ahl-tms-engine.onrender.com | Upload, live progress, results (score, exceptions, risk matrix, TMS fields, DD areas, financials, sources, run log), downloads, resume, system health |
| n8n 2.46.6 | Docker: `localhost:5678`, hosted at https://ahl-tms-n8n.onrender.com | Webhook started by the web app, calls to Gemini (visible, with retries and an engine fallback branch), routing on status, error workflow |
| tms-engine 1.0.0 | Docker (Python 3.12, FastAPI), `localhost:8000` | Builds Gemini requests, verifies answers, runs checks and rule-based scores, writes the template, logs runs |
| Gemini API | Google | Model chain from `GEMINI_MODEL` and `GEMINI_FALLBACK_MODELS`. Deliverable run: `gemini-3.8-flash` extraction, `gemini-3.5-flash` judgement. Current setting (free quota): `gemini-3.5-flash-lite`, then `gemini-3.1-flash-lite`, `gemini-3.5-flash`, `gemini-3.8-flash` |
| tms-recalc | Docker (LibreOffice, on demand) | Recalculates the workbook and renders a PDF, to prove the formulas resolve |

## Flow (n8n workflow "AHL TMS screening")

| # | Node | Calls | Output |
|---|---|---|---|
| 1 | Web app: new screening | Webhook, called by the web app (`POST /api/screenings`) | Two PDFs as binary |
| 2 | Create run (engine) | `POST /runs` (with the n8n execution id) | `run_id`, page counts, the two Gemini request bodies |
| 3 | Respond: run started | Respond to Webhook | Returns `run_id` to the web app at once; the run page then follows progress |
| 4a | Gemini: extract facts | `models/{model}:generateContent` | ~95 facts, each `{key, value, page, quote}` |
| 4b | Gemini: extract financials | same, in parallel | Every statement row, in printed order, with page |
| 4c | Engine fallback: facts / financials | Error branch → `POST /runs/{id}/gemini/{part}` | Same response, from the first model in the chain that answers |
| 5 | Tag + Merge | n8n Set / Merge | `{facts, financials}` |
| 6 | Verify (engine) | `POST /runs/{id}/extraction` | Citation and tie-out results, rule scores, the judgement request |
| 7 | Gemini: draft judgement scores (+ fallback) | `generateContent` | 12 rows: score or null, basis, evidence, what would change it |
| 8 | Populate template (engine) | `POST /runs/{id}/judgement` | Caps applied, workbook written, status, metrics |
| 9 | Ready or needs review? | If on `status` | Ends on "Ready" or "Needs analyst review" |

The Gemini nodes retry 3 times, 5 s apart. Any node failure triggers "AHL TMS screening - error handler", which posts the failed node and error to `POST /runs/{id}/fail`. That writes a `FAILED` line to the run log.

## Data contracts

| Artefact (`output/runs/<run_id>/`) | Content |
|---|---|
| `memo.pdf`, `financials.pdf`, `texts.json` | Inputs and their page text (used to verify quotes) |
| `extraction.json` | Raw model output, both calls merged |
| `citations.json` | Quote check per fact; number-on-page check per financial value |
| `checks.json` | Every check result: `{id, year, expected, actual, diff, status, severity, message, sources}` |
| `rule_scores.json`, `judgement.json` | Scores before merging |
| `<Company>_TMS_Screening_<date>.xlsx` | AHL template, populated, plus "Exceptions & Sources" and "Source Extract" sheets |
| `exceptions.csv` | Failed and informational checks, High first |
| `cell_changes.json`, `populate_report.json` | Every cell written (old → new, reason), template fixes, integrity result |
| `run.json` | Inputs' hashes, models, tokens, timings per stage, quality metrics, status |

## Why the engine patches XML instead of using openpyxl

Loading and saving AHL's template with openpyxl drops its image, its threaded comment (G42) and the x14 data validation that drives the B12 country dropdown. `engine/populate_xml.py` edits only the `<c>` elements it needs inside the sheet XML and copies every other part byte for byte. A test (`test_template_parts_survive_byte_for_byte`) and an integrity check after every run enforce this.

## Why extraction is two calls

One schema covering facts and tables exceeded Gemini's schema-complexity limit (HTTP 400 "too many states for serving"). Facts use a flat `{key, item, value, page, quote}` list, and tables use one row object. Both calls run in parallel, so the split adds no time.

## Scoring model

| Row type | Rows | Who scores |
|---|---|---|
| Rule-based | 26 team churn, 33 revenue growth, 34 profitability, 35 unit profitability, 36 capital efficiency, 43 leverage | Code, from audited figures and AHL's thresholds |
| Judgement | 23–25, 27–29, 32, 37, 38, 41, 42, 44 | Gemini draft against AHL's guide text, marked DRAFT; quotes verified |

The overall score uses the template's own formula (35% team, 50% business model, 15% scale). Blank rows (no information) drop out of the denominator. The Exceptions sheet also shows the score with every judgement row one notch lower, and the score from rule-based rows only.
