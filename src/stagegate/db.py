"""SQLite schema. The audit_log table is append-only, enforced by triggers (FR-07, NFR-10)."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  user_id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE);

CREATE TABLE IF NOT EXISTS rules_versions(
  version INTEGER PRIMARY KEY, effective_date TEXT NOT NULL, published_at TEXT NOT NULL,
  published_by TEXT NOT NULL, rules_json TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS assets(
  asset_id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, type TEXT NOT NULL,
  regions_json TEXT NOT NULL, flags_json TEXT NOT NULL, flags_source TEXT NOT NULL,
  ai_suggested_json TEXT, required_stages_json TEXT NOT NULL, rules_version INTEGER,
  failsafe INTEGER NOT NULL DEFAULT 0, revision INTEGER NOT NULL DEFAULT 1,
  overall_status TEXT NOT NULL, created_by TEXT NOT NULL, created_at TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS stage_status(
  asset_id INTEGER NOT NULL, stage TEXT NOT NULL, status TEXT NOT NULL,
  reviewer_id TEXT, comment TEXT, updated_at TEXT NOT NULL, requested_at TEXT NOT NULL,
  PRIMARY KEY(asset_id, stage));

CREATE TABLE IF NOT EXISTS determinations(
  id INTEGER PRIMARY KEY AUTOINCREMENT, asset_id INTEGER NOT NULL, revision INTEGER NOT NULL,
  rules_version INTEGER, required_json TEXT NOT NULL, reasons_json TEXT NOT NULL,
  failsafe INTEGER NOT NULL, created_at TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS overrides(
  id INTEGER PRIMARY KEY AUTOINCREMENT, asset_id INTEGER NOT NULL, revision INTEGER NOT NULL,
  approver_id TEXT NOT NULL, justification TEXT NOT NULL, overridden_at TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1, resulting_status TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS audit_log(
  event_id INTEGER PRIMARY KEY AUTOINCREMENT, asset_id INTEGER, event_type TEXT NOT NULL,
  actor_id TEXT, ts TEXT NOT NULL, before_json TEXT, after_json TEXT, detail TEXT,
  prev_hash TEXT NOT NULL, hash TEXT NOT NULL);

CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;

CREATE TABLE IF NOT EXISTS notifications(
  id INTEGER PRIMARY KEY AUTOINCREMENT, asset_id INTEGER, stage TEXT, kind TEXT NOT NULL,
  recipients_json TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL,
  dedupe_key TEXT UNIQUE);

CREATE TABLE IF NOT EXISTS tracker_outbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT, asset_id INTEGER NOT NULL, payload_json TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0, synced_at TEXT, last_error TEXT);
"""


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()
