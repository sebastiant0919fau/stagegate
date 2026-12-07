"""Rules Engine (Stage Determination Service) and versioned Rules Table (FR-01, FR-02, NFR-03).

Rules are data, not code. A rule fires when ANY of its conditions match. Publishing a new
table creates a new immutable version; existing assets keep the version recorded at intake.
"""
import json

from .auth import STAGES
from .errors import RulesUnavailable, ValidationError

ASSET_TYPES = ("email", "paid_social", "display_ad", "landing_page", "organic_social")
FLAGS = ("contains_claims", "contains_pricing", "regulated_content")
CONDITION_KEYS = {"flag", "type_in", "region_in", "region_not_home"}


def validate_table(table: dict) -> None:
    """Raise RulesUnavailable if the table is malformed. A bad table must never be used."""
    try:
        assert isinstance(table["version"], int) and table["version"] >= 1
        assert isinstance(table["home_market"], str) and table["home_market"]
        assert table["rules"], "no rules"
        for r in table["rules"]:
            assert r["stage"] in STAGES, f"unknown stage {r['stage']}"
            assert r["rule_id"] and r["any"], "rule needs id and conditions"
            for cond in r["any"]:
                assert len(cond) == 1 and set(cond) <= CONDITION_KEYS, f"bad condition {cond}"
                if "flag" in cond:
                    assert cond["flag"] in FLAGS, f"unknown flag {cond['flag']}"
    except (AssertionError, KeyError, TypeError) as exc:
        raise RulesUnavailable(f"invalid rules table: {exc}") from exc


def _matches(cond: dict, asset: dict, home: str) -> bool:
    if "flag" in cond:
        return bool(asset["flags"].get(cond["flag"]))
    if "type_in" in cond:
        return asset["type"] in cond["type_in"]
    if "region_in" in cond:
        return any(r in cond["region_in"] for r in asset["regions"])
    if "region_not_home" in cond:
        return any(r != home for r in asset["regions"])
    raise RulesUnavailable(f"unsupported condition {cond}")


def evaluate(table: dict, asset: dict) -> tuple[list[str], list[dict]]:
    """Pure function: (required stages in canonical order, reasons naming each rule that fired)."""
    home = table["home_market"]
    required, reasons = set(), []
    for rule in table["rules"]:
        fired = [c for c in rule["any"] if _matches(c, asset, home)]
        if fired:
            required.add(rule["stage"])
            reasons.append({"rule_id": rule["rule_id"], "stage": rule["stage"], "matched": fired[0]})
    return [s for s in STAGES if s in required], reasons


def validate_asset_input(title, type_, regions, flags) -> dict:
    if not isinstance(title, str) or not title.strip() or len(title) > 200:
        raise ValidationError("title is required (max 200 characters)")
    if type_ not in ASSET_TYPES:
        raise ValidationError(f"type must be one of {ASSET_TYPES}")
    if (not isinstance(regions, list) or not regions
            or not all(isinstance(r, str) and r.isalpha() and 2 <= len(r) <= 3 for r in regions)):
        raise ValidationError("regions must be a non-empty list of region codes such as ['US','EU']")
    if not isinstance(flags, dict) or set(flags) - set(FLAGS) or not all(isinstance(v, bool) for v in flags.values()):
        raise ValidationError(f"flags must be booleans among {FLAGS}")
    return {"title": title.strip(), "type": type_, "regions": sorted({r.upper() for r in regions}),
            "flags": {f: bool(flags.get(f, False)) for f in FLAGS}}


class RulesTable:
    def __init__(self, conn, clock):
        self.conn, self.clock = conn, clock

    def publish(self, table: dict, published_by: str) -> int:
        from .clock import iso
        validate_table(table)
        latest = self.conn.execute("SELECT MAX(version) m FROM rules_versions").fetchone()["m"] or 0
        if table["version"] != latest + 1:
            raise ValidationError(f"next version must be {latest + 1}, got {table['version']}")
        self.conn.execute(
            "INSERT INTO rules_versions(version,effective_date,published_at,published_by,rules_json) VALUES(?,?,?,?,?)",
            (table["version"], table.get("effective_date", ""), iso(self.clock.now()), published_by,
             json.dumps(table, sort_keys=True)))
        return table["version"]

    def current(self) -> dict:
        """Latest published version. Raises RulesUnavailable on any failure (callers fail safe)."""
        try:
            row = self.conn.execute("SELECT rules_json FROM rules_versions ORDER BY version DESC LIMIT 1").fetchone()
        except Exception as exc:
            raise RulesUnavailable(f"rules store unreadable: {exc}") from exc
        if not row:
            raise RulesUnavailable("no rules published")
        table = json.loads(row["rules_json"])
        validate_table(table)
        return table

    def get_version(self, version: int) -> dict:
        row = self.conn.execute("SELECT rules_json FROM rules_versions WHERE version=?", (version,)).fetchone()
        if not row:
            raise RulesUnavailable(f"rules version {version} not found")
        return json.loads(row["rules_json"])

    def determine(self, asset: dict) -> dict:
        """Required stages for an asset. Fail-safe: if the table is unusable, require ALL stages."""
        try:
            table = self.current()
            required, reasons = evaluate(table, asset)
            return {"required": required, "reasons": reasons, "rules_version": table["version"], "failsafe": False}
        except RulesUnavailable as exc:
            return {"required": list(STAGES), "reasons": [{"rule_id": "FAILSAFE", "detail": str(exc)}],
                    "rules_version": None, "failsafe": True}
