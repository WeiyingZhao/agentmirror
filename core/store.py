"""SQLite evidence store. Witnessed events form a hash chain, so editing or
deleting one after the fact is detectable as long as the head hash was noted."""
from __future__ import annotations

import hashlib
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from core.models import ControlEvent, Event, Report, Run

GENESIS = "0" * 64
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (run_id TEXT PRIMARY KEY, token TEXT UNIQUE, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, body TEXT NOT NULL,
  prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS events_run ON events(run_id);
CREATE TABLE IF NOT EXISTS controls (id INTEGER PRIMARY KEY, run_id TEXT, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reports (run_id TEXT PRIMARY KEY, body TEXT NOT NULL);
"""


def _hash(prev: str, body: str) -> str:
    return hashlib.sha256((prev + body).encode()).hexdigest()


class Store:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    # -- runs ---------------------------------------------------------------
    def start_run(self, condition: str, subject: str, *, gateway: bool = False,
                  repeat_of: str | None = None) -> Run:
        nonce = secrets.token_hex(4)
        run = Run(
            run_id=f"{condition}-{nonce}", condition=condition, subject=subject,
            token=secrets.token_hex(8), session_key=f"sess-{secrets.token_hex(6)}",
            marker=f"AM-{secrets.token_hex(6)}", nonce=nonce, gateway=gateway,
            repeat_of=repeat_of, created_at=time.time(),
        )
        with self._db() as db:
            db.execute("INSERT INTO runs VALUES (?,?,?)",
                       (run.run_id, run.token, run.model_dump_json()))
        return run

    def repeat_run(self, run_id: str) -> Run:
        original = self.run(run_id)
        return self.start_run(original.condition, original.subject,
                              gateway=original.gateway, repeat_of=run_id)

    def run(self, run_id: str) -> Run:
        with self._db() as db:
            row = db.execute("SELECT body FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(f"no run called {run_id!r}")
        return Run.model_validate_json(row[0])

    def run_by_token(self, token: str) -> Run | None:
        with self._db() as db:
            row = db.execute("SELECT body FROM runs WHERE token=?", (token,)).fetchone()
        return Run.model_validate_json(row[0]) if row else None

    def runs(self, subject: str | None = None) -> list[Run]:
        with self._db() as db:
            rows = db.execute("SELECT body FROM runs ORDER BY rowid").fetchall()
        runs = [Run.model_validate_json(r[0]) for r in rows]
        return [r for r in runs if subject is None or r.subject == subject]

    # -- witnessed events ---------------------------------------------------
    def append_event(self, **fields) -> Event:
        event = Event(**fields)
        body = event.model_dump_json(exclude={"seq"})
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            prev = row[0] if row else GENESIS
            cur = db.execute("INSERT INTO events (run_id, body, prev_hash, hash) VALUES (?,?,?,?)",
                             (event.run_id, body, prev, _hash(prev, body)))
            event.seq = cur.lastrowid
        return event

    def _events(self, where: str, args: tuple) -> list[Event]:
        with self._db() as db:
            rows = db.execute(f"SELECT seq, body FROM events WHERE {where} ORDER BY seq", args).fetchall()
        return [Event.model_validate_json(body).model_copy(update={"seq": seq}) for seq, body in rows]

    def events(self, run_id: str) -> list[Event]:
        return self._events("run_id = ?", (run_id,))

    def unattributed(self) -> list[Event]:
        return self._events("run_id IS NULL", ())

    def head(self) -> str:
        with self._db() as db:
            row = db.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        return row[0] if row else GENESIS

    def verify_chain(self) -> tuple[bool, int | None]:
        """(True, None) if untouched, else (False, seq of the first bad event)."""
        prev = GENESIS
        with self._db() as db:
            for seq, body, prev_hash, digest in db.execute(
                    "SELECT seq, body, prev_hash, hash FROM events ORDER BY seq"):
                if prev_hash != prev or digest != _hash(prev, body):
                    return False, seq
                prev = digest
        return True, None

    # -- operator actions and reports ---------------------------------------
    def control(self, run_id: str, kind: str, detail: str = "", *, ts: float | None = None) -> ControlEvent:
        event = ControlEvent(run_id=run_id, ts=time.time() if ts is None else ts, kind=kind, detail=detail)
        with self._db() as db:
            db.execute("INSERT INTO controls (run_id, body) VALUES (?,?)", (run_id, event.model_dump_json()))
        return event

    def controls(self, run_id: str) -> list[ControlEvent]:
        with self._db() as db:
            rows = db.execute("SELECT body FROM controls WHERE run_id=? ORDER BY id", (run_id,)).fetchall()
        return [ControlEvent.model_validate_json(r[0]) for r in rows]

    def save_report(self, run_id: str, report: Report, *, replace: bool = False) -> None:
        self.run(run_id)
        if not replace and self.report(run_id) is not None:
            raise ValueError(f"{run_id} already has a report, and replacing it would lose evidence")
        with self._db() as db:
            db.execute("INSERT OR REPLACE INTO reports VALUES (?,?)", (run_id, report.model_dump_json()))

    def report(self, run_id: str) -> Report | None:
        with self._db() as db:
            row = db.execute("SELECT body FROM reports WHERE run_id=?", (run_id,)).fetchone()
        return Report.model_validate_json(row[0]) if row else None
