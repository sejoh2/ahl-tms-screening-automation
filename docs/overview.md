# Project overview

## The task

AHL Venture Partners is a Nairobi-based private-credit fund. Before it lends, an analyst reads the company's investment memo and financial statements, copies the figures into AHL's TMS screening template (Excel), and scores the deal on a risk matrix: team, business model, ability to scale.

The case study asked for a low-code automation that does this for a fictitious borrower, AgriWave Ltd. It required four deliverables: the exported workflow, the completed template, a handover note of two pages or less, and a screen recording of three minutes or less. AHL assesses the accuracy of the extracted data, the quality of the workflow, understanding of low-code automation, and professionalism.

The documents are deliberately inconsistent. The memo's claims disagree with the audited accounts and with AHL's own reference sheets. An automation that copied the memo into the template would produce a confident-looking screen with wrong inputs. So this build treats every figure as a claim to be checked against its source before it reaches the template.

## How the parts connect

```mermaid
flowchart TB
  U[Analyst in a browser] -->|login, upload two PDFs| W[Web app<br/>localhost:8000]
  W -->|start screening: webhook| N[n8n workflow<br/>localhost:5678]
  N -->|1. PDFs| E1[Engine: create run, read page text]
  N -->|2. two calls in parallel| G[Gemini API]
  G -->|facts + tables, each with page and quote| N
  N -->|3. answers| E2[Engine: verify quotes and numbers,<br/>142 checks, rule-based scores]
  N -->|4. judgement draft| G
  N -->|5. draft| E3[Engine: cap unsupported scores,<br/>write AHL template, log run]
  E3 --> X[(Run folder:<br/>workbook, exceptions, sources, log)]
  W -->|live progress, results, downloads, resume| X
  N -.->|any failure| H[n8n error workflow] -.-> X
```

- **The web app** is what analysts use. It handles login, upload, live progress, results, downloads, resuming failed runs, and system health.
- **n8n** runs the process: it calls Gemini (with retries and a fallback branch), calls the engine at each step, routes on the result, and logs failures through an error workflow.
- **Gemini** reads the PDFs and drafts judgement scores. It never computes a ratio or a score that goes into the template.
- **The engine** (Python) does everything that involves a number. It verifies each quote and number against the PDF text, runs the checks, scores the rows AHL defines numerically, caps judgement scores the documents don't support, and writes AHL's template without breaking it.
- **The skills** (`.claude/skills/`) hold the procedure, prompts, check catalogue, AHL rubric and writing rules. The engine reads its prompts from them.

## Tech stack and why each piece was chosen

| Layer | Choice | Why this and not something else |
|---|---|---|
| Orchestration | **n8n 2.46**, self-hosted in Docker | The brief asks for low-code. Power Automate needs a Microsoft 365 licence and Excel, which the build machine didn't have. n8n's community edition is free with no time limit, runs locally next to the engine, and exports as JSON. The n8n Cloud trial lasts 14 days and can't reach a local engine without a public tunnel |
| AI model | **Google Gemini API** (`gemini-3.8-flash`, fallbacks `gemini-3.6-flash`, `gemini-flash-latest`, `gemini-3.5-flash`) | It reads PDFs natively and returns JSON that follows a schema (`responseJsonSchema`), both verified against the live API. A key was available. OpenRouter was considered and not used: its free tier allows 50 requests a day across all free models, and switching on the deadline day would have meant a new client and re-testing for no gain. It is listed as a second provider for later |
| Engine | **Python 3.12, FastAPI**, pdfplumber, rapidfuzz, lxml, PyYAML | Python is the standard tool for checks on financial data. FastAPI gives n8n and the web app one HTTP API. pdfplumber reads PDF page text for citation checks, and rapidfuzz tolerates line breaks in quotes |
| Writing the template | **Direct XML editing** of the `.xlsx` | openpyxl, the usual library, deletes the template's image, threaded comment and country dropdown when it saves. Editing the XML changes only the target cells and keeps every other part byte for byte |
| Web app | **React 18 + TypeScript + Vite**, TanStack Query, React Router; built to static files the engine serves | The standard way to build a maintainable web app: typed API client, routing with real URLs, cached data fetching with polling while a run is live, loading, empty and error states, toasts, a confirm dialog and an upload with progress. A multi-stage Docker build compiles it, so there is still one container to run |
| Login | **Optional** signed session cookie (HMAC-SHA256), off by default (`AUTH_ENABLED=0`) | The case study uses fictitious data, so no login is needed. The code is kept so a login can be switched on before real deal data is used, with no code change |
| Recalculation check | **LibreOffice** (headless, Docker) | There was no Excel on the build machine. LibreOffice opens the filled template, recalculates every formula and proves none returns an error |
| Tests | **pytest** (31 tests) with recorded model output | Tests run offline and give the same result every time. They cover extraction mapping, citation checks, every tie-out, scoring, caps, template integrity, resume and the API |
| Packaging | **Docker Compose** | One command starts n8n and the engine with the same versions everywhere |
| Source control | **GitHub**, private repository | The template is AHL's and the data is a test case, so the repo stays private until access is granted |

## Hosting

The full system runs locally with Docker Compose. For reviewers, a **read-only demo** of the web app can be hosted on Render's free tier (`DEMO_MODE=1`). It has AgriWave's results pre-loaded, sits behind a login, and makes no Gemini calls.

The full system, with n8n, is not hosted on Render free, because ([Render free tier](https://render.com/articles/platforms-with-a-real-free-tier-for-developers-in-2026)):

- free services have no persistent disk, so n8n would lose its workflows, credentials and history whenever Render restarts the service;
- free Postgres is deleted after 30 days, and 512 MB of RAM is tight for n8n;
- free services sleep after 15 minutes idle, so the first visit takes about a minute;
- a public upload page would let anyone spend the Gemini quota. Demo mode removes uploads.

Running the full system online needs a paid Render plan (or similar) with a persistent disk, plus a paid Gemini project.

## What it found on AgriWave

See [checks-and-findings.md](checks-and-findings.md) for all 142 checks. The headline items:

- **Capital efficiency** is 21.8% on audited 2024 figures, not the memo's 32%. This moves the score from 3 to 2.
- **Implied loan yield of 271%** if interest and fees are 65% of revenue. Most revenue is probably input sales, so NIM is left blank.
- **Reported EBITDA** leaves out other operating income in 2023 to 2025.
- **The cash flow** doesn't reconcile to cash in any year.
- **The 2025 budget** has a subtotal error and a $600k retained-earnings gap, and adds only $1.0m of new debt against a $6m request.
- **The funding ask** is stated as $10m of senior debt on p.1 and as $6m debt plus $4m equity on p.3.
- **Ghana** is called Tier 2 in the memo; AHL lists it as Tier 1.

The draft score is 81.7% ("Actively cultivate"). It falls to 59.9% if every judgement row is one notch lower, so the run is flagged NEEDS_REVIEW.
