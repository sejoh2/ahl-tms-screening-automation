"""Command line.

  python -m engine.cli run --memo input/memo.pdf --fs input/financials.pdf      live run (calls Gemini)
  python -m engine.cli run ... --extraction X.json --judgement Y.json             replay saved model output
  python -m engine.cli resume <run_id>                                            continue a failed run from its last good stage
  python -m engine.cli runs                                                       run history (monitoring)
  python -m engine.cli discover-template                                          list template input cells + hash
  python -m engine.cli lint-text <file>                                           banned-word check (analyst-writing skill)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile

from engine import config, pipeline


def cmd_run(a):
    load = lambda p: json.loads(open(p, encoding="utf-8").read()) if p else None  # noqa: E731
    meta = pipeline.run_all(open(a.memo, "rb").read(), open(a.fs, "rb").read(), load(a.extraction), load(a.judgement))
    m = meta["metrics"]
    print(f"{meta['run_id']}  {meta['status']}  {meta['output']}")
    print(f"  score {m['overall_score']:.1%} ({m['band']}); judgement rows -1: {m['score_judgement_down_one']:.1%}")
    print(f"  quotes {m['quotes_verified']}  numbers {m['numbers_verified']}  checks failed {m['checks']['fail']} {m['checks']['fail_by_severity']}")
    print(f"  template intact: {m['template_integrity']}  cells written: {m['cells_written']}  timings ms: {meta['timings_ms']}")


def cmd_resume(a):
    meta = pipeline.resume(a.run_id)
    m = meta["metrics"]
    print(f"{meta['run_id']}  {meta['status']}  {meta['output']}  score {m['overall_score']:.1%} ({m['band']})")


def cmd_runs(a):
    log = config.LOGS / "runs.jsonl"
    if not log.exists():
        print("no runs yet")
        return
    print(f"{'run_id':<28}{'status':<14}{'score':>7}  {'High':>4} {'Med':>4} {'Low':>4}  {'quotes':>7}  {'secs':>5}  models")
    for line in log.read_text(encoding="utf-8").splitlines()[-a.limit:]:
        r = json.loads(line)
        m = r.get("metrics") or {}
        sev = (m.get("checks") or {}).get("fail_by_severity", {})
        secs = sum((r.get("timings_ms") or {}).values()) / 1000
        score = f"{m['overall_score']:.0%}" if m.get("overall_score") is not None else "-"
        print(f"{r['run_id']:<28}{r['status']:<14}{score:>7}  {sev.get('High', '-'):>4} {sev.get('Medium', '-'):>4} {sev.get('Low', '-'):>4}  "
              f"{m.get('quotes_verified', '-'):>7}  {secs:>5.0f}  {','.join(r.get('models') or [])}")


def cmd_discover(a):
    path = config.ROOT / config.field_map()["template"]["file"]
    data = path.read_bytes()
    print("sha256", hashlib.sha256(data).hexdigest())
    z = zipfile.ZipFile(path)
    styles = z.read("xl/styles.xml").decode()
    fills = re.findall(r"<fill>(.*?)</fill>", styles, re.S)
    yellow = {i for i, f in enumerate(fills) if re.search(r'rgb="FFFFFF(00|99|CC)"', f)}
    xfs = re.findall(r"<xf [^>]*?fillId=\"(\d+)\"", styles.split("<cellXfs")[1])
    yellow_styles = {str(i) for i, fid in enumerate(xfs) if int(fid) in yellow}
    for part in sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet")):
        cells = re.findall(r'<c r="([A-Z]+\d+)" s="(\d+)"', z.read(part).decode())
        inputs = [r for r, s in cells if s in yellow_styles]
        if inputs:
            print(part, len(inputs), "yellow input cells:", " ".join(inputs[:40]), "..." if len(inputs) > 40 else "")


BANNED = ["robust", "seamless", "cutting-edge", "state-of-the-art", "delve", "crucial", "pivotal", "comprehensive",
          "holistic", "synergy", "unlock", "empower", "journey", "landscape", "game-changer", "it is worth noting",
          "it's important to note", "moreover", "furthermore"]


def cmd_lint(a):
    text = open(a.file, encoding="utf-8").read().lower()
    hits = [(w, len(re.findall(r"\b" + re.escape(w) + r"\b", text))) for w in BANNED]
    hits = [(w, n) for w, n in hits if n]
    print("clean" if not hits else "\n".join(f"{w}: {n}" for w, n in hits))
    sys.exit(1 if hits else 0)


def main():
    p = argparse.ArgumentParser(prog="engine.cli")
    sub = p.add_subparsers(required=True)
    r = sub.add_parser("run")
    r.add_argument("--memo", default="input/memo.pdf")
    r.add_argument("--fs", default="input/financials.pdf")
    r.add_argument("--extraction")
    r.add_argument("--judgement")
    r.set_defaults(func=cmd_run)
    rs = sub.add_parser("resume")
    rs.add_argument("run_id")
    rs.set_defaults(func=cmd_resume)
    h = sub.add_parser("runs")
    h.add_argument("--limit", type=int, default=20)
    h.set_defaults(func=cmd_runs)
    sub.add_parser("discover-template").set_defaults(func=cmd_discover)
    lt = sub.add_parser("lint-text")
    lt.add_argument("file")
    lt.set_defaults(func=cmd_lint)
    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
