"""Deploy the full system (engine + web app, and n8n) to Render through the Render API.

Usage: python scripts/render_deploy.py
Reads RENDER_API_KEY, GEMINI_API_KEY, model names and the n8n login from .env; secrets go to Render
as environment variables and are never printed or committed. Safe to re-run: services are found by
name and updated, then redeployed.
"""
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/sejoh2/ahl-tms-screening-automation"
BRANCH = "main"
REGION = "frankfurt"   # closest Render region to Nairobi
ENGINE, N8N = "ahl-tms-engine", "ahl-tms-n8n"


def env() -> dict:
    vals = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip()
    return vals


E = env()


def api(method, path, body=None):
    req = urllib.request.Request("https://api.render.com/v1" + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {E['RENDER_API_KEY']}", "Accept": "application/json",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as err:
        sys.exit(f"Render API {method} {path} -> {err.code}: {err.read().decode()[:500]}")


def find(name):
    for s in api("GET", f"/services?name={name}&limit=20"):
        if s["service"]["name"] == name:
            return s["service"]
    return None


def ensure(name, dockerfile, health, port):
    svc = find(name)
    if svc:
        print(f"{name}: exists ({svc['serviceDetails']['url']})")
        return svc
    owner = api("GET", "/owners?limit=20")[0]["owner"]["id"]
    body = {
        "type": "web_service", "name": name, "ownerId": owner, "repo": REPO, "branch": BRANCH, "autoDeploy": "no",
        "envVars": [{"key": "PORT", "value": str(port)}],
        "serviceDetails": {"runtime": "docker", "plan": "free", "region": REGION, "healthCheckPath": health,
                           "envSpecificDetails": {"dockerfilePath": dockerfile, "dockerContext": "."}},
    }
    svc = api("POST", "/services", body)["service"]
    print(f"{name}: created ({svc['serviceDetails']['url']})")
    return svc


def set_env(svc, values: dict):
    api("PUT", f"/services/{svc['id']}/env-vars", [{"key": k, "value": v} for k, v in values.items()])
    print(f"{svc['name']}: {len(values)} environment variables set ({', '.join(sorted(values))})")


def deploy(svc):
    d = api("POST", f"/services/{svc['id']}/deploys", {"clearCache": "do_not_clear"})
    return d["id"]


def wait(svc, deploy_id, limit=1500):
    t0 = time.time()
    status = ""
    while time.time() - t0 < limit:
        try:
            status = api("GET", f"/services/{svc['id']}/deploys/{deploy_id}")["status"]
        except urllib.error.URLError as err:   # local network blip: keep waiting
            print(f"{svc['name']}: status check failed ({err.reason}); retrying")
        if status in ("live", "build_failed", "update_failed", "canceled", "deactivated", "pre_deploy_failed"):
            break
        time.sleep(15)
    print(f"{svc['name']}: deploy {status} after {time.time() - t0:.0f}s")
    return status


def main():
    for k in ("RENDER_API_KEY", "GEMINI_API_KEY", "N8N_OWNER_EMAIL", "N8N_OWNER_PASSWORD"):
        if not E.get(k):
            sys.exit(f"{k} missing in .env")
    engine = ensure(ENGINE, "./engine/Dockerfile", "/health", 8000)
    n8n = ensure(N8N, "./n8n/render/Dockerfile", "/healthz", 5678)
    engine_url, n8n_url = engine["serviceDetails"]["url"], n8n["serviceDetails"]["url"]

    set_env(engine, {
        "PORT": "8000",
        "GEMINI_API_KEY": E["GEMINI_API_KEY"],
        "GEMINI_MODEL": E.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        "GEMINI_FALLBACK_MODELS": E.get("GEMINI_FALLBACK_MODELS", ""),
        "AUTH_ENABLED": "0",
        "APP_SECRET": E.get("APP_SECRET") or secrets.token_urlsafe(32),
        "SEED_RUNS": "1",
        "N8N_URL": n8n_url,
        "N8N_PUBLIC_URL": n8n_url,
    })
    set_env(n8n, {
        "PORT": "5678",
        "N8N_PORT": "5678",
        # The image holds the credential with a placeholder; n8n applies the real key from this at run time.
        "CREDENTIALS_OVERWRITE_DATA": json.dumps({"httpHeaderAuth": {"name": "x-goog-api-key", "value": E["GEMINI_API_KEY"]}}),
        "N8N_OWNER_EMAIL": E["N8N_OWNER_EMAIL"],
        "N8N_OWNER_PASSWORD": E["N8N_OWNER_PASSWORD"],
        "TMS_ENGINE_URL": engine_url,
        "WEBHOOK_URL": n8n_url + "/",
        "N8N_WEBHOOK_URL": n8n_url + "/",
        "N8N_EDITOR_BASE_URL": n8n_url + "/",
        "N8N_PROXY_HOPS": "1",
        "N8N_BLOCK_ENV_ACCESS_IN_NODE": "false",
        "N8N_PAYLOAD_SIZE_MAX": "64",
        "N8N_DIAGNOSTICS_ENABLED": "false",
        "N8N_PERSONALIZATION_ENABLED": "false",
        "N8N_RUNNERS_ENABLED": "false",          # no Code nodes; saves memory on a 512 MB instance
        "NODE_OPTIONS": "--max-old-space-size=280",
        # 512 MB limit: keep uploaded PDFs on disk, keep only failed executions, switch off background features
        "N8N_DEFAULT_BINARY_DATA_MODE": "filesystem",
        "EXECUTIONS_DATA_SAVE_ON_SUCCESS": "none",
        "EXECUTIONS_DATA_SAVE_ON_PROGRESS": "false",
        "EXECUTIONS_DATA_SAVE_MANUAL_EXECUTIONS": "false",
        "N8N_TEMPLATES_ENABLED": "false",
        "N8N_VERSION_NOTIFICATIONS_ENABLED": "false",
        "N8N_HIRING_BANNER_ENABLED": "false",
        "GENERIC_TIMEZONE": "Africa/Nairobi",
        "TZ": "Africa/Nairobi",
    })
    ids = {ENGINE: deploy(engine), N8N: deploy(n8n)}
    print("deploys started; waiting (first Docker builds take several minutes)")
    ok = all(wait(s, ids[s["name"]]) == "live" for s in (engine, n8n))
    print(f"\nweb app: {engine_url}\nn8n:     {n8n_url}  (login: N8N_OWNER_EMAIL / N8N_OWNER_PASSWORD in .env)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
