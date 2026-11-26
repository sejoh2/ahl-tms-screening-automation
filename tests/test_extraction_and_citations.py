"""Extraction mapping and citation checks."""
from engine import citations, schema


def test_every_statement_line_maps_to_a_canonical_key(fin):
    assert fin.unmatched == []
    assert fin.years == ["2021", "2022", "2023", "2024", "2025F"]
    assert len(fin.lines["income_statement"]) == 19
    assert len(fin.lines["balance_sheet"]) == 28
    assert len(fin.lines["cash_flow"]) == 21


def test_brackets_become_negatives(fin):
    assert fin.v("cost_of_sales", "2024") == -7000
    assert fin.v("ecl", "2024") == -450
    assert fin.v("cf_loans", "2024") == -1600


def test_dash_is_null_not_zero(fin):
    assert fin.v("cfo", "2024") is None  # printed as (-) in the FS


def test_all_quotes_and_numbers_are_on_the_cited_pages(extraction, texts):
    s = citations.run(extraction, texts)["summary"]
    assert s["quotes_verified"] == s["quotes_total"] == 94
    assert s["numbers_verified"] == s["numbers_total"]


def test_invented_quote_is_caught(texts):
    r = citations.check_quote(texts, "MEMO", 3, "AgriWave has a loan book of 25 million dollars and no other lenders")
    assert r["status"] == "NOT_FOUND"


def test_wrong_page_is_caught(texts):
    r = citations.check_quote(texts, "MEMO", 1, "Collateral can be liquidated within nine months if required.")
    assert r["status"] == "WRONG_PAGE" and r["found_on"] == 4


def test_number_not_on_page_is_caught(texts):
    assert citations.check_number(texts, "FS", 1, 12500) == "PASS"
    assert citations.check_number(texts, "FS", 1, 12600) == "NOT_ON_PAGE"


def test_fact_keys_are_unique():
    keys = schema.fact_keys()
    assert len(keys) == len(set(keys))
