"""Reference data read from AHL's own template (Country Gating Screen, Currency Data). Read-only."""
from __future__ import annotations

import warnings
from functools import lru_cache

import openpyxl

from engine import config


@lru_cache
def _wb():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # openpyxl warns about the x14 data-validation extension; read-only use is fine
        return openpyxl.load_workbook(config.ROOT / config.field_map()["template"]["file"], data_only=True, read_only=True)


@lru_cache
def country_tiers() -> dict[str, str]:
    ws = _wb()["Country Gating Screen"]
    out = {}
    for name, tier in ws.iter_rows(min_row=9, max_row=62, min_col=3, max_col=4, values_only=True):
        if name and tier:
            out[_norm_country(name)] = tier
    return out


def _norm_country(name: str) -> str:
    return name.replace("ô", "o").replace("’", "'").strip().lower()


def tier_of(country: str | None) -> str | None:
    return country_tiers().get(_norm_country(country)) if country else None


def template_country_name(country: str) -> str | None:
    """Exact spelling used in the Country Gating list (B12 must match it for the VLOOKUP)."""
    ws = _wb()["Country Gating Screen"]
    for (name,) in ws.iter_rows(min_row=9, max_row=62, min_col=3, max_col=3, values_only=True):
        if name and _norm_country(name) == _norm_country(country):
            return name
    return None


@lru_cache
def fx_year_end() -> dict[str, dict[str, float]]:
    """{'NGN': {'2022': 461, '2023': 907, '2024': 1540}, ...} from Currency Data B3:F17."""
    ws = _wb()["Currency Data"]
    rows = list(ws.iter_rows(min_row=3, max_row=17, min_col=2, max_col=6, values_only=True))
    years = [str(y) for y in rows[0][1:]]
    return {r[0]: {y: v for y, v in zip(years, r[1:]) if v is not None} for r in rows[1:] if r[0]}
