#!/bin/sh
# n8n start-up for hosts without a persistent disk (Render free).
# Every boot: import the Gemini credential and both workflows, publish them, start n8n,
# then create the owner account. Secrets come from environment variables, never from files in git.
set -e

node -e '
const k = process.env.GEMINI_API_KEY;
if (!k) { console.error("GEMINI_API_KEY is not set"); process.exit(1); }
require("fs").writeFileSync("/tmp/cred.json", JSON.stringify([{ id: "geminiHeaderKey1", name: "Gemini API key",
  type: "httpHeaderAuth", data: { name: "x-goog-api-key", value: k } }]));'
n8n import:credentials --input=/tmp/cred.json
rm -f /tmp/cred.json

for wf in AHL_TMS_Screening_Error_Handler AHL_TMS_Screening; do
  n8n import:workflow --input="/workflows/$wf.workflow.json"
done
for id in ahlTmsErrorFlow1 ahlTmsScreening1; do
  n8n publish:workflow --id="$id"
done

n8n start &
N8N_PID=$!
node /render/owner.js || echo "owner setup did not complete; see log above"
wait "$N8N_PID"
