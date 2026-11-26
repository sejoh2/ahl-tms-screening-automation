"""Assemble deliverables/ from one finished run, so every submitted file traces to a single run id.

Usage: python scripts/package_deliverables.py <run_id>
Copies: the populated workbook, exceptions CSV, run summary, both n8n workflow exports, handover note
(docx + pdf) and the recording script. Writes deliverables/MANIFEST.md with file hashes.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
run_id = sys.argv[1]
run = ROOT / "output" / "runs" / run_id
meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
if meta.get("status") not in ("READY", "NEEDS_REVIEW"):
    sys.exit(f"run {run_id} is {meta.get('status')}; package only a finished run")

out = ROOT / "deliverables"
out.mkdir(exist_ok=True)
files = {
    run / meta["output"]: "AgriWave_Ltd_TMS_Screening.xlsx",
    run / "exceptions.csv": "AgriWave_exceptions.csv",
    ROOT / "n8n" / "AHL_TMS_Screening.workflow.json": "n8n_AHL_TMS_Screening.workflow.json",
    ROOT / "n8n" / "AHL_TMS_Screening_Error_Handler.workflow.json": "n8n_AHL_TMS_Screening_Error_Handler.workflow.json",
    ROOT / "docs" / "Handover_Note.docx": "Handover_Note.docx",
    ROOT / "docs" / "Handover_Note.pdf": "Handover_Note.pdf",
    ROOT / "docs" / "recording_script.md": "Recording_script.md",
    ROOT / "docs" / "video" / "AHL_TMS_demo.mp4": "AHL_TMS_demo.mp4",
    ROOT / "docs" / "video" / "AHL_TMS_demo.srt": "AHL_TMS_demo.srt",
}
summary = {k: meta.get(k) for k in ("run_id", "status", "started_utc", "finished_utc", "timings_ms", "metrics", "model_probe")}
summary["llm_calls"] = [{k: c.get(k) for k in ("call", "model", "via", "tokens", "duration_ms")} for c in meta.get("llm_calls", [])]
(out / "run_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")

rows = []
for src, name in files.items():
    shutil.copyfile(src, out / name)
    rows.append((name, hashlib.sha256((out / name).read_bytes()).hexdigest()[:16]))
rows.append(("run_summary.json", hashlib.sha256((out / "run_summary.json").read_bytes()).hexdigest()[:16]))

m = meta["metrics"]
manifest = [
    "# Deliverables",
    "",
    f"All files come from run `{run_id}` ({meta['status']}), finished {meta.get('finished_utc')} UTC.",
    f"Score {m['overall_score']:.1%} ({m['band']}); quotes {m['quotes_verified']}, numbers {m['numbers_verified']}; "
    f"failed checks High {m['checks']['fail_by_severity']['High']}, Medium {m['checks']['fail_by_severity']['Medium']}, Low {m['checks']['fail_by_severity']['Low']}.",
    "",
    "| File | What it is | SHA-256 (first 16) |",
    "|---|---|---|",
]
what = {
    "AgriWave_Ltd_TMS_Screening.xlsx": "Completed TMS template (Financial Overview, TMS Assessment, plus Exceptions & Sources and Source Extract sheets)",
    "AgriWave_exceptions.csv": "Failed and informational checks, High first, with sources",
    "n8n_AHL_TMS_Screening.workflow.json": "Exported n8n workflow (import via Workflows > Import from file)",
    "n8n_AHL_TMS_Screening_Error_Handler.workflow.json": "Exported n8n error workflow (logs failed runs)",
    "Handover_Note.docx": "Handover note, 2 pages (Word)",
    "Handover_Note.pdf": "Handover note, 2 pages (PDF)",
    "Recording_script.md": "Script for the 3-minute screen recording",
    "AHL_TMS_demo.mp4": "Screen recording, about 2.5 minutes, subtitles burned in, no audio (recorded from the hosted copy on Render)",
    "AHL_TMS_demo.srt": "Subtitles for the recording, as a separate file",
    "run_summary.json": "Models used, timings and quality metrics for this run",
}
for name, h in rows:
    manifest.append(f"| {name} | {what.get(name, '')} | `{h}` |")
(out / "MANIFEST.md").write_text("\n".join(manifest) + "\n", encoding="utf-8")
print("\n".join(manifest))
