"""Gemini REST client: request builders (also used by n8n) and a direct caller with retry and model fallback.

Verified against the live API on 2026-11-26:
  POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
  header x-goog-api-key; parts[].inline_data {mime_type, data}; generationConfig.responseJsonSchema.
"""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request

from engine import config
from engine import schema as schema_mod

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRY_STATUS = {429, 500, 503, 504}
SCOPE = {
    "facts": ("This call: return facts and claims only (financial tables are extracted separately). "
              "Return one entry in `facts` per fact, using exactly these keys: {keys}. "
              "Use value_number for numbers (in the units printed) and value_text otherwise. "
              "For repeated facts or list items, repeat the key with item = 0, 1, 2; fields of one record "
              "(e.g. a person's name and role) share the same item. List keys you could not find in `not_found`."),
    "financials": "This call: return the financial statement tables and the memo's Selected Financials table only "
                  "(one row per metric, values in year order; doc MEMO for the memo table).",
}


def models() -> list[str]:
    """Primary model, then fallbacks. All four were listed for this key by models.list on 2026-11-26."""
    primary = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    fallbacks = os.environ.get("GEMINI_FALLBACK_MODELS", "gemini-3.6-flash,gemini-flash-latest,gemini-3.5-flash").split(",")
    return [primary] + [m.strip() for m in fallbacks if m.strip() and m.strip() != primary]


_PICK: dict = {"model": None, "at": 0.0, "probes": []}


def pick_model(ttl: int = 300, probe_timeout: int = 8) -> tuple[str, list[str]]:
    """First model in the chain that answers a tiny request within `probe_timeout` seconds.

    Added after a live run on 2026-11-26 where gemini-3.8-flash hung while gemini-3.6-flash answered in 2 s.
    n8n calls Gemini directly, so the engine picks a healthy model before the large requests are sent.
    Cached for `ttl` seconds. Returns (model, probe log).
    """
    config.load_env()
    if _PICK["model"] and time.time() - _PICK["at"] < ttl:
        return _PICK["model"], _PICK["probes"]
    key = os.environ.get("GEMINI_API_KEY", "")
    body = json.dumps({"contents": [{"parts": [{"text": "Reply OK"}]}], "generationConfig": {"maxOutputTokens": 5}}).encode()

    def probe(model: str) -> tuple[str, bool, str]:
        t0 = time.time()
        req = urllib.request.Request(ENDPOINT.format(model=model), data=body,
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=probe_timeout):
                return model, True, f"{model} ok {time.time() - t0:.1f}s"
        except urllib.error.HTTPError as e:
            return model, False, f"{model} HTTP {e.code}"
        except Exception as e:  # timeout, network
            return model, False, f"{model} {type(e).__name__}"

    # Probe all models at once (max wait = probe_timeout), then take the first healthy one in chain order.
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(len(models())) as pool:
        results = list(pool.map(probe, models()))
    probes = [r[2] for r in results]
    for model, ok, _ in results:
        if ok:
            _PICK.update(model=model, at=time.time(), probes=probes)
            return model, probes
    return models()[0], probes  # nothing healthy: let the caller's retries handle it


def extraction_prompt() -> str:
    return config.prompt_block("memo-extraction", "## Prompt")


def scoped_prompt(part: str) -> str:
    keys = ", ".join(schema_mod.fact_keys())
    return extraction_prompt() + "\n" + SCOPE[part].replace("{keys}", keys)


def judgement_prompt() -> str:
    return config.prompt_block("tms-scoring-rubric", "## Judgement prompt")


def _body(parts: list[dict], schema: dict) -> dict:
    return {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": schema, "temperature": 0},
    }


def extraction_request(memo_pdf: bytes, fs_pdf: bytes, part: str = "facts") -> dict:
    """part = "facts" (memo narrative, claims) or "financials" (statement tables)."""
    parts = [
        {"text": "Document MEMO (investment memorandum):"},
        {"inline_data": {"mime_type": "application/pdf", "data": base64.b64encode(memo_pdf).decode()}},
        {"text": "Document FS (financial statements and budget):"},
        {"inline_data": {"mime_type": "application/pdf", "data": base64.b64encode(fs_pdf).decode()}},
        {"text": scoped_prompt(part)},
    ]
    schema = config.financials_schema() if part == "financials" else config.extraction_schema()
    return _body(parts, schema)


def judgement_request(rubric_rows: list[dict], extraction: dict, facts: dict) -> dict:
    payload = {"rubric": rubric_rows, "computed_facts": facts, "extraction": extraction}
    parts = [{"text": judgement_prompt()}, {"text": json.dumps(payload, ensure_ascii=False)}]
    return _body(parts, config.judgement_schema())


def parse_response(resp: dict) -> tuple[dict, dict]:
    """Return (parsed JSON, usage/meta). Raises ValueError on blocked or empty output."""
    cands = resp.get("candidates") or []
    if not cands or "content" not in cands[0]:
        raise ValueError(f"Gemini returned no content: {json.dumps(resp)[:300]}")
    text = "".join(p.get("text", "") for p in cands[0]["content"].get("parts", []))
    meta = {
        "finish_reason": cands[0].get("finishReason"),
        "model_version": resp.get("modelVersion"),
        "tokens": (resp.get("usageMetadata") or {}).get("totalTokenCount"),
    }
    return json.loads(text), meta


def call_raw(body: dict, timeout: int = 240, attempts: int | None = None) -> tuple[dict, dict]:
    """Call Gemini with exponential backoff, then each fallback model in turn.

    Returns (raw response, meta). The response is checked to be parseable before it is returned, so a
    blocked or truncated answer counts as a failure and moves on to the next attempt.
    """
    config.load_env()
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY not set (see .env.example)")
    attempts = attempts or int(os.environ.get("GEMINI_ATTEMPTS_PER_MODEL", "3"))
    errors = []
    for model in models():
        for i in range(attempts):
            t0 = time.time()
            req = urllib.request.Request(
                ENDPOINT.format(model=model), data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json", "x-goog-api-key": key},
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    raw = json.load(r)
                _, meta = parse_response(raw)
                meta.update(model=model, attempt=i + 1, duration_ms=int((time.time() - t0) * 1000), errors=errors)
                return raw, meta
            except urllib.error.HTTPError as e:
                detail = e.read()[:600].decode("utf-8", "replace")
                errors.append(f"{model} HTTP {e.code}")
                if e.code == 429 and "quota" in detail.lower():
                    errors[-1] += " quota exhausted"
                    break  # daily/plan quota is per model: retrying the same model cannot succeed
                if e.code == 404:
                    errors[-1] += " model not available"
                    break  # model retired or not offered to this key: try the next one
                if e.code not in RETRY_STATUS:
                    raise RuntimeError(f"Gemini {model} HTTP {e.code}: {detail[:300]}") from e
            except (urllib.error.URLError, TimeoutError, ValueError) as e:
                errors.append(f"{model} {type(e).__name__}")
            time.sleep(2 ** (i + 1))
    raise RuntimeError(f"Gemini failed on all models: {errors}")


def call(body: dict, timeout: int = 240, attempts: int | None = None) -> tuple[dict, dict]:
    """As call_raw, but returns the parsed JSON answer. Returns (parsed, meta)."""
    raw, meta = call_raw(body, timeout, attempts)
    parsed, _ = parse_response(raw)
    return parsed, meta
