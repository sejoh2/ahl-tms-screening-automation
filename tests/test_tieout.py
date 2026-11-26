"""The tie-out checks find the known issues in the AgriWave documents and pass what is correct."""
from conftest import result


def test_core_pl_arithmetic_ties(checks):
    for cid in ("PL-01", "PL-04", "PL-05", "PL-06"):
        assert all(r["status"] == "PASS" for r in result(checks, cid)), cid


def test_ebitda_excludes_other_income(checks):
    for year, gap in (("2023", -60), ("2024", -80), ("2025F", -140)):
        r = result(checks, "PL-03", year)
        assert r["status"] == "FAIL" and r["diff"] == gap and r["severity"] == "High"
    assert result(checks, "PL-03", "2022")["status"] == "PASS"


def test_2025_budget_balance_sheet_does_not_balance(checks):
    r = result(checks, "BS-08", "2025F")
    assert r["status"] == "FAIL" and r["diff"] == 100
    assert all(result(checks, "BS-08", y)["status"] == "PASS" for y in ("2021", "2022", "2023", "2024"))
    assert result(checks, "BS-09", "2025F")["diff"] == -600


def test_cash_flow_never_reconciles(checks):
    assert all(r["status"] == "FAIL" for r in result(checks, "CF-02"))


def test_memo_claims(checks):
    assert result(checks, "CL-04", "2024")["expected"] == 21.8      # audited, vs 32% claimed
    assert result(checks, "CL-04", "2024")["status"] == "FAIL"
    assert result(checks, "CL-03", "Ghana")["status"] == "FAIL"     # memo Tier 2, AHL Tier 1
    assert result(checks, "CL-03", "Nigeria")["status"] == "PASS"
    assert result(checks, "CL-02", "memo")["status"] == "FAIL"      # $10m debt vs $6m debt + $4m equity
    assert result(checks, "CL-05", "2024")["status"] == "PASS"      # GM > 40%
    assert result(checks, "CL-06", "2024")["actual"] == 0.57


def test_plausibility(checks):
    r = result(checks, "PB-01", "2024")
    assert r["status"] == "FAIL" and r["actual"] == 271              # implied loan yield 271%
    r = result(checks, "PB-07", "2024")
    assert (r["actual"], r["expected"]) == (1200, 1540)
    assert result(checks, "PB-08", "2025F")["actual"] == 1000


def test_metrics(checks):
    m = checks["metrics"]
    assert (m["latest_audited"], m["capital_efficiency_pct"], m["debt_to_equity"]) == ("2024", 21.8, 0.57)
