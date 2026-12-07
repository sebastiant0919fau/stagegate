import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from stagegate.auth import User
from stagegate.clock import FixedClock
from stagegate.config import Config
from stagegate.service import StageGate

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


class Env:
    def __init__(self, tmp_path, classifier=None, tracker=None):
        self.cfg = Config(db_path=str(tmp_path / "t.db"), state_dir=str(tmp_path), demo_mode=True)
        self.clock = FixedClock(T0)
        self.app = StageGate(self.cfg, self.clock, classifier=classifier, tracker=tracker)
        self.tokens = self.app.seed_users()
        self.app.rules.publish(json.loads((ROOT / "rules/rules_v1.json").read_text()), "system")
        self.app.conn.commit()

    def u(self, role: str) -> User:
        return self.app.access.authenticate(self.tokens[f"{role}1"])

    def register(self, title="Spring Sale Email", type_="email", regions=("US",), **flags):
        f = {"contains_claims": False, "contains_pricing": False, "regulated_content": False} | flags
        return self.app.register_asset(self.u("campaign_manager"), title, type_, list(regions), f)

    def review(self, asset_id, stage, final="COMPLETED", comment=None):
        role = {"LEGAL": "legal_reviewer", "BRAND": "brand_reviewer", "REGIONAL": "regional_reviewer"}[stage]
        self.app.update_stage(self.u(role), asset_id, stage, "IN_PROGRESS")
        return self.app.update_stage(self.u(role), asset_id, stage, final, comment)

    def publish_v2(self):
        return self.app.publish_rules(self.u("marketing_ops"), json.loads((ROOT / "rules/rules_v2.json").read_text()))


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)
