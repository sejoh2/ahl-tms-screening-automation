"""The writer fills mapped cells only and leaves the rest of AHL's template intact."""
import io
import json
import re
import zipfile

import pytest

from engine import config, pipeline, populate

TEMPLATE = config.ROOT / config.field_map()["template"]["file"]
CELL = re.compile(r'<c r="([A-Z]+\d+)"[^>]*?(?:/>|>.*?</c>)', re.S)


@pytest.fixture(scope="module")
def run(memo_pdf, fs_pdf, extraction, judgement):
    meta = pipeline.run_all(memo_pdf, fs_pdf, extraction, judgement)
    d = pipeline.run_dir(meta["run_id"])
    return meta, (d / meta["output"]).read_bytes(), json.loads((d / "cell_changes.json").read_text(encoding="utf-8"))


def cells(xlsx: bytes, part: str) -> dict[str, str]:
    xml = zipfile.ZipFile(io.BytesIO(xlsx)).read(part).decode("utf-8")
    return {m.group(1): m.group(0) for m in CELL.finditer(xml)}


def test_run_metrics(run):
    meta, _, _ = run
    m = meta["metrics"]
    assert meta["status"] == "NEEDS_REVIEW"
    assert m["template_integrity"] is True and m["quotes_verified"] == "94/94"
    assert 0.80 < m["overall_score"] < 0.83


def test_template_parts_survive_byte_for_byte(run):
    _, xlsx, _ = run
    a, b = zipfile.ZipFile(TEMPLATE), zipfile.ZipFile(io.BytesIO(xlsx))
    for part in ("xl/media/image1.png", "xl/drawings/drawing1.xml", "xl/threadedComments/threadedComment1.xml",
                 "xl/comments1.xml", "xl/worksheets/sheet1.xml", "xl/worksheets/sheet4.xml", "xl/sharedStrings.xml"):
        assert a.read(part) == b.read(part), part
    assert "xl/calcChain.xml" not in b.namelist()


def test_only_mapped_cells_change(run):
    _, xlsx, changes = run
    changed = {c["cell"] for c in changes if c["sheet"] == "Financial Overview"}
    before, after = cells(TEMPLATE.read_bytes(), "xl/worksheets/sheet2.xml"), cells(xlsx, "xl/worksheets/sheet2.xml")
    untouched = [ref for ref in before if ref not in changed]
    assert untouched and all(after.get(ref) == before[ref] for ref in untouched)


def test_key_values_written(run):
    _, xlsx, _ = run
    fo, tms = cells(xlsx, "xl/worksheets/sheet2.xml"), cells(xlsx, "xl/worksheets/sheet3.xml")
    assert "<v>12500</v>" in fo["E6"] and "<v>-7000</v>" in fo["E8"]
    assert "<v>-3030</v>" in fo["E14"]  # S&D + G&A + tech (-2,950) + EBITDA reconciling item (-80)
    assert "<v>3800</v>" in fo["E38"]   # full loan book
    assert "<v>6000</v>" in fo["L99"] and "<f>L99</f>" in fo["L102"]
    assert "$F$" in fo["F93"]           # FX lookup widened to 2025
    assert "<v>6000000</v>" in tms["B8"] and ">Nigeria<" in tms["B12"] and "<v>3</v>" in tms["D33"]


def test_template_guard_rejects_unknown_template(fin, facts, checks):
    with pytest.raises(ValueError):
        populate.fill(b"not the template", fin, facts, checks, {}, {}, [], {}, {}, {})


def test_resume_continues_from_saved_stages(memo_pdf, fs_pdf, extraction, judgement):
    """A run that stopped after extraction (e.g. Gemini outage at the judgement step) resumes without
    calling Gemini again when the judgement is supplied, and finishes with the same result."""
    meta = pipeline.intake(memo_pdf, fs_pdf)
    rid = meta["run_id"]
    pipeline.save_extraction(rid, extraction, {}, [{"call": "extract", "model": "recorded"}])
    pipeline.verify(rid)
    pipeline.fail(rid, "judge", "simulated outage")
    pipeline.save_judgement(rid, judgement, {"call": "judgement", "model": "recorded"})
    out = pipeline.resume(rid)
    assert out["status"] == "NEEDS_REVIEW" and out["resumed_utc"]
