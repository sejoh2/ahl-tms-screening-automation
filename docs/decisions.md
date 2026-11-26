# Decision log

| # | Decision | Alternatives considered | Reason |
|---|---|---|---|
| 1 | **n8n (self-hosted, Docker)** for the visible workflow | Power Automate, Zapier, Make, n8n Cloud trial | No Microsoft 365 licence or Excel on the build machine. n8n Community Edition is free with no time limit and exports as JSON. The Cloud trial (14 days) can't reach a local engine without a public tunnel |
| 2 | **Gemini API** for extraction | Claude, OpenRouter | Key available; native PDF input; JSON Schema output (`responseJsonSchema`), verified against the live API |
| 3 | **Model reads, code decides** | Ask the model for ratios and scores | Models misread or invent numbers. Ratios, tie-outs, tiers and rule-based scores are deterministic in Python and tested |
| 4 | **Quote + page for every value**, then verify against PDF text | Trust the model output | Catches invented text and wrong pages (tests prove both). AgriWave: 94/94 quotes, 360/360 numbers verified |
| 5 | **Two extraction calls** (facts, tables) | One call | One schema exceeded Gemini's complexity limit (HTTP 400). The calls run in parallel |
| 6 | **Patch sheet XML** to write the template | openpyxl | openpyxl drops the image, threaded comment and x14 country dropdown. The XML patch keeps every other part byte for byte |
| 7 | **Audited figures over memo claims** | Use the memo's Selected Financials | The memo's capital-efficiency and tier claims do not match the audited accounts or AHL's own country list |
| 8 | **B8 = $6m** (debt only) | $10m total | AHL lends. The memo's $10m includes $4m equity; both statements are recorded on the Exceptions sheet |
| 9 | **Template EBITDA reconciled to reported** (row 14 holds the gap) | Leave line items unreconciled | Keeps template PBT and PAT equal to the audited figures; the gap (other operating income left out) is a High exception |
| 10 | **Loan book (current + non-current) in row 38** | Trade receivables in row 38 | Rows 97 and 109 (asset coverage, RLC) read row 38 as "loan receivables" |
| 11 | **AHL loan amount in L99**, as the template asks | Pro forma in the 2024 column | The template's own input says "Insert AHL Loan Amount" and L102 = L99. The 2024 pro forma (1.36x) is in the security comment |
| 12 | **Blank, not guessed**, when information is missing | Model's best guess | AHL's rubric says "No information - blank". Deal origination and NIM are blank, with the reason |
| 13 | **No inference from names** | Infer gender from first names | Gender, nationality and ethnicity are only used when stated. 2X leadership is "not assessable" |
| 14 | **Template fixes are applied and listed**, not hidden | Leave the bugs | FX lookups returned #N/A for 2025, F7 used the wrong year, and the score dropdown blocked comments. Each fix is listed on the Exceptions sheet |
| 15 | **Model health probe** at run start | Fixed model | In a live run gemini-3.8-flash hung while gemini-3.6-flash answered in 2 s. n8n now receives a model that has just answered |
| 16 | **Prompts live in the skills** | Prompts in code | One source of truth for analysts and the engine; `prompt_version` is recorded per run |
| 17 | **Thresholds split into sourced vs policy** | Mixed | Sourced values carry a citation (tax rates, 2X, AHL products). Policy values sit in `config/policy.yaml` for AHL to set |
| 18 | **Resumable runs** | Start again from upload | On 26 Nov every Gemini model returned 503 at the judgement step after extraction had succeeded. `engine.cli resume` continues from the last saved stage |
| 19 | **Evidence caps on judgement scores** | Trust the model draft | A smaller fallback model scored five rows at level 3 without the evidence AHL's guide requires (92.5% vs 81.7%). Code now caps those rows; with caps the two models land at 79.7% and 81.7% |
| 20 | **Web app as the front door**; n8n behind it | Analysts use the n8n form or a terminal | AHL staff shouldn't need a terminal or the n8n editor. The web app handles upload, progress, results, downloads and resume. It starts the n8n workflow through a webhook, so n8n still orchestrates |
| 21 | **Login on the web app** (signed cookie, credentials from environment variables, rate limit) | No login (local only) | The results contain deal data, and a hosted copy is public by default. No extra dependency or database |
| 22 | **Render: read-only demo only** (`DEMO_MODE=1`) | Host the full system on Render free | Render free has no persistent disk (n8n would lose workflows and credentials on restart), Postgres expires after 30 days, services sleep after 15 minutes, and a public upload page could spend the Gemini quota |
| 23 | **Stay on Gemini**; OpenRouter later as a second provider | Switch to OpenRouter free models | OpenRouter's free tier allows 50 requests a day across all free models, and PDF and schema support varies by model. Switching on the deadline day added risk for no gain |
| 24 | **React + TypeScript web app** (Vite, TanStack Query, React Router) replaces the first hand-written pages | Keep plain HTML and JavaScript | A web app that people use needs real URLs, cached data with live polling, loading, empty and error states, and typed calls to the API. React and TypeScript are the common way to build that and easy to hand over. It is still served by the engine from one container |
| 25 | **Login off by default** (`AUTH_ENABLED=0`) | Login always on | Test data only. The login code stays and can be switched on for real deal data. n8n keeps its own login, which can't be disabled in current n8n; analysts don't need it because the web app starts the workflow |
| 26 | **No model health check at the start of each run** | Check every model before each run | On the free tier each check costs one request per model (up to 4 per run). The engine fallback already skips a model that is out of quota or not available |

| 27 | **Full system on Render free: two services, n8n re-configures itself on every boot** | Read-only demo only; paid plan with a disk | Reviewers can run a screening, not just look at one. The free plan has no disk, so state that must survive (credential, workflows, owner, AgriWave results) is rebuilt from the image and environment variables at start. Runs made online are lost on restart, which is acceptable for a test case |
| 28 | **Deploy through the Render API from a script** (`scripts/render_deploy.py`) | Click through the dashboard; Blueprint file | Repeatable, sets secrets from `.env` without them appearing in git or chat, and waits for both deploys to go live |
