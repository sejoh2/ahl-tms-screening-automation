# Data handling

## What leaves the machine

| Data | Sent to | Why |
|---|---|---|
| Memo and financial statements (PDF, base64) | Google Gemini API (`generativelanguage.googleapis.com`) | Extraction of facts and tables |
| Extracted facts and computed figures (JSON) | Google Gemini API | Drafting judgement scores |
| Nothing else | — | The template, the populated workbook, logs and run artefacts stay in `output/` and `logs/` on this machine |

n8n and the engine both run locally in Docker, bound to `127.0.0.1` only.

## Free tier vs paid tier: read before using real deal data

This build used a **free-tier** Gemini key, because the case-study data is fictitious. Google's Gemini API Additional Terms say that for unpaid services:

- Google uses submitted content and responses to provide, improve and develop its products;
- human reviewers may read inputs and outputs (after disconnecting them from the account and key);
- users should not submit sensitive, confidential or personal information.

For paid services, Google states that prompts and responses are not used to improve its products.
Source: [Gemini API Additional Terms of Service](https://ai.google.dev/gemini-api/terms).

**Rule for AHL use:** real memos and founder financials go only through a billed (paid) Gemini project or Vertex AI under AHL's own agreement, approved by compliance. No free keys and no personal accounts. The engine reads the key from `.env`, so switching projects needs no code change.

## Secrets

- `GEMINI_API_KEY` lives only in `.env` (git-ignored) and in n8n's encrypted credential store. `scripts/setup_n8n.py` writes the credential file inside the container, imports it and deletes it.
- Workflow JSON files reference the credential by name. They contain no key.
- The key is sent as the `x-goog-api-key` header, never in a URL, so it doesn't appear in logs.
- Rotate the key after any exposure (for example if it was pasted into a chat or a ticket).

## Personal data

The extraction prompt forbids inferring gender, nationality or ethnicity from names. 2X alignment uses only stated figures (for example "60% women clients"). The memo does not state the gender of managers, so the leadership criterion is reported as "not assessable".

## Retention

Each run keeps its inputs and artefacts in `output/runs/<run_id>/`. Delete the folder to remove a run. `logs/runs.jsonl` keeps metrics only (no document text).
