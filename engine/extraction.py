"""Turn the raw model output into something code can reason about.

- `Facts`: lookup over the flat fact list (rebuilds records such as people or use of proceeds).
- `Financials`: canonical statement lines per year, matched to `config/field_map.yaml: lines` by label regex.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from engine import config

STATEMENTS = ("income_statement", "balance_sheet", "cash_flow")


class Facts:
    def __init__(self, extraction: dict):
        self.raw = extraction.get("facts", [])
        self.not_found = set(extraction.get("not_found", []))
        self.by_key: dict[str, list[dict]] = defaultdict(list)
        for f in self.raw:
            self.by_key[f["key"]].append(f)

    def all(self, key: str) -> list[dict]:
        return sorted(self.by_key.get(key, []), key=lambda f: (f.get("item") is None, f.get("item") or 0))

    def get(self, key: str) -> dict | None:
        items = self.all(key)
        return items[0] if items else None

    def value(self, key: str, default=None):
        f = self.get(key)
        if not f:
            return default
        return f["value_number"] if f.get("value_number") is not None else (f.get("value_text") or default)

    def text(self, key: str, default: str = "") -> str:
        f = self.get(key)
        return (f.get("value_text") or (str(f["value_number"]) if f.get("value_number") is not None else default)) if f else default

    def records(self, prefix: str) -> list[dict]:
        """Group `<prefix>.<field>` facts by item number: [{field: fact, ...}, ...]."""
        recs: dict[int, dict] = defaultdict(dict)
        for key, items in self.by_key.items():
            if key.startswith(prefix + "."):
                for f in items:
                    recs[f.get("item") or 0][key[len(prefix) + 1:]] = f
        return [recs[i] for i in sorted(recs)]

    @staticmethod
    def cite(f: dict | None) -> str:
        return f"{'Memo' if f['doc'] == 'MEMO' else 'FS'} p.{f['page']}" if f and f.get("page") else "no source"


@dataclass
class Financials:
    years: list[str]
    lines: dict[str, dict[str, list]] = field(default_factory=dict)       # statement -> key -> values
    sources: dict[str, dict] = field(default_factory=dict)                # key -> {page, quote, label}
    unmatched: list[str] = field(default_factory=list)

    def v(self, key: str, year: str):
        for st in STATEMENTS:
            if key in self.lines.get(st, {}):
                vals = self.lines[st][key]
                i = self.years.index(year)
                return vals[i] if i < len(vals) else None
        return None

    def z(self, key: str, year: str) -> float:
        """Value or 0 when not reported (for template sums; checks use `v`)."""
        x = self.v(key, year)
        return 0 if x is None else x

    def has(self, key: str) -> bool:
        return any(key in self.lines.get(st, {}) for st in STATEMENTS)


def build_financials(extraction: dict) -> Financials:
    fin = extraction["financials"]
    out = Financials(years=[str(y) for y in fin["years"]])
    patterns = config.field_map()["lines"]
    for st in STATEMENTS:
        out.lines[st] = {}
        for row in fin.get(st, []):
            label = row["label"].strip()
            key = next((k for k, rx in patterns[st].items()
                        if re.search(rx, label, re.I) and k not in out.lines[st]), None)
            if key is None:
                out.unmatched.append(f"{st}: {label}")
                continue
            out.lines[st][key] = row["values"]
            out.sources[f"{st}.{key}"] = {"page": row["page"], "quote": row.get("quote", ""), "label": label, "doc": "FS"}
            out.sources.setdefault(key, out.sources[f"{st}.{key}"])
    return out


def revenue_mix(extraction: dict) -> list[dict]:
    rows = []
    for r in extraction["financials"].get("revenue_mix", []):
        rows.append({"stream": r["stream"]["value"], "low": r["share_low_pct"]["value"],
                     "high": r["share_high_pct"]["value"], "page": r["stream"]["page"], "quote": r["stream"]["quote"]})
    return rows
