"""Rule-based scores follow AHL's guide; the overall score mirrors the template formula."""
from engine import pipeline, scoring


def test_rule_scores(fin, facts, checks):
    s = scoring.rule_scores(fin, facts, checks)
    assert {r: v["score"] for r, v in s.items()} == {26: 3, 33: 3, 34: 2, 35: None, 36: 2, 43: 3}
    assert "37.7%" in s[33]["comment"]


def test_overall_matches_template_formula():
    scores = {**{r: 3 for r in range(23, 30)}, **{r: 2 for r in range(32, 39)}, **{r: 1 for r in range(41, 45)}}
    o = scoring.overall(scores)
    assert abs(o["score"] - (1 * 0.35 + 2 / 3 * 0.50 + 1 / 3 * 0.15)) < 1e-4
    assert o["band"] == "Actively cultivate relationship"


def test_blank_rows_leave_the_denominator():
    assert scoring.overall({23: None, 24: 3})["sections"]["team"] == 1.0


def test_bands():
    assert scoring.overall({r: 1 for r in range(23, 45)})["band"] == "Do not proceed"


def test_judgement_merge_rejects_bad_scores_and_checks_quotes(judgement, texts):
    j = {"rows": [{"row": 24, "score": 5, "basis": "x", "evidence": [{"doc": "MEMO", "page": 2, "quote": "invented words here"}], "would_change": ""},
                  {"row": 99, "score": 2, "basis": "not a judgement row", "evidence": [], "would_change": ""}]}
    m = pipeline.merge_judgement(j, texts)
    assert list(m) == [24] and m[24]["score"] is None and m[24]["unverified_quotes"] == 1
    assert pipeline.merge_judgement(judgement, texts)[23]["score"] is None  # deal source not in the documents


def test_two_x_uses_stated_client_share_not_names(fin, facts, checks, judgement):
    h = scoring.header_fields(fin, facts, checks, judgement)
    assert h["B11"]["value"] == "Yes" and "60% of clients are women" in h["B11"]["comment"]
    assert "not assessable" in h["B11"]["comment"]
    assert h["B8"]["value"] == 6_000_000 and h["B12"]["value"] == "Nigeria"


def test_evidence_caps_hold_scores_the_documents_cannot_support(facts):
    caps = scoring.evidence_caps(facts)
    assert caps[42][0] == 2 and "$6m" in caps[42][1]       # $6m debt, not a $20m plan
    assert caps[32][0] == 2 and caps[37][0] == 2 and caps[29][0] == 2 and caps[41][0] == 2 and caps[38][0] == 2
    scores = {42: {"score": 3, "type": "Judgement", "comment": "x"}, 33: {"score": 3, "type": "Rule", "comment": "y"}}
    out = scoring.apply_caps(scores, caps)
    assert out[42]["score"] == 2 and out[42]["capped_from"] == 3 and out[42]["comment"].startswith("Capped 3 -> 2")
    assert out[33]["score"] == 3                             # rule-based rows are never capped
