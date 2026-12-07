"""Runtime configuration. Everything comes from environment variables with safe defaults."""
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Config:
    db_path: str = field(default_factory=lambda: os.environ.get("STAGEGATE_DB", ".stagegate/stagegate.db"))
    state_dir: str = field(default_factory=lambda: os.environ.get("STAGEGATE_STATE_DIR", ".stagegate"))
    # FR-06: hours a required stage may stay open before escalation.
    stall_threshold_hours: float = field(default_factory=lambda: float(os.environ.get("STAGEGATE_STALL_HOURS", "48")))
    # NFR-10: minimum audit retention. The prototype has no purge path at all.
    audit_retention_years: int = 2
    # Demo mode exposes /api/demo/* (user switcher, clock control). Never enable in production.
    demo_mode: bool = field(default_factory=lambda: os.environ.get("STAGEGATE_DEMO", "1") == "1")
    host: str = field(default_factory=lambda: os.environ.get("STAGEGATE_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.environ.get("STAGEGATE_PORT", "8000")))
    min_override_chars: int = 15

    def ensure_dirs(self) -> None:
        Path(self.state_dir).mkdir(parents=True, exist_ok=True)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
