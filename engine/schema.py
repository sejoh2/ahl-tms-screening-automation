"""Build the JSON schemas sent to Gemini (`responseJsonSchema`). Run: python -m engine.schema

The field catalogue is documented in .claude/skills/memo-extraction/SKILL.md. Keep the two in step.
Gemini accepts JSON Schema type arrays such as ["string", "null"] (verified against the live API on 2026-11-26).
"""
from __future__ import annotations

import json

from engine.config import CONFIG

SCHEMA_VERSION = "2026-11-26.1"


def ev(kind: str = "string") -> dict:
    """Evidence object: a value with its source."""
    return {
        "type": "object",
        "properties": {
            "value": {"type": [kind, "null"]},
            "doc": {"type": "string"},
            "page": {"type": ["integer", "null"]},
            "quote": {"type": "string"},
            "found": {"type": "boolean"},
        },
        "required": ["value", "doc", "page", "quote", "found"],
    }


def ev_list(kind: str = "string") -> dict:
    return {"type": "array", "items": ev(kind)}


def obj(props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props)}


FIN_ROW = {
    "type": "object",
    "properties": {
        "label": {"type": "string"},
        "values": {"type": "array", "items": {"type": ["number", "null"]}},
        "doc": {"type": "string"},
        "page": {"type": "integer"},
        "quote": {"type": "string"},
    },
    "required": ["label", "values", "doc", "page", "quote"],
}


# Fact keys: <group>.<field>. Repeated facts (claims, list items) use the same key with item = 0, 1, 2 ...
# Grouped records (people, use of proceeds, shareholders, tier claims) share an item number across fields.
FACT_KEYS = {
    "company": ["name", "legal_form", "founded_year", "hq_city", "description", "sector", "countries_operating",
                "countries_planned", "farmers_served", "field_officers"],
    "funding": ["amount_claims", "debt_amount", "equity_amount", "use_of_proceeds.item", "use_of_proceeds.amount",
                "use_of_proceeds.instrument", "security_offered", "collateral_liquidation_months"],
    "team": ["people.name", "people.role", "people.years_experience", "people.prior_employers", "team_tenure_years",
             "in_market_statement"],
    "governance": ["board_composition", "independent_directors", "investor_representatives", "board_meeting_frequency",
                   "charter_documented", "reputation_statement"],
    "capital": ["shareholders.holder", "shareholders.pct", "shareholders.type", "other_lenders_statement",
                "overdue_debt_statement", "deal_source", "auditor"],
    "model": ["revenue_streams", "loan_tenor_months", "repayment_mechanism", "retention_claim",
              "processor_partners_count", "moat_claims"],
    "impact": ["women_clients_pct", "youth_clients_pct", "women_reached", "youth_reached", "climate_loans_pct",
               "climate_examples", "yield_uplift_claim", "income_uplift_claim", "sdgs", "produce_marketed_tonnes",
               "gender_2x_claim"],
    "market": ["addressable_market_claims", "growth_plans", "pilots"],
    "memo_claims": ["country_tier.country", "country_tier.tier", "capital_efficiency_claim", "gross_margin_claim",
                    "leverage_claim", "fx_rate_claim", "net_income_claim"],
}


def fact_keys() -> list[str]:
    return [f"{g}.{f}" for g, fields in FACT_KEYS.items() for f in fields]


def extraction_schema() -> dict:
    """Facts call. A flat list keeps the schema small: the nested version exceeded Gemini's
    schema-complexity limit (HTTP 400 'too many states', 2026-11-26). Code rebuilds the nesting."""
    fact = obj({
        "key": {"type": "string"},
        "item": {"type": ["integer", "null"]},
        "value_text": {"type": ["string", "null"]},
        "value_number": {"type": ["number", "null"]},
        "doc": {"type": "string"},
        "page": {"type": ["integer", "null"]},
        "quote": {"type": "string"},
    })
    return obj({"facts": {"type": "array", "items": fact}, "not_found": {"type": "array", "items": {"type": "string"}}})


def financials_schema() -> dict:
    """Second extraction call: the statement tables. Split from the facts call because one schema
    covering both exceeded Gemini's schema-complexity limit (HTTP 400, 2026-11-26)."""
    return {
        "type": "object",
        "properties": {
            "memo_selected_financials": {"type": "array", "items": FIN_ROW},
            "financials": obj({
                "units": ev(),
                "years": {"type": "array", "items": {"type": "string"}, "description": "Column headings as printed, e.g. 2021 ... 2025F"},
                "income_statement": {"type": "array", "items": FIN_ROW},
                "balance_sheet": {"type": "array", "items": FIN_ROW},
                "cash_flow": {"type": "array", "items": FIN_ROW},
                "revenue_mix": {"type": "array", "items": obj({"stream": ev(), "share_low_pct": ev("number"), "share_high_pct": ev("number")})},
            }),
        },
        "required": ["memo_selected_financials", "financials"],
    }


JUDGEMENT_ROWS = [23, 24, 25, 27, 28, 29, 32, 37, 38, 41, 42, 44]


def judgement_schema() -> dict:
    cite = {"type": "array", "items": obj({"doc": {"type": "string", "enum": ["MEMO", "FS"]}, "page": {"type": "integer"}, "quote": {"type": "string"}})}
    row = obj({
        "row": {"type": "integer", "enum": JUDGEMENT_ROWS},
        "score": {"type": ["integer", "null"], "minimum": 1, "maximum": 3, "description": "null when the documents give no information"},
        "basis": {"type": "string", "description": "Which level of AHL's guide is met and why, max 40 words"},
        "evidence": cite,
        "would_change": {"type": "string", "description": "What information would change the score, max 25 words"},
    })
    return {
        "type": "object",
        "properties": {
            "rows": {"type": "array", "items": row},
            "business_description": {"type": "string", "description": "Max 60 words, facts only, from the documents"},
            "sector": {"type": "string", "description": "Sector in the company's own words, max 10 words"},
            "customer_value_proposition": {"type": "string"},
        },
        "required": ["rows", "business_description", "sector", "customer_value_proposition"],
    }


def main() -> None:
    (CONFIG / "extraction_schema.json").write_text(json.dumps(extraction_schema(), indent=1), encoding="utf-8")
    (CONFIG / "financials_schema.json").write_text(json.dumps(financials_schema(), indent=1), encoding="utf-8")
    (CONFIG / "judgement_schema.json").write_text(json.dumps(judgement_schema(), indent=1), encoding="utf-8")
    print("schemas written:", SCHEMA_VERSION)


if __name__ == "__main__":
    main()
