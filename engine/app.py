"""HTTP API used by the n8n workflow. n8n calls Gemini itself; this service builds the requests,
verifies the answers and writes the workbook.

  GET  /health                         liveness + config summary
  POST /runs                           multipart memo + financials -> run_id and the two Gemini request bodies
  POST /runs/{id}/extraction           both Gemini responses -> checks summary + judgement request body
  POST /runs/{id}/judgement            Gemini response -> populated workbook, status and metrics
  GET  /runs/{id}/file                 download the workbook
  GET  /runs/{id}/exceptions           exceptions.csv
  POST /runs/{id}/fail                 record a failed run (n8n error workflow)
  GET  /runs                           recent runs (monitoring)

Web app (engine/web, served at /) uses the /api routes in engine/webapi.py.
"""
from __future__ import annotations

import json
import os
import shutil

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from engine import __version__, config, gemini, pipeline

app = FastAPI(title="AHL TMS screening engine", version=__version__)
config.load_env()


def _seed_runs():
    """On a host without a persistent disk (Render free), start with the AgriWave results instead of an empty list."""
    if os.environ.get("SEED_RUNS", "").lower() not in ("1", "true", "yes"):
        return
    seed = config.ROOT / "seed" / "runs"
    runs = config.OUTPUT / "runs"
    if seed.is_dir() and not (runs.is_dir() and any(runs.iterdir())):
        runs.mkdir(parents=True, exist_ok=True)
        for run in seed.iterdir():
            shutil.copytree(run, runs / run.name, dirs_exist_ok=True)


_seed_runs()


@app.get("/health")
def health():
    return {"ok": True, "version": __version__, "models": gemini.models(),
            "template_sha256": config.field_map()["template"]["sha256"][:12]}


@app.post("/runs")
async def create_run(memo: UploadFile = File(...), financials: UploadFile = File(...),
                     n8n_execution_id: str | None = Form(None)):
    m, f = await memo.read(), await financials.read()
    if not m.startswith(b"%PDF") or not f.startswith(b"%PDF"):
        raise HTTPException(400, "Both uploads must be PDF files")
    meta = pipeline.intake(m, f, n8n_execution_id)
    reqs = pipeline.extraction_requests(meta["run_id"])
    # No health probe here: on the free tier each probe costs a request per model (up to 4 per run).
    # The first model in the chain is used; failures go to the engine fallback, which skips exhausted models.
    model = gemini.models()[0]
    return {"run_id": meta["run_id"], "inputs": meta["inputs"], "warnings": meta.get("warnings", []),
            "model": model, "requests": reqs}


def _parse(resp: dict, call: str) -> tuple[dict, dict]:
    try:
        data, meta = gemini.parse_response(resp)
    except (ValueError, json.JSONDecodeError, KeyError) as e:
        raise HTTPException(422, f"{call}: Gemini response not usable: {e}") from e
    return data, dict(meta, call=call)


@app.post("/runs/{run_id}/extraction")
def post_extraction(run_id: str, payload: dict = Body(...)):
    f_data, f_meta = _parse(payload["facts"], "extract_facts")
    n_data, n_meta = _parse(payload["financials"], "extract_financials")
    for m in (f_meta, n_meta):
        # Gemini reports the model that actually answered; prefer it (the engine fallback may have switched model)
        m["model"] = m.get("model_version") or payload.get("model")
    pipeline.save_extraction(run_id, f_data, n_data, [f_meta, n_meta])
    summary = pipeline.verify(run_id)
    return {"run_id": run_id, "summary": summary, "judgement_request": pipeline.judgement_request(run_id)}


@app.post("/runs/{run_id}/judgement")
def post_judgement(run_id: str, payload: dict = Body(...)):
    data, meta = _parse(payload["response"], "judgement")
    meta["model"] = meta.get("model_version") or payload.get("model")
    pipeline.save_judgement(run_id, data, meta)
    try:
        result = pipeline.finish(run_id)
    except Exception as e:
        pipeline.fail(run_id, "populate", f"{type(e).__name__}: {e}")
        raise HTTPException(500, str(e)) from e
    return {**result, "download": f"/runs/{run_id}/file"}


@app.post("/runs/{run_id}/gemini/{part}")
def gemini_fallback(run_id: str, part: str, body: dict = Body(...)):
    """Fallback used by n8n when its direct Gemini call fails after retries: the engine retries with backoff
    across every model in the chain and returns the raw Gemini response, so the workflow continues unchanged."""
    if part not in ("facts", "financials", "judgement"):
        raise HTTPException(404, "unknown part")
    try:
        raw, meta = gemini.call_raw(body)
    except RuntimeError as e:
        pipeline.fail(run_id, f"gemini_{part}", str(e))
        raise HTTPException(502, str(e)) from e
    pipeline.note(run_id, f"fallback_{part}", {k: meta.get(k) for k in ("model", "attempt", "errors", "duration_ms")})
    raw["modelVersion"] = raw.get("modelVersion") or meta["model"]
    return raw


@app.get("/runs/{run_id}/file")
def download(run_id: str):
    meta = json.loads((pipeline.run_dir(run_id) / "run.json").read_text(encoding="utf-8"))
    if not meta.get("output"):
        raise HTTPException(404, "No workbook for this run")
    return FileResponse(pipeline.run_dir(run_id) / meta["output"], filename=meta["output"],
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/runs/{run_id}/exceptions")
def exceptions(run_id: str):
    return FileResponse(pipeline.run_dir(run_id) / "exceptions.csv", filename=f"{run_id}_exceptions.csv", media_type="text/csv")


@app.post("/runs/{run_id}/fail")
def record_failure(run_id: str, payload: dict = Body(...)):
    pipeline.fail(run_id, payload.get("stage", "unknown"), payload.get("error", ""))
    return {"recorded": True}


@app.get("/runs")
def runs(limit: int = 20):
    log = config.LOGS / "runs.jsonl"
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return [json.loads(x) for x in lines[-limit:]][::-1]


from engine import webapi  # noqa: E402  (web app routes and static files)

webapi.mount(app)
