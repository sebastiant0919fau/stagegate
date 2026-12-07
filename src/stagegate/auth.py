"""Identity & Access Control: authenticate a token, then authorize an action (FR-05, FR-08, NFR-02).

Every write action in service.py calls authorize() first. Denied attempts are logged by the caller.
"""
import hashlib
import secrets
from dataclasses import dataclass

from .errors import Forbidden, Unauthenticated

ROLES = ("campaign_manager", "legal_reviewer", "brand_reviewer", "regional_reviewer",
         "marketing_ops", "marketing_director")
STAGES = ("LEGAL", "BRAND", "REGIONAL")
STAGE_ROLE = {"LEGAL": "legal_reviewer", "BRAND": "brand_reviewer", "REGIONAL": "regional_reviewer"}

# action -> roles allowed. Stage completion is checked separately via STAGE_ROLE.
PERMISSIONS = {
    "suggest_flags": {"campaign_manager"},
    "register_asset": {"campaign_manager"},
    "resubmit_asset": {"campaign_manager"},
    "launch_check": {"campaign_manager", "marketing_ops", "marketing_director"},
    "override": {"marketing_director"},
    "view_audit": {"marketing_ops", "marketing_director"},
    "run_sweep": {"marketing_ops"},
    "view_notifications": {"marketing_ops", "marketing_director"},
    "publish_rules": {"marketing_ops"},
}


@dataclass(frozen=True)
class User:
    user_id: str
    name: str
    role: str


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(24)


class AccessControl:
    def __init__(self, conn):
        self.conn = conn

    def authenticate(self, token: str | None) -> User:
        if not token:
            raise Unauthenticated("missing bearer token")
        row = self.conn.execute("SELECT * FROM users WHERE token_hash=?", (hash_token(token),)).fetchone()
        if not row:
            raise Unauthenticated("invalid token")
        return User(row["user_id"], row["name"], row["role"])

    @staticmethod
    def authorize(user: User, action: str) -> None:
        if user.role not in PERMISSIONS[action]:
            raise Forbidden(f"role '{user.role}' may not perform '{action}'")

    @staticmethod
    def authorize_stage(user: User, stage: str) -> None:
        """FR-08: only the role that owns this stage may change it."""
        if STAGE_ROLE[stage] != user.role:
            raise Forbidden(f"role '{user.role}' may not update stage {stage}")

    def users_in_role(self, role: str) -> list[str]:
        return [r["user_id"] for r in self.conn.execute("SELECT user_id FROM users WHERE role=?", (role,))]
