# Screen recording script (3 minutes)

The submitted video, [docs/video/AHL_TMS_demo.mp4](video/AHL_TMS_demo.mp4), was recorded from the hosted copy with `scripts/record_demo.py`: about 2.5 minutes, subtitles burned in, no audio. This script is for recording the same walk-through by hand, with voice.

## Before recording

- Run `docker compose up -d`. Open three browser tabs:
  1. the web app at http://localhost:8000 (no login);
  2. the n8n workflow at http://localhost:5678 (open "AHL TMS screening");
  3. the GitHub repo or VS Code at `.claude/skills/`.
- In the web app, open the finished AgriWave run so it is one click away.
- A live screening takes 3 to 4 minutes, longer when Gemini is busy. Start one at 0:20 and keep talking; if it is still running at 1:30, switch to the finished run and say so.
- Each live run uses 3 to 4 Gemini requests on the free tier (20 a day per model). Do one test run before recording.

## Script

| Time | Show | Say |
|---|---|---|
| 0:00–0:20 | Web app, Screenings page | "AHL screens deals by copying figures from a memo into the TMS template. I automated that, but most of the work is checking every number against its source before anyone relies on it." |
| 0:20–0:45 | New screening: drop both PDFs, press **Start screening**. The run page opens with the progress steps | "An analyst signs in, uploads the memo and the financials and presses start. The web app hands the files to an n8n workflow, and this page follows each step." |
| 0:45–1:15 | n8n tab: the workflow canvas | "n8n does the orchestration. It asks Gemini twice in parallel, once for facts and once for the financial tables, and each value has to come back with its page and a quote. If Gemini fails, this branch hands the request to the engine, which tries three other models. That happened for real this morning." |
| 1:15–1:30 | VS Code: `.claude/skills/` | "The prompts, the 142 checks, AHL's scoring guide and my writing rules live in these five skill files, so the team can change them without touching code." |
| 1:30–2:20 | Web app: the finished AgriWave run. Score card, then **Exceptions** (High filter), **Risk matrix**, **Sources** | "Score 81.7%, but 59.9% if every judgement call drops one notch, so it's flagged for review. Every quote and number was found on its cited page. The exceptions are the analyst's to-do list: the memo's 32% capital efficiency is 21.8% on audited figures, a 271% implied loan yield, EBITDA that leaves out other income, a cash flow that never reconciles, Ghana's tier misstated. Rule rows are scored by code. Judgement rows are Gemini drafts, and code caps any score the documents don't support." |
| 2:20–2:40 | Press **Download workbook**; show it in Excel: Financial Overview, TMS Assessment, Exceptions & Sources | "This is AHL's own template, filled in, with its formulas, comments and dropdowns intact, plus an exceptions sheet with sources." |
| 2:40–3:00 | Web app: **System** page | "The system page shows the engine, n8n and Gemini. Failed runs can be resumed from where they stopped. Real deals need a paid Gemini key, because Google can use free-tier data. Next step: test it on past AHL deals. Thank you." |
