"""Shared fixtures. The AgriWave extraction and judgement are recorded Gemini outputs from 2026-11-26
(model gemini-3.8-flash), so tests run offline and give the same answer every time."""
import json
import os
import tempfile
from pathlib import Path

# Keep test runs out of the real run log and output folder (set before engine modules are imported).
_TMP = Path(tempfile.mkdtemp(prefix="tms-tests-"))
os.environ["TMS_OUTPUT"] = str(_TMP / "output")
os.environ["TMS_LOGS"] = str(_TMP / "logs")
os.environ["AUTH_ENABLED"] = "1"   # auth tests need it on; the app default is off
os.environ["APP_USERNAME"] = "tester"
os.environ["APP_PASSWORD"] = "test-password"
os.environ["APP_SECRET"] = "test-secret"
os.environ.pop("DEMO_MODE", None)

import pytest  # noqa: E402

from engine import extraction as ex  # noqa: E402
from engine import pdftext, tieout  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def memo_pdf():
    return (ROOT / "input" / "memo.pdf").read_bytes()


@pytest.fixture(scope="session")
def fs_pdf():
    return (ROOT / "input" / "financials.pdf").read_bytes()


@pytest.fixture(scope="session")
def extraction():
    return json.loads((FIX / "agriwave_extraction.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def judgement():
    return json.loads((FIX / "agriwave_judgement.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def texts(memo_pdf, fs_pdf):
    return {"MEMO": pdftext.page_texts(memo_pdf), "FS": pdftext.page_texts(fs_pdf)}


@pytest.fixture(scope="session")
def fin(extraction):
    return ex.build_financials(extraction)


@pytest.fixture(scope="session")
def facts(extraction):
    return ex.Facts(extraction)


@pytest.fixture(scope="session")
def checks(fin, facts, extraction):
    return tieout.run(fin, facts, extraction, ex.revenue_mix(extraction), "Nigeria", 6_000_000)


def result(checks, cid, year=None):
    rows = [r for r in checks["results"] if r["id"] == cid and (year is None or r["year"] == year)]
    assert rows, f"no result for {cid} {year}"
    return rows[0] if year is not None else rows
