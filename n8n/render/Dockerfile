# n8n for Render: same version as docker-compose, with both workflows imported and published at build time.
# Render's free CPU needs about 6 minutes for the n8n import commands, longer than Render waits for the port,
# so they run here once instead of on every boot. The Gemini credential is stored with a placeholder value;
# the real key is applied at run time through CREDENTIALS_OVERWRITE_DATA, so it is never in the image.
FROM n8nio/n8n:2.46.6
USER root
COPY n8n/AHL_TMS_Screening.workflow.json n8n/AHL_TMS_Screening_Error_Handler.workflow.json /workflows/
COPY n8n/render/start.sh n8n/render/owner.js /render/
RUN sed -i 's/\r$//' /render/start.sh && chmod +x /render/start.sh && chown -R node:node /workflows /render
USER node
ENV N8N_DIAGNOSTICS_ENABLED=false
RUN node -e 'require("fs").writeFileSync("/tmp/cred.json", JSON.stringify([{ id: "geminiHeaderKey1", name: "Gemini API key", type: "httpHeaderAuth", data: { name: "x-goog-api-key", value: "set-at-runtime" } }]))' \
 && n8n import:credentials --input=/tmp/cred.json && rm -f /tmp/cred.json \
 && n8n import:workflow --input=/workflows/AHL_TMS_Screening_Error_Handler.workflow.json \
 && n8n import:workflow --input=/workflows/AHL_TMS_Screening.workflow.json \
 && n8n publish:workflow --id=ahlTmsErrorFlow1 \
 && n8n publish:workflow --id=ahlTmsScreening1
ENTRYPOINT ["tini", "--", "/render/start.sh"]
