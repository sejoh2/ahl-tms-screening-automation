# Screen recording script (3 minutes)

**Before recording**
- `docker compose up -d`, then open these tabs: n8n workflow (http://localhost:5678), the form (http://localhost:5678/form/ahl-screening), and VS Code at the repo.
- Have a finished workbook open in Excel (`deliverables/AgriWave_Ltd_TMS_Screening.xlsx`) and a terminal in the repo.
- A live run takes about 2.5 minutes. Start it at 0:20 and talk over it; the result appears near 2:30. If Gemini is down, show the last successful execution in n8n → Executions instead and say so.
- Free-tier quota: each live run uses 3 to 4 Gemini requests. Check one test run works before recording.

| Time | Show | Say |
|---|---|---|
| 0:00–0:20 | Title slide or the README | "AHL screens deals by copying figures from memos into the TMS template. I automated that, but the point is not the copying. It's checking every number against the source before anyone relies on it." |
| 0:20–0:45 | Form: upload memo and financials, click **Screen this deal**. Switch to the n8n canvas | "The analyst uploads two PDFs. n8n sends them to Gemini twice in parallel: once for facts and claims, once for the financial tables. Each Gemini call retries three times, and if it still fails, the engine tries three other models. You can see that branch here." |
| 0:45–1:15 | n8n canvas: point at Verify, Judgement, Populate, the review gate | "Gemini only reads. Code decides. The engine checks that every quote is on the page it cites and every number is printed there. Then it runs about 140 checks: does the P&L add up, does the cash flow reconcile, do the memo's claims match the audited accounts and AHL's own country list." |
| 1:15–1:35 | VS Code: `.claude/skills/` folder, open `financial-tieout/SKILL.md` | "The procedure, prompts, checks and AHL's rubric live in five skills. The engine reads its prompts from them, so analysts change one file, not code." |
| 1:35–2:20 | Excel: Financial Overview (yellow cells filled), TMS Assessment (scores, DRAFT comments, DD list), then **Exceptions & Sources** | "This is AHL's template, filled in, with its formulas, comments and dropdowns intact. Rule-based rows like growth and capital efficiency are scored by code. Judgement rows are drafts with page references. The Exceptions sheet is the analyst's to-do list. On AgriWave it found the memo's 32% capital efficiency is 21.8% on audited figures, a 271% implied loan yield, EBITDA that leaves out other income, a cash flow that never reconciles, and Ghana's tier misstated. Score 81.7%, but 59.9% if every judgement call drops one notch, so it goes to review." |
| 2:20–2:45 | Terminal: `python -m engine.cli runs`, then `pytest -q` | "Every run is logged with its quality metrics. Failed runs are logged too: this morning it caught real Gemini outages. There are 29 tests on recorded model output." |
| 2:45–3:00 | README "Data handling" or the handover note | "Limits: I used a free Gemini key on fictitious data. Real deals need a paid project, because Google can use free-tier data. Next step is to test it on past AHL deals. Thank you." |
