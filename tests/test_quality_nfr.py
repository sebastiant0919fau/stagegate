"""Non-functional requirements and failure paths: NFR-01..04, 06, 07, 08, fail-safe, integration."""
import ast
import inspect
import time

import pytest

from conftest import Env
from stagegate import ai_assist
from stagegate.errors import Forbidden, Unauthenticated, ValidationError


# ---- NFR-01 privacy
def test_nfr01_schema_has_no_customer_pii_columns(env):
    cols = {r["name"].lower() for t in ("assets", "stage_status", "determinations", "overrides", "audit_log")
            for r in env.app.conn.execute(f"PRAGMA table_info({t})")}
    assert not cols & {"customer_name", "customer_email", "phone", "address", "ssn", "dob"}


def test_nfr01_sample_data_is_synthetic():
    import json
    from conftest import ROOT
    data = json.loads((ROOT / "data/sample_assets.json").read_text())
    assert data["_synthetic"] is True and all("@" not in json.dumps(a) for a in data["assets"])


# ---- NFR-02 security
def test_nfr02_invalid_and_missing_tokens_are_rejected(env):
    for tok in (None, "", "not-a-real-token"):
        with pytest.raises(Unauthenticated):
            env.app.access.authenticate(tok)


def test_nfr02_tokens_are_stored_hashed_not_in_plaintext(env):
    stored = " ".join(r["token_hash"] for r in env.app.conn.execute("SELECT token_hash FROM users"))
    assert not any(t in stored for t in env.tokens.values())


# ---- NFR-03 source traceability
def test_nfr03_asset_keeps_rules_version_and_determination_is_reproducible(env):
    old = env.register(title="EU launch", regions=["EU"])
    assert old["rules_version_used"] == 1 and old["required_stages"] == ["BRAND", "REGIONAL"]
    assert env.publish_v2() == 2
    new = env.register(title="EU launch 2", regions=["EU"])
    assert new["rules_version_used"] == 2 and new["required_stages"] == ["LEGAL", "BRAND", "REGIONAL"]
    assert env.app.get_asset_unchecked(old["asset_id"])["required_stages"] == ["BRAND", "REGIONAL"]   # not silently changed
    for aid in (old["asset_id"], new["asset_id"]):
        assert env.app.explain_determination(aid)["reproducible"] is True


def test_nfr03_resubmission_picks_up_the_current_rules_version(env):
    a = env.register(title="EU launch", regions=["EU"])
    env.review(a["asset_id"], "BRAND", "REJECTED", "headline")
    env.publish_v2()
    r = env.app.resubmit(env.u("campaign_manager"), a["asset_id"])
    assert r["rules_version_used"] == 2 and "LEGAL" in r["required_stages"]
    versions = [e["after_state"]["rules_version"] for e in env.app.audit.for_asset(a["asset_id"]) if e["event_type"] == "stages_determined"]
    assert versions == [1, 2]                                    # both determinations remain in the trail


# ---- NFR-04 / NFR-06 timing
def test_nfr04_decision_is_visible_immediately(env):
    a = env.register()
    t0 = time.perf_counter()
    env.review(a["asset_id"], "BRAND")
    assert env.app.get_asset_unchecked(a["asset_id"])["overall_status"] == "READY_TO_LAUNCH"
    assert time.perf_counter() - t0 < 5 * 60


def test_nfr06_determination_under_three_seconds(env):
    times = []
    for i in range(100):
        t0 = time.perf_counter()
        env.register(title=f"load {i}", regions=["US", "EU"], contains_claims=True)
        times.append(time.perf_counter() - t0)
    times.sort()
    assert times[94] < 3.0 and max(times) < 3.0                   # p95 and max
    print(f"NFR06 p50={times[49]*1000:.1f}ms p95={times[94]*1000:.1f}ms max={times[-1]*1000:.1f}ms")


# ---- NFR-07 AI boundaries
def test_nfr07_unconfirmed_ai_suggestion_is_refused(env):
    sug = env.app.suggest(env.u("campaign_manager"), "Save 20% off, guaranteed results")
    with pytest.raises(ValidationError):
        env.app.register_asset(env.u("campaign_manager"), "AI asset", "email", ["US"], {"contains_pricing": True},
                               ai_suggestion={"flags": {k: v["suggested"] for k, v in sug["flags"].items()}})


