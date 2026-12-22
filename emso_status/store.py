"""SQLite storage. Every run is kept, so scores can be followed over time."""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,              -- running, finished, failed
    full INTEGER NOT NULL,             -- 0 for test runs on selected datasets
    source TEXT NOT NULL,
    harmonizer_version TEXT NOT NULL,
    specs_version TEXT,
    error TEXT
);
-- Issue lists rarely change between nights, so identical ones are stored once
CREATE TABLE IF NOT EXISTS details (
    hash TEXT PRIMARY KEY,
    json TEXT NOT NULL                 -- {metadata: [...], errors: [...], warnings: [...]}
);
CREATE TABLE IF NOT EXISTS results (
    run_id INTEGER NOT NULL REFERENCES runs(id),
    dataset_id TEXT NOT NULL,
    title TEXT,
    institution TEXT,
    doi TEXT,
    time_end TEXT,
    facility TEXT,
    facility_declared TEXT,
    facility_source TEXT,              -- current, old, mapping, none
    metadata_status TEXT NOT NULL,     -- checked, unreachable, error
    req_passed INTEGER, req_total INTEGER,
    opt_passed INTEGER, opt_total INTEGER,
    operational_status TEXT NOT NULL,  -- passed, failed, unreachable, error, skipped
    message TEXT,                      -- why something was unreachable or in error
    harmonized INTEGER,                -- 1, 0, or NULL when it could not be decided
    details_hash TEXT REFERENCES details(hash),
    PRIMARY KEY (run_id, dataset_id)
);
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")  # the website can read while a run writes
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    return db


def start_run(db, source: str, harmonizer_version: str, full: bool) -> int:
    with db:
        # The caller holds the run lock, so anything still "running" was interrupted
        db.execute("UPDATE runs SET status='failed', error='interrupted' WHERE status='running'")
        return db.execute(
            "INSERT INTO runs (started_at, status, full, source, harmonizer_version) VALUES (?,?,?,?,?)",
            (now(), "running", int(full), source, harmonizer_version)).lastrowid


def finish_run(db, run_id: int, specs_version: str | None, error: str | None = None) -> None:
    with db:
        db.execute("UPDATE runs SET finished_at=?, status=?, specs_version=?, error=? WHERE id=?",
                   (now(), "failed" if error else "finished", specs_version, error, run_id))


def save_result(db, run_id: int, result: dict, details: dict) -> None:
    text = json.dumps(details, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(text.encode()).hexdigest()
    row = {**result, "run_id": run_id, "details_hash": digest}
    with db:
        db.execute("INSERT OR IGNORE INTO details VALUES (?,?)", (digest, text))
        db.execute(f"INSERT INTO results ({','.join(row)}) VALUES ({','.join('?' * len(row))})",
                   tuple(row.values()))


def previous_run(db, run_id: int):
    return db.execute("SELECT * FROM runs WHERE id<? AND full=1 AND status='finished' "
                      "ORDER BY id DESC LIMIT 1", (run_id,)).fetchone()


def dataset_ids(db, run_id: int) -> set:
    return {r["dataset_id"] for r in db.execute("SELECT dataset_id FROM results WHERE run_id=?", (run_id,))}
