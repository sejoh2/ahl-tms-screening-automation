"""One-time local n8n setup: owner account, Gemini credential, workflow import and publish.

Run after `docker compose up -d`:  python scripts/setup_n8n.py
Reads GEMINI_API_KEY, N8N_OWNER_EMAIL and N8N_OWNER_PASSWORD from .env. Nothing secret is written to the repo:
the credential file is created inside the container, imported (n8n encrypts it) and deleted.
"""
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"


def env() -> dict:
    vals = {}
    for line in ENV.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip()
    return vals


def compose(*args, stdin: str | None = None) -> str:
    r = subprocess.run(["docker", "compose", *args], cwd=ROOT, input=stdin, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"docker compose {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
    return r.stdout


def main():
    e = env()
    if not e.get("GEMINI_API_KEY"):
        sys.exit("GEMINI_API_KEY missing in .env")
    if not e.get("N8N_OWNER_PASSWORD"):
        e["N8N_OWNER_EMAIL"] = e.get("N8N_OWNER_EMAIL") or "owner@local.test"
        e["N8N_OWNER_PASSWORD"] = "Tms-" + secrets.token_urlsafe(12) + "9a"
        with ENV.open("a", encoding="utf-8") as f:
            f.write(f"\n# Local n8n login (created by scripts/setup_n8n.py)\nN8N_OWNER_EMAIL={e['N8N_OWNER_EMAIL']}\nN8N_OWNER_PASSWORD={e['N8N_OWNER_PASSWORD']}\n")

    for _ in range(60):
        try:
            urllib.request.urlopen("http://localhost:5678/healthz", timeout=3)
            break
        except Exception:
            time.sleep(2)
    body = json.dumps({"email": e["N8N_OWNER_EMAIL"], "firstName": "Joseph", "lastName": "Kyalo", "password": e["N8N_OWNER_PASSWORD"]}).encode()
    try:
        req = urllib.request.Request("http://localhost:5678/rest/owner/setup", data=body, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=15)
        print("owner account created:", e["N8N_OWNER_EMAIL"])
    except urllib.error.HTTPError as err:
        print("owner setup skipped (already set up?):", err.code)

    cred = [{"id": "geminiHeaderKey1", "name": "Gemini API key", "type": "httpHeaderAuth",
             "data": {"name": "x-goog-api-key", "value": e["GEMINI_API_KEY"]}}]
    compose("exec", "-T", "n8n", "sh", "-c", "cat > /tmp/cred.json", stdin=json.dumps(cred))
    print(compose("exec", "-T", "n8n", "sh", "-c", "n8n import:credentials --input=/tmp/cred.json; rm -f /tmp/cred.json").strip()[-200:])
    for wf in ("AHL_TMS_Screening_Error_Handler.workflow.json", "AHL_TMS_Screening.workflow.json"):
        print(compose("exec", "-T", "n8n", "n8n", "import:workflow", f"--input=/workflows/{wf}").strip()[-200:])
    for wid in ("ahlTmsErrorFlow1", "ahlTmsScreening1"):
        print(compose("exec", "-T", "n8n", "n8n", "publish:workflow", f"--id={wid}").strip()[-200:])
    compose("restart", "n8n")
    print("\nn8n:  http://localhost:5678   (login in .env: N8N_OWNER_EMAIL / N8N_OWNER_PASSWORD)")
    print("web app: http://localhost:8000   (login in .env: APP_USERNAME / APP_PASSWORD)")


if __name__ == "__main__":
    main()
