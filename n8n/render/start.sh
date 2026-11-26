#!/bin/sh
# n8n start-up on Render. Workflows and the credential were imported when the image was built,
# so n8n opens its port within seconds. The Gemini key comes from CREDENTIALS_OVERWRITE_DATA
# (set by scripts/render_deploy.py); the owner login is created once n8n answers.
set -e
n8n start &
N8N_PID=$!
node /render/owner.js || echo "owner setup did not complete; see log above"
wait "$N8N_PID"
