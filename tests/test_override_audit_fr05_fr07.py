"""FR-05 director override, FR-07 audit trail, NFR-02/NFR-10 integrity."""
import sqlite3

import pytest

from stagegate.errors import Conflict, Forbidden, ValidationError


def blocked_asset(env):
    a = env.register(contains_pricing=True)
    env.review(a["asset_id"], "BRAND")
    return a["asset_id"]


@pytest.mark.parametrize("text", ["", "   ", None, "too short"])
def test_fr05_override_without_real_justification_is_rejected(env, text):
    aid = blocked_asset(env)
    with pytest.raises(ValidationError):
        env.app.override(env.u("marketing_director"), aid, text)
    assert env.app.get_asset_unchecked(aid)["overall_status"] == "NOT_LAUNCH_READY"


@pytest.mark.parametrize("role", ["campaign_manager", "legal_reviewer", "marketing_ops"])
def test_fr05_non_directors_cannot_override_and_the_attempt_is_logged(env, role):
    aid = blocked_asset(env)
    with pytest.raises(Forbidden):
        env.app.override(env.u(role), aid, "I really need this to launch today")
    assert any(e["event_type"] == "access_denied" and e["actor_id"] == f"{role}1" for e in env.app.audit.for_asset(aid))
    assert env.app.get_asset_unchecked(aid)["overall_status"] == "NOT_LAUNCH_READY"


def test_fr05_valid_override_is_recorded_with_all_fields(env):
    aid = blocked_asset(env)
    v = env.app.override(env.u("marketing_director"), aid, "Legal confirmed by phone; written sign-off due Monday")
    assert v["ready"] and v["basis"] == "director_override"
    a = env.app.get_asset_unchecked(aid)
    assert a["overall_status"] == "READY_TO_LAUNCH" and a["override"]["approver_id"] == "marketing_director1"
    ev = [e for e in env.app.audit.for_asset(aid) if e["event_type"] == "override"][0]
    assert ev["actor_id"] == "marketing_director1" and "phone" in ev["detail"] and ev["timestamp"] and ev["after_state"]["basis"] == "director_override"
    assert next(s for s in a["stages"] if s["stage"] == "LEGAL")["status"] == "NOT_STARTED"   # override never fakes a review


def test_fr05_override_not_needed_when_everything_is_complete(env):
    a = env.register()
    env.review(a["asset_id"], "BRAND")
    with pytest.raises(Conflict):
        env.app.override(env.u("marketing_director"), a["asset_id"], "no reason to override this")


def test_fr05_resubmission_voids_the_override(env):
    a = env.register(contains_pricing=True)
    aid = a["asset_id"]
    env.review(aid, "LEGAL", "REJECTED", "Missing disclaimer")
    env.app.override(env.u("marketing_director"), aid, "Launch window closes tonight; legal accepted risk")
    assert env.app.get_asset_unchecked(aid)["overall_status"] == "READY_TO_LAUNCH"
    r = env.app.resubmit(env.u("campaign_manager"), aid, title="Spring Sale Email v2")
    assert r["override"] is None and r["overall_status"] == "NOT_LAUNCH_READY" and r["revision"] == 2


def test_dc2_resubmit_resets_prior_approvals_and_reopens_stages(env):
    a = env.register(contains_pricing=True)
    aid = a["asset_id"]
    env.review(aid, "BRAND")
    env.review(aid, "LEGAL", "REJECTED", "Missing disclaimer")
    r = env.app.resubmit(env.u("campaign_manager"), aid, title="v2 with disclaimer")
    assert [s["status"] for s in r["stages"]] == ["NOT_STARTED", "NOT_STARTED"]      # Brand approval applied to old content
    assert any(e["event_type"] == "asset_resubmitted" for e in env.app.audit.for_asset(aid))


def test_dc2_resubmit_requires_a_prior_rejection(env):
    a = env.register()
    with pytest.raises(Conflict):
        env.app.resubmit(env.u("campaign_manager"), a["asset_id"])


def test_fr07_audit_trail_matches_the_actions_performed_in_order(env):
    a = env.register(contains_pricing=True)
    aid = a["asset_id"]
    env.review(aid, "LEGAL")
    env.review(aid, "BRAND")
    env.app.launch_check(env.u("campaign_manager"), aid)
    log = env.app.audit_log(env.u("marketing_ops"), aid)
    types = [e["event_type"] for e in log]
    assert types[:2] == ["asset_registered", "stages_determined"]
    changes = [(e["after_state"]["stage"], e["after_state"]["status"]) for e in log if e["event_type"] == "stage_status_change"]
    assert changes == [("LEGAL", "IN_PROGRESS"), ("LEGAL", "COMPLETED"), ("BRAND", "IN_PROGRESS"), ("BRAND", "COMPLETED")]
    assert types[-1] == "launch_check_passed" and "overall_status_change" in types
    ids = [e["event_id"] for e in log]
    assert ids == sorted(ids) and all(e["actor_id"] for e in log)


def test_fr07_only_ops_and_director_can_read_the_audit_log(env):
    a = env.register()
    for role in ("campaign_manager", "brand_reviewer"):
        with pytest.raises(Forbidden):
            env.app.audit_log(env.u(role), a["asset_id"])


def test_nfr10_audit_log_rejects_update_and_delete(env):
    env.register()
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        env.app.conn.execute("UPDATE audit_log SET actor_id='someone_else' WHERE event_id=1")
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        env.app.conn.execute("DELETE FROM audit_log")
    assert env.cfg.audit_retention_years >= 2


def test_nfr10_hash_chain_detects_tampering_even_if_triggers_are_dropped(env):
    a = env.register(contains_pricing=True)
    env.review(a["asset_id"], "LEGAL")
    assert env.app.verify_audit(env.u("marketing_ops"))["ok"]
    env.app.conn.execute("DROP TRIGGER audit_no_update")          # an attacker with raw DB access
    env.app.conn.execute("UPDATE audit_log SET actor_id='mallory' WHERE event_id=3")
    env.app.conn.commit()
    res = env.app.verify_audit(env.u("marketing_ops"))
    assert res["ok"] is False and res["broken_at_event"] == 3
