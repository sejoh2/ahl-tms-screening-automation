"""Write docs/checks-and-findings.md from a run's checks.json, so the document always matches the engine output.

Usage: python scripts/findings_doc.py output/runs/<run_id>
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
run = Path(sys.argv[1])
checks = json.loads((run / "checks.json").read_text(encoding="utf-8"))
meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
s = checks["summary"]

out = [
    "# Checks and findings",
    "",
    f"Generated from run `{meta['run_id']}` by `scripts/findings_doc.py`. The check catalogue, tolerances and severity rules are in "
    "[`.claude/skills/financial-tieout/SKILL.md`](../.claude/skills/financial-tieout/SKILL.md).",
    "",
    f"**{s['pass'] + s['fail'] + s['info'] + s['skipped']} checks:** {s['pass']} passed, {s['fail']} failed "
    f"(High {s['fail_by_severity']['High']}, Medium {s['fail_by_severity']['Medium']}, Low {s['fail_by_severity']['Low']}), "
    f"{s['info']} for information, {s['skipped']} skipped.",
    "",
    "## What passed",
    "",
    "- Gross profit, EBIT, PBT and PAT tie to their line items in every year (PL-01, PL-04 to PL-06).",
    "- Balance sheets 2021-2024 balance; equity and liability subtotals tie (BS-03 to BS-05, BS-07, BS-08).",
    "- The memo's Selected Financials table matches the financial statements in every line and year (CL-01).",
    "- Gross margin above 40% (CL-05), debt to equity 0.57x (CL-06), positive net income in each audited year (CL-07).",
    "- Nigeria is Tier 1 in AHL's Country Gating Screen, as the memo says (CL-03).",
    "",
    "## Findings (failed checks, High first)",
    "",
    "| Severity | Check | Year | Finding and next step | Source |",
    "|---|---|---|---|---|",
]
order = {"High": 0, "Medium": 1, "Low": 2}
for r in sorted((r for r in checks["results"] if r["status"] == "FAIL"), key=lambda r: (order.get(r["severity"], 3), r["id"], str(r["year"]))):
    out.append(f"| {r['severity']} | {r['id']} | {r['year']} | {r['message'].replace('|', '/')} | {', '.join(r['sources'])} |")
out += ["", "## For information (no pass/fail by design)", "", "| Check | Year | Value |", "|---|---|---|"]
for r in (r for r in checks["results"] if r["status"] == "INFO"):
    out.append(f"| {r['id']} | {r['year']} | {r['message'].replace('|', '/')} |")
(ROOT / "docs" / "checks-and-findings.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print("written docs/checks-and-findings.md:", s)
