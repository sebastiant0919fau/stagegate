"""FR-06 stall notifications, tested with an injected clock (no sleeping)."""
import pytest

from stagegate.errors import Forbidden


def test_fr06_no_alert_just_before_threshold_alert_exactly_at_it(env):
    a = env.register(contains_pricing=True)
    ops = env.u("marketing_ops")
    env.clock.advance(47.99)
    assert env.app.run_sweep(ops) == []
    env.clock.advance(0.01)                                       # exactly 48h
    sent = env.app.run_sweep(ops)
    assert {(s["asset_id"], s["stage"]) for s in sent} == {(a["asset_id"], "LEGAL"), (a["asset_id"], "BRAND")}


def test_fr06_recipients_are_campaign_manager_and_marketing_ops(env):
    env.register()
    env.clock.advance(48)
    env.app.run_sweep(env.u("marketing_ops"))
    n = [x for x in env.app.notifications(env.u("marketing_ops")) if x["kind"] == "stage_stalled"][0]
    assert set(n["recipients"]) == {"campaign_manager1", "marketing_ops1"}


def test_fr06_sweep_is_idempotent(env):
    env.register()
    env.clock.advance(60)
    assert len(env.app.run_sweep(env.u("marketing_ops"))) == 1
    assert env.app.run_sweep(env.u("marketing_ops")) == []


def test_fr06_completed_and_rejected_stages_do_not_alert(env):
    a = env.register(contains_pricing=True)
    env.review(a["asset_id"], "LEGAL")
    env.review(a["asset_id"], "BRAND", "REJECTED", "off brand")
    env.clock.advance(100)
    assert env.app.run_sweep(env.u("marketing_ops")) == []


def test_fr06_configurable_threshold(env):
    env.cfg.stall_threshold_hours = 4
    env.register()
    env.clock.advance(4)
    assert len(env.app.run_sweep(env.u("marketing_ops"))) == 1


def test_fr06_only_ops_can_trigger_a_sweep(env):
    with pytest.raises(Forbidden):
        env.app.run_sweep(env.u("campaign_manager"))
