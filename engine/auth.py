"""Optional login for the web app. OFF by default (the case study runs on fictitious data);
set AUTH_ENABLED=1 to require a login, for example before using it on real deal data.

- One account, set by environment: APP_USERNAME, APP_PASSWORD (and APP_SECRET to sign sessions).
- Session = signed cookie (HMAC-SHA256), HttpOnly, SameSite=Lax, 8 hours. Secure flag when served over HTTPS.
- Protects the web app, /api/* and workbook downloads. The engine routes n8n calls (/runs, /runs/{id}/...)
  stay open on the private Docker network; in DEMO_MODE they are refused.
- Login attempts are limited to 10 per IP per 10 minutes.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict, deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

COOKIE = "tms_session"
TTL = 8 * 3600
_attempts: dict[str, deque] = defaultdict(deque)


def _secret() -> bytes:
    s = os.environ.get("APP_SECRET")
    if not s:  # no secret configured: generate one per process (sessions end on restart)
        s = os.environ.setdefault("APP_SECRET", secrets.token_urlsafe(32))
    return s.encode()


def enabled() -> bool:
    return os.environ.get("AUTH_ENABLED", "").lower() in ("1", "true", "yes")


def demo_mode() -> bool:
    return os.environ.get("DEMO_MODE", "").lower() in ("1", "true", "yes")


def make_token(user: str, now: float | None = None) -> str:
    exp = int((now or time.time()) + TTL)
    payload = f"{user}|{exp}"
    sig = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{payload}|{sig}".encode()).decode()


def check_token(token: str | None) -> str | None:
    if not token:
        return None
    try:
        user, exp, sig = base64.urlsafe_b64decode(token.encode()).decode().rsplit("|", 2)
    except Exception:  # noqa: BLE001
        return None
    good = hmac.new(_secret(), f"{user}|{exp}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, good) or int(exp) < time.time():
        return None
    return user


def credentials_ok(user: str, password: str) -> bool:
    want_user = os.environ.get("APP_USERNAME", "")
    want_pw = os.environ.get("APP_PASSWORD", "")
    if not want_user or not want_pw:
        return False  # refuse all logins until credentials are configured
    return hmac.compare_digest(user.encode(), want_user.encode()) and hmac.compare_digest(password.encode(), want_pw.encode())


def rate_limited(ip: str, limit: int = 10, window: int = 600) -> bool:
    q = _attempts[ip]
    now = time.time()
    while q and q[0] < now - window:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False


PUBLIC = ("/login", "/static/login.css", "/static/login.js", "/static/favicon.svg", "/favicon.svg", "/api/login", "/health", "/docs", "/openapi.json")
N8N_ROUTES = ("/runs",)  # engine API called by n8n inside Docker


def _protected(path: str) -> bool:
    if path in PUBLIC or path.startswith("/static/login"):
        return False
    if path.startswith("/runs/") and (path.endswith("/file") or path.endswith("/exceptions")):
        return True  # downloads need a session
    if path.startswith("/assets/"):
        return False
    if path == "/runs" or path.startswith("/runs/"):
        return False  # n8n engine routes (and the React page /runs/{id}, which has no data of its own)
    return True


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        if demo_mode() and request.method == "POST" and (path == "/runs" or path.startswith("/runs/")):
            return JSONResponse({"detail": "Demo mode: the engine is read-only."}, status_code=403)
        if enabled() and _protected(path) and not check_token(request.cookies.get(COOKIE)):
            if path.startswith("/api/") or path.startswith("/runs/"):
                return JSONResponse({"detail": "Login required"}, status_code=401)
            return RedirectResponse("/login")
        return await call_next(request)

    @app.post("/api/login")
    async def login(request: Request):
        ip = request.client.host if request.client else "unknown"
        if rate_limited(ip):
            raise HTTPException(429, "Too many attempts. Try again in a few minutes.")
        body = await request.json()
        if not credentials_ok(str(body.get("username", "")), str(body.get("password", ""))):
            raise HTTPException(401, "Wrong username or password")
        resp = JSONResponse({"ok": True})
        resp.set_cookie(COOKIE, make_token(body["username"]), max_age=TTL, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https")
        return resp

    @app.post("/api/logout")
    def logout():
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(COOKIE)
        return resp

    @app.get("/api/me")
    def me(request: Request):
        return {"auth": enabled(), "user": check_token(request.cookies.get(COOKIE)) if enabled() else None, "demo_mode": demo_mode(),
                "n8n_url": os.environ.get("N8N_PUBLIC_URL", "http://localhost:5678").rstrip("/")}
