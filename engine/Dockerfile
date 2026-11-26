FROM python:3.12-slim
WORKDIR /app
COPY engine/requirements.txt engine/requirements.txt
RUN pip install --no-cache-dir -r engine/requirements.txt
COPY engine engine
COPY config config
COPY template template
COPY .claude/skills .claude/skills
ENV TMS_ROOT=/app PYTHONUNBUFFERED=1
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --retries=5 CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "engine.app:app", "--host", "0.0.0.0", "--port", "8000"]
