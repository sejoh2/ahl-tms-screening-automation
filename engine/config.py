"""Paths and config loading. All settings live in config/*.yaml so analysts can change them without code."""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("TMS_ROOT", Path(__file__).resolve().parent.parent))
CONFIG = ROOT / "config"
OUTPUT = Path(os.environ.get("TMS_OUTPUT", ROOT / "output"))   # tests point these at a temp folder
LOGS = Path(os.environ.get("TMS_LOGS", ROOT / "logs"))
SKILLS = ROOT / ".claude" / "skills"


@lru_cache
def field_map() -> dict:
    return yaml.safe_load((CONFIG / "field_map.yaml").read_text(encoding="utf-8"))


@lru_cache
def policy() -> dict:
    return yaml.safe_load((CONFIG / "policy.yaml").read_text(encoding="utf-8"))


def extraction_schema() -> dict:
    return json.loads((CONFIG / "extraction_schema.json").read_text(encoding="utf-8"))


def financials_schema() -> dict:
    return json.loads((CONFIG / "financials_schema.json").read_text(encoding="utf-8"))


def judgement_schema() -> dict:
    return json.loads((CONFIG / "judgement_schema.json").read_text(encoding="utf-8"))


def prompt_block(skill: str, start_marker: str) -> str:
    """Return the fenced block after `start_marker` in a SKILL.md, so the prompt has one source of truth."""
    text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
    after = text.split(start_marker, 1)[1]
    block = after.split("```", 2)[1]
    return block.split("\n", 1)[1].strip()


def load_env() -> None:
    """Load KEY=VALUE pairs from .env into os.environ (without overriding existing values)."""
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
