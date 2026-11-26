# Runbook

## 1. First-time setup (about 10 minutes)

| Step | Command / action | Check |
|---|---|---|
| 1 | Install Docker Desktop and Python 3.12 | `docker version`, `python --version` |
| 2 | `cp .env.example .env` and set `GEMINI_API_KEY` (paid project for real data, see [data-handling](data-handling.md)) | — |
| 3 | `docker compose up -d --build` | `curl localhost:8000/health` returns `"ok": true` |
| 4 | `python scripts/setup_n8n.py` | Prints the n8n and web app URLs. The local login is in `.env` (`N8N_OWNER_EMAIL`, `N8N_OWNER_PASSWORD`) |
| 5 | Open http://localhost:5678, log in, open "AHL TMS screening" | 17 nodes; the workflow shows as published. Only needed to inspect the workflow; the web app starts it |

## 2. Screening a deal

1. Open **http://localhost:8000**. There is no login (`AUTH_ENABLED=0`; set it to 1 to require `APP_USERNAME` / `APP_PASSWORD`).
2. Choose **New screening**, add the memo PDF and the financial statements PDF, then press **Start screening**.
3. The run page shows each stage as it happens (2–4 minutes; longer when Gemini is busy). If a stage fails, press **Resume run**: it continues from the last saved step.
4. Read the **Exceptions** tab first (High items), then **Risk matrix**, **Sources** and **DD areas**. Download the workbook from the run page; the same exceptions are on its **Exceptions & Sources** sheet. Work through the High items first. Each one names the source page and the next step.
5. Confirm or change every score marked `DRAFT` in TMS Assessment column E. Rule-based scores change only if the inputs are wrong.
6. Hold the management call, update B2 and the judgement rows, then share the workbook for the Deal Team meeting (User Guide, step 5).

## 3. Monitoring

| What | Where | Healthy |
|---|---|---|
| Run history and quality | Web app → Screenings (or `python -m engine.cli runs`) | Quotes and numbers verified = total; template intact |
| One run in detail | `output/runs/<run_id>/run.json` | `status` READY or NEEDS_REVIEW; `timings_ms`; `model_probe` |
| Failed runs | Same log, status `FAILED`, run id `n8n-exec-<n>` | Written by the n8n error workflow, with the failed node and error |
| n8n executions | n8n → Executions | Green; a red one has a matching FAILED line in the run log |
| Engine, n8n, Gemini | Web app → System (press "Check Gemini models" to test the model chain) | All up |

**Alert conditions** (from the `tms-screening` skill): quotes verified below 90%, fact-key coverage below 95%, template integrity false, or any `FAILED` run.

## 4. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Web app says "n8n returned HTTP 404/500" or "not reachable" | Workflow not published, n8n restarted before publish, or n8n down | `docker compose exec n8n n8n publish:workflow --id=ahlTmsScreening1`, then `docker compose restart n8n` |
| Run hangs on a Gemini node | Model overloaded (HTTP 503 or no response) | The engine probes models when a run starts and uses the first healthy one. Check `model_probe` in `run.json`; resubmit, or reorder `GEMINI_FALLBACK_MODELS` in `.env` |
| `HTTP 400 ... too many states` | Schema made too complex after an edit | Keep facts as the flat key list; split new tables into their own call |
| `Template differs from the version field_map.yaml was built for` | AHL changed the template | See section 5 |
| Quote checks fail on every field | Scanned PDF (no text layer) | `run.json` shows `text_layer_ok: false`. OCR the PDF first |
| `NEEDS_REVIEW` on every run | Expected while any High finding exists | Clear the High items; the status is a review gate, not an error |
| Run `FAILED` at a Gemini step (all models 503 or quota) | Google-side outage or daily free-tier quota | `python -m engine.cli resume <run_id>` later. It reuses the saved extraction and checks, so no quota is spent twice. Set `GEMINI_ATTEMPTS_PER_MODEL=1` to cut retries during an outage |

## 5. When AHL changes the template

1. Copy the new file to `template/TMS_Screening_Template.xlsx`.
2. Run `python -m engine.cli discover-template`. It prints the new hash and the yellow input cells per sheet.
3. Update `config/field_map.yaml` (sheet parts, rows, `sha256`) and the rubric rows in `engine/scoring.py` if rows moved.
4. Run `pytest` and one replay run. Recalculate to check formulas:
   `docker build -t tms-recalc tools/recalc` then `docker run --rm -v "$PWD/output:/work" tms-recalc /work/runs/<id>/<file>.xlsx /work/recalc`.

## 6. Changing a rule or a threshold

- AHL scoring thresholds: these are AHL's guide text. Change the template, then `engine/scoring.py`, and update the `tms-scoring-rubric` skill in the same commit.
- Policy settings (tolerances, plausibility limits): `config/policy.yaml`. Every output names them as policy.
- Prompts: edit the fenced block in the skill (`memo-extraction` or `tms-scoring-rubric`) and bump `prompt_version`. The engine reads prompts from the skills, so there is one source of truth.

## 7. Key rotation

1. Create a new key in Google AI Studio (or the Cloud console for a paid project).
2. Update `.env`, then `docker compose up -d tms-engine` and `python scripts/setup_n8n.py` (re-imports the credential).
3. Revoke the old key.
4. Hosted copy: run `python scripts/render_deploy.py` again; it copies the new key to both Render services and redeploys.

## 8. Hosted copy on Render

| | |
|---|---|
| Web app | https://ahl-tms-engine.onrender.com |
| n8n | https://ahl-tms-n8n.onrender.com (login in `.env`: `N8N_OWNER_EMAIL` / `N8N_OWNER_PASSWORD`) |

- Deploy or update: put `RENDER_API_KEY` in `.env`, push to `main`, then `python scripts/render_deploy.py`. It finds both services by name, sets their environment variables from `.env` (secrets are never printed) and waits until both deploys are live.
- After 15 idle minutes both services sleep. Open the web app first and wait for "Engine" to show in the sidebar; that also wakes n8n.
- A restart clears runs made on the hosted copy and n8n's execution history (no persistent disk on the free plan). The AgriWave results are seeded back on start. Download any workbook you want to keep.
- Logs: Render dashboard, service, Logs. n8n prints "n8n owner account ready" once its start script has finished.
