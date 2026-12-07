"""FR-03 status tracking, FR-04 gate, FR-08 role-restricted completion."""
import pytest

from stagegate.errors import Conflict, Forbidden, ValidationError
from stagegate.service import StageGate


def test_fr03_status_persists_with_identity_and_timestamp(env):
    a = env.register(contains_pricing=True)
    env.review(a["asset_id"], "LEGAL")
    fresh = StageGate(env.cfg, env.clock)                        # new connection = "after the session ends"
    legal = next(s for s in fresh.get_asset_unchecked(a["asset_id"])["stages"] if s["stage"] == "LEGAL")
    assert legal["status"] == "COMPLETED" and legal["reviewer_id"] == "legal_reviewer1" and legal["updated_at"].startswith("2026-12-01")


def test_fr03_illegal_transitions_are_refused(env):
    a = env.register()
    brand = env.u("brand_reviewer")
    with pytest.raises(Conflict):                                # cannot skip IN_PROGRESS
        env.app.update_stage(brand, a["asset_id"], "BRAND", "COMPLETED")
    env.review(a["asset_id"], "BRAND")
    with pytest.raises(Conflict):                                # COMPLETED is terminal
        env.app.update_stage(brand, a["asset_id"], "BRAND", "REJECTED", "changed my mind")


def test_fr03_rejection_requires_a_comment(env):
    a = env.register()
    brand = env.u("brand_reviewer")
    env.app.update_stage(brand, a["asset_id"], "BRAND", "IN_PROGRESS")
    with pytest.raises(ValidationError):
        env.app.update_stage(brand, a["asset_id"], "BRAND", "REJECTED", "   ")


def test_fr03_stage_not_required_for_asset_is_refused(env):
    a = env.register()                                           # BRAND only
    with pytest.raises(ValidationError):
        env.app.update_stage(env.u("legal_reviewer"), a["asset_id"], "LEGAL", "IN_PROGRESS")


def test_fr04_incomplete_required_stage_blocks_ready_to_launch(env):
    a = env.register(contains_pricing=True)
    env.review(a["asset_id"], "BRAND")                           # Legal intentionally left open
    v = env.app.launch_check(env.u("campaign_manager"), a["asset_id"])
    assert v["ready"] is False and v["missing"] == ["LEGAL"]
    assert env.app.get_asset_unchecked(a["asset_id"])["overall_status"] == "NOT_LAUNCH_READY"
    kinds = [n["kind"] for n in env.app.notifications(env.u("marketing_ops"))]
    assert "launch_blocked" in kinds


def test_fr04_all_required_completed_allows_ready(env):
    a = env.register(contains_pricing=True)
    env.review(a["asset_id"], "LEGAL")
    assert env.app.get_asset_unchecked(a["asset_id"])["overall_status"] == "NOT_LAUNCH_READY"
    env.review(a["asset_id"], "BRAND")
    v = env.app.launch_check(env.u("campaign_manager"), a["asset_id"])
    assert v["ready"] and v["basis"] == "all_required_stages_completed"
    assert env.app.get_asset_unchecked(a["asset_id"])["overall_status"] == "READY_TO_LAUNCH"


def test_fr04_rejected_stage_still_blocks(env):
    a = env.register()
    env.review(a["asset_id"], "BRAND", "REJECTED", "Logo is off-brand")
    assert env.app.launch_check(env.u("campaign_manager"), a["asset_id"])["ready"] is False


@pytest.mark.parametrize("stage,right_role", [("LEGAL", "legal_reviewer"), ("BRAND", "brand_reviewer"), ("REGIONAL", "regional_reviewer")])
def test_fr08_only_the_owning_role_may_change_a_stage(env, stage, right_role):
    a = env.register(regions=["US", "MX"], contains_pricing=True)
    wrong = [r for r in ("campaign_manager", "legal_reviewer", "brand_reviewer", "regional_reviewer", "marketing_ops", "marketing_director") if r != right_role]
    for role in wrong:
        with pytest.raises(Forbidden):
            env.app.update_stage(env.u(role), a["asset_id"], stage, "IN_PROGRESS")
    st = next(s for s in env.app.get_asset_unchecked(a["asset_id"])["stages"] if s["stage"] == stage)
    assert st["status"] == "NOT_STARTED"                          # nothing changed
    denied = [e for e in env.app.audit.for_asset(a["asset_id"]) if e["event_type"] == "access_denied"]
    assert len(denied) == len(wrong)                              # every attempt was logged


def test_fr08_no_other_code_path_sets_a_stage_to_completed():
    import inspect
    import stagegate.service as svc
    src = inspect.getsource(svc)
    assert src.count("UPDATE stage_status SET status") == 1       # only update_stage can change a status


def test_nfr08_gate_is_the_only_writer_of_overall_status():
    import inspect
    import stagegate.service as svc
    src = inspect.getsource(svc)
    assert src.count("UPDATE assets SET overall_status") == 1     # only _recompute, which calls gate.evaluate
    assert not hasattr(svc.StageGate, "set_status") and not hasattr(svc.StageGate, "mark_ready")


def test_fr03_task_queue_shows_each_role_only_its_own_open_stages(env):
    a = env.register(title="Queue test", regions=["US", "MX"], contains_pricing=True)
    assert [t["stage"] for t in env.app.my_tasks(env.u("legal_reviewer"))] == ["LEGAL"]
    assert [t["stage"] for t in env.app.my_tasks(env.u("regional_reviewer"))] == ["REGIONAL"]
    assert env.app.my_tasks(env.u("campaign_manager")) == []
    env.review(a["asset_id"], "LEGAL")
    assert env.app.my_tasks(env.u("legal_reviewer")) == []        # completed work leaves the queue
