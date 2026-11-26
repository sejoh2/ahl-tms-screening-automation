"""End-to-end through the HTTP API exactly as n8n calls it, with recorded Gemini responses."""
import json

from fastapi.testclient import TestClient

from engine.app import app

client = TestClient(app)


def gemini_wrap(obj):
    return {"candidates": [{"content": {"parts": [{"text": json.dumps(obj)}]}, "finishReason": "STOP"}],
            "usageMetadata": {"totalTokenCount": 1}, "modelVersion": "recorded"}


def test_api_flow(memo_pdf, fs_pdf, extraction, judgement):
    assert client.get("/health").json()["ok"]
    r = client.post("/runs", files={"memo": ("memo.pdf", memo_pdf, "application/pdf"), "financials": ("fs.pdf", fs_pdf, "application/pdf")})
    assert r.status_code == 200, r.text
    body = r.json()
    rid = body["run_id"]
    assert set(body["requests"]) == {"facts", "financials"}
    assert body["requests"]["facts"]["generationConfig"]["responseMimeType"] == "application/json"
    facts_part = {k: extraction[k] for k in ("facts", "not_found")}
    fin_part = {k: extraction[k] for k in ("memo_selected_financials", "financials")}
    r = client.post(f"/runs/{rid}/extraction", json={"facts": gemini_wrap(facts_part), "financials": gemini_wrap(fin_part), "model": "recorded"})
    assert r.status_code == 200, r.text
    assert r.json()["summary"]["citations"]["quotes_verified"] == 94
    r = client.post(f"/runs/{rid}/judgement", json={"response": gemini_wrap(judgement), "model": "recorded"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "NEEDS_REVIEW"
    f = client.get(f"/runs/{rid}/file")
    assert f.status_code == 200 and f.content[:2] == b"PK"
    assert any(x["run_id"] == rid for x in client.get("/runs").json())


def test_rejects_non_pdf():
    r = client.post("/runs", files={"memo": ("a.txt", b"hello", "text/plain"), "financials": ("b.txt", b"x", "text/plain")})
    assert r.status_code == 400


def test_bad_gemini_response_is_422(memo_pdf, fs_pdf):
    rid = client.post("/runs", files={"memo": ("m.pdf", memo_pdf), "financials": ("f.pdf", fs_pdf)}).json()["run_id"]
    r = client.post(f"/runs/{rid}/extraction", json={"facts": {"candidates": []}, "financials": {"candidates": []}})
    assert r.status_code == 422
