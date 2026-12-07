"""FR-01 intake + FR-02 rules-table determination, including edge cases."""
import pytest

from stagegate.errors import RulesUnavailable, ValidationError
from stagegate.rules import validate_table

CASES = [  # (type, regions, flags, expected stages)
    ("email", ["US"], {}, ["BRAND"]),
    ("email", ["US"], {"contains_pricing": True}, ["LEGAL", "BRAND"]),
    ("paid_social", ["US"], {"contains_claims": True}, ["LEGAL", "BRAND"]),
    ("landing_page", ["US"], {"regulated_content": True}, ["LEGAL", "BRAND"]),
    ("display_ad", ["MX"], {}, ["BRAND", "REGIONAL"]),                       # no claims, localized
    ("organic_social", ["US", "CA"], {}, ["BRAND", "REGIONAL"]),             # no claims, multi-region
    ("email", ["US", "EU"], {"contains_pricing": True}, ["LEGAL", "BRAND", "REGIONAL"]),
    ("email", ["EU"], {"contains_claims": True, "contains_pricing": True, "regulated_content": True}, ["LEGAL", "BRAND", "REGIONAL"]),
    ("email", ["us"], {}, ["BRAND"]),                                        # case-insensitive home market
]


@pytest.mark.parametrize("type_,regions,flags,expected", CASES)
def test_fr01_fr02_attribute_matrix(env, type_, regions, flags, expected):
    a = env.register(type_=type_, regions=regions, **flags)
    assert a["required_stages"] == expected
    assert [s["stage"] for s in a["stages"]] == expected
    assert all(s["status"] == "NOT_STARTED" for s in a["stages"])


def test_fr02_reasons_name_the_rules_that_fired(env):
    a = env.register(regions=["US", "EU"], contains_pricing=True)
    assert {r["rule_id"] for r in a["rules_fired"]} == {"R-LEGAL-CONTENT", "R-BRAND-CUSTOMER-FACING", "R-REGIONAL-LOCALIZED"}


@pytest.mark.parametrize("bad", [
    dict(title="", type_="email", regions=["US"], flags={}),
    dict(title="x", type_="podcast", regions=["US"], flags={}),
    dict(title="x", type_="email", regions=[], flags={}),
    dict(title="x", type_="email", regions=["United States"], flags={}),
    dict(title="x", type_="email", regions=["US"], flags={"customer_email": True}),
    dict(title="x", type_="email", regions=["US"], flags={"contains_claims": "yes"}),
    dict(title="x" * 201, type_="email", regions=["US"], flags={}),
])
def test_fr01_invalid_intake_is_rejected(env, bad):
    with pytest.raises(ValidationError):
        env.app.register_asset(env.u("campaign_manager"), bad["title"], bad["type_"], bad["regions"], bad["flags"])


def test_fr02_malformed_rules_table_cannot_be_published(env):
    bad = {"version": 2, "home_market": "US", "rules": [{"rule_id": "X", "stage": "LEGAL", "any": [{"bogus": 1}]}]}
    with pytest.raises(RulesUnavailable):
        validate_table(bad)
    with pytest.raises(RulesUnavailable):
        env.app.publish_rules(env.u("marketing_ops"), bad)


def test_fr02_versions_must_be_sequential(env):
    with pytest.raises(ValidationError):
        env.app.publish_rules(env.u("marketing_ops"), {"version": 5, "home_market": "US", "rules": [
            {"rule_id": "A", "stage": "BRAND", "any": [{"type_in": ["email"]}]}]})
