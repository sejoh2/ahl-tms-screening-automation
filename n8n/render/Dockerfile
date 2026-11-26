# n8n for Render: same version as docker-compose, with the workflows baked in and a start script
# that re-creates credential, workflows and owner on every boot (Render free has no persistent disk).
FROM n8nio/n8n:2.46.6
USER root
COPY n8n/AHL_TMS_Screening.workflow.json n8n/AHL_TMS_Screening_Error_Handler.workflow.json /workflows/
COPY n8n/render/start.sh n8n/render/owner.js /render/
RUN sed -i 's/\r$//' /render/start.sh && chmod +x /render/start.sh && chown -R node:node /workflows /render
USER node
ENTRYPOINT ["tini", "--", "/render/start.sh"]