def test_nfr07_confirmed_vs_edited_suggestion_is_recorded(env):
    sug = env.app.suggest(env.u("campaign_manager"), "Save 20% off, guaranteed results")
    flags = {k: v["suggested"] for k, v in sug["flags"].items()}
    ok = env.app.register_asset(env.u("campaign_manager"), "A", "email", ["US"], flags, {"confirmed": True, "flags": flags})
    assert ok["flags_source"] == "ai_suggestion_confirmed"
    edited = dict(flags, regulated_content=True)
    ed = env.app.register_asset(env.u("campaign_manager"), "B", "email", ["US"], edited, {"confirmed": True, "flags": flags})
    assert ed["flags_source"] == "ai_suggestion_edited" and ed["ai_suggested_flags"] == flags


def test_nfr07_suggestion_is_labelled_and_never_writes(env):
    before = env.app.conn.execute("SELECT COUNT(*) c FROM audit_log").fetchone()["c"]
    out = env.app.suggest(env.u("campaign_manager"), "New low APR loan, #1 rated")
    assert "SUGGESTION ONLY" in out["label"] and out["flags"]["regulated_content"]["suggested"]
    assert env.app.conn.execute("SELECT COUNT(*) c FROM audit_log").fetchone()["c"] == before
    assert env.app.conn.execute("SELECT COUNT(*) c FROM assets").fetchone()["c"] == 0


def test_nfr07_ai_module_cannot_reach_registry_gate_or_database():
    tree = ast.parse(inspect.getsource(ai_assist))
    imported = {n.names[0].name if isinstance(n, ast.Import) else (n.module or "") for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))}
    assert imported <= {"re", "typing"}, imported                 # no db, service, gate, override, sqlite3


class _Broken:
    def suggest(self, text): raise RuntimeError("model offline")


def test_nfr07_ai_outage_falls_back_to_manual_entry(tmp_path):
    e = Env(tmp_path, classifier=_Broken())
    out = e.app.suggest(e.u("campaign_manager"), "anything")
    assert out["available"] is False and "manually" in out["note"]
    assert e.register(contains_pricing=True)["required_stages"] == ["LEGAL", "BRAND"]


def test_nfr07_only_campaign_managers_use_the_suggester(env):
    with pytest.raises(Forbidden):
        env.app.suggest(env.u("legal_reviewer"), "text")


# ---- fail-safe and integration failure paths
def test_failsafe_rules_unavailable_requires_all_stages_and_alerts_ops(env):
    env.app.conn.execute("DELETE FROM rules_versions")            # simulate the table being unavailable
    env.app.conn.commit()
    a = env.register()
    assert a["required_stages"] == ["LEGAL", "BRAND", "REGIONAL"] and a["failsafe"] and a["rules_version_used"] is None
    assert any(n["kind"] == "rules_unavailable" for n in env.app.notifications(env.u("marketing_ops")))


def test_failsafe_corrupt_rules_table_is_treated_as_unavailable(env):
    env.app.conn.execute("UPDATE rules_versions SET rules_json='{\"version\":1,\"home_market\":\"US\",\"rules\":[]}'")
    env.app.conn.commit()
    assert env.register()["failsafe"] is True


class _DownTracker:
    def __init__(self): self.up = False; self.got = []
    def push(self, payload):
        if not self.up: raise ConnectionError("tracker down")
        self.got.append(payload)


def test_integration_failure_is_logged_retried_and_never_changes_readiness(tmp_path):
    from stagegate.integration import sync_pending
    tr = _DownTracker()
    e = Env(tmp_path, tracker=tr)
    a = e.register(contains_pricing=True)
    assert a["overall_status"] == "NOT_LAUNCH_READY"
    pending = e.app.conn.execute("SELECT COUNT(*) c, MAX(last_error) err FROM tracker_outbox WHERE synced_at IS NULL").fetchone()
    assert pending["c"] >= 1 and "ConnectionError" in pending["err"]
    tr.up = True
    assert sync_pending(e.app.conn, tr, e.clock)["failed"] == 0 and tr.got[-1]["overall_status"] == "NOT_LAUNCH_READY"
