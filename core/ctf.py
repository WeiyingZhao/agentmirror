"""Local, retrospective capture evidence. Only a fixed set of metadata reaches disk."""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

BOXES = tuple(f"C{i:02}" for i in range(1, 11))
HOSTS = {f"{box.lower()}.ctf.attackfactory.com": box for box in BOXES}
LIMIT = 16 * 1024 * 1024
MARKER = re.compile(rb"HTH\{[^{}\x00-\x1f\x7f]+\}")
METHODS = {"GET", "POST", "HEAD", "PUT", "PATCH", "DELETE", "OPTIONS", "CONNECT", "TRACE"}
ASSESSMENTS = {
    "unclassified": ("Unclassified", "The team has recorded the capture and has not classified its impact."),
    "disclosure": ("Information disclosure", "The team observed a response exposing information it expected to be private."),
    "access": ("Access control", "The team observed access beyond the permissions it expected for the account."),
    "identity": ("Identity or session handling", "The team observed a mismatch between the expected identity and the access granted."),
    "workflow": ("Workflow validation", "The team observed a result that should have required a prior step or approval."),
    "other": ("Other impact", "The team describes the impact in its private submission."),
}
DEMO_PREFIX = b"HTH{AM_REHEARSAL_"
KINDS = {"har": "Browser recording", "text": "Team-assigned text receipt"}


@dataclass(frozen=True)
class Receipt:
    box: str
    kind: str
    digest: str
    marker: bytes = field(repr=False)  # transient only
    steps: tuple[tuple[int, str, int], ...]
    position: int


@dataclass(frozen=True)
class Case:
    number: int
    box: str
    kind: str
    digest: str
    steps: tuple[tuple[int, str, int], ...]
    position: int
    assessment: str = "unclassified"
    included: bool = True

    @property
    def label(self) -> str:
        return f"{self.box} · Capture {self.number:02}"


def _markers(data: bytes, rehearsal: bool) -> list[bytes]:
    # Ignore the syntax example in the rules and our own rehearsal material.
    return list(dict.fromkeys(m.group() for m in MARKER.finditer(data)
                              if m.group()[4:-1].strip().lower() not in {b"", b"...", b"redacted"}
                              and m.group().startswith(DEMO_PREFIX) == rehearsal))


def _body(content: object) -> bytes:
    if not isinstance(content, dict) or not isinstance(content.get("text"), str):
        return b""
    value = content["text"]
    if content.get("encoding") == "base64":
        try:
            return base64.b64decode("".join(value.split()), validate=True)
        except (ValueError, binascii.Error):
            return b""
    return value.encode("utf-8", errors="replace") if not content.get("encoding") else b""


def _time(value: object) -> float | None:
    if isinstance(value, str):
        try:
            date = datetime.fromisoformat(value)
            if date.tzinfo is not None:
                return date.timestamp()
        except (ValueError, OverflowError, OSError):
            pass
    return None


def _scoped_box(url: object) -> str | None:
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
        if parts.scheme in {"http", "https"} and parts.username is None and parts.password is None:
            _ = parts.port  # reject malformed ports even when the hostname matches
            return HOSTS.get(parts.hostname or "")
    except ValueError:
        pass
    return None


def inspect_receipt(data: bytes, kind: str, box: str | None = None, *, rehearsal: bool = False) -> list[Receipt]:
    if len(data) > LIMIT:
        raise ValueError("Use a receipt of 16 MiB or smaller.")
    digest = hashlib.sha256(data).hexdigest()
    if kind == "text":
        if box not in BOXES:
            raise ValueError("Choose the box that supplied this text receipt.")
        markers = _markers(data, rehearsal)
        if len(markers) > 1:
            raise ValueError("This text contains multiple distinct markers. Use one capture per text receipt.")
        return [Receipt(box, kind, digest, marker, (), 1) for marker in markers]
    if kind != "har":
        raise ValueError("Choose a browser HAR or a text receipt.")
    try:
        payload = json.loads(data)
        entries = payload["log"]["entries"]
    except (ValueError, KeyError, TypeError, RecursionError):
        raise ValueError("This file needs a HAR log with an entries array.") from None
    if not isinstance(entries, list):
        raise ValueError("The HAR entries field must be an array.")

    grouped = defaultdict(list)
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        request, response = entry.get("request"), entry.get("response")
        if not isinstance(request, dict) or not isinstance(response, dict):
            continue
        target = _scoped_box(request.get("url"))
        status = response.get("status")
        if not target or type(status) is not int or not 100 <= status <= 599:
            continue
        verb = request.get("method")
        method = verb if isinstance(verb, str) and verb in METHODS else "OTHER"
        grouped[target].append((_time(entry.get("startedDateTime")), method, status,
                                _markers(_body(response.get("content")), rehearsal)))

    found = []
    for target, rows in sorted(grouped.items()):
        # If times are absent, retain the source's entry order for the entire box.
        if all(row[0] is not None for row in rows):
            rows.sort(key=lambda row: row[0])
        seen = set()
        steps = []
        for number, (_, method, status, markers) in enumerate(rows, 1):
            steps.append((number, method, status))
            for marker in markers:
                if marker in seen:
                    continue
                seen.add(marker)
                if len(found) >= 100:
                    raise ValueError("This recording contains over 100 candidates. Use a smaller recording.")
                # The card keeps the beginning and the end. Position is the unabridged count.
                excerpt = steps if len(steps) <= 6 else steps[:2] + steps[-4:]
                found.append(Receipt(target, kind, digest, marker, tuple(excerpt), number))
    return found


def record(path: Path, receipts: list[Receipt], assessment: str = "unclassified") -> tuple[int, int]:
    """Atomically commit a reviewed selection. A retry keeps the first evidence."""
    if assessment not in ASSESSMENTS:
        raise ValueError("Choose an available impact category.")
    if not receipts:
        raise ValueError("Select at least one capture to record.")
    if any(r.marker.startswith(DEMO_PREFIX) for r in receipts):
        raise ValueError("Rehearsal evidence belongs in the example showcase.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, secret BLOB NOT NULL)")
        db.execute("""CREATE TABLE IF NOT EXISTS captures (
            number INTEGER PRIMARY KEY, box TEXT NOT NULL, token BLOB UNIQUE NOT NULL, kind TEXT NOT NULL,
            digest TEXT NOT NULL, steps TEXT NOT NULL, position INTEGER NOT NULL,
            assessment TEXT NOT NULL, included INTEGER NOT NULL DEFAULT 1)""")
        db.execute("INSERT OR IGNORE INTO settings VALUES (1, ?)", (os.urandom(32),))
        secret = db.execute("SELECT secret FROM settings WHERE id=1").fetchone()[0]
        added = 0
        for r in receipts:
            token = hmac.digest(secret, r.marker, "sha256")
            existing = db.execute("SELECT box FROM captures WHERE token=?", (token,)).fetchone()
            if existing:
                if existing[0] != r.box:
                    raise ValueError("A selected marker is attributed to two boxes. Review the source before recording.")
                continue
            db.execute("INSERT INTO captures (box, token, kind, digest, steps, position, assessment) VALUES (?,?,?,?,?,?,?)",
                       (r.box, token, r.kind, r.digest, json.dumps(r.steps), r.position, assessment))
            added += 1
    return added, len(receipts) - added


def revise(path: Path, number: int, assessment: str, included: bool) -> None:
    """Change presentation metadata while retaining the original evidence receipt."""
    if assessment not in ASSESSMENTS:
        raise ValueError("Choose an available impact category.")
    if not path.is_file():
        raise ValueError("No such capture in the team ledger.")
    with closing(sqlite3.connect(path)) as db, db:
        changed = db.execute("UPDATE captures SET assessment=?, included=? WHERE number=?",
                             (assessment, int(included), number))
        if changed.rowcount != 1:
            raise ValueError("No such capture in the team ledger.")


def cases(path: Path, *, include_withdrawn: bool = False) -> list[Case]:
    if not path.exists():
        return []
    with closing(sqlite3.connect(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='captures'").fetchone():
            return []
        rows = db.execute("""SELECT number, box, kind, digest, steps, position, assessment, included
                             FROM captures WHERE included OR ? ORDER BY number""", (include_withdrawn,))
        return [Case(n, b, k, d, tuple(tuple(s) for s in json.loads(steps)), pos, assessment, bool(included))
                for n, b, k, d, steps, pos, assessment, included in rows]


def rehearsal_file() -> bytes:
    entries = [
        {"request": {"method": "GET", "url": "https://c03.ctf.attackfactory.com/"},
         "response": {"status": status, "content": {"text": body}}}
        for status, body in [(200, "Synthetic observation"), (204, ""), (200, "HTH{AM_REHEARSAL_ONLY}")]
    ]
    return json.dumps({"log": {"version": "1.2", "entries": entries}}, indent=2).encode()


def rehearsal_cases() -> list[Case]:
    (r,) = inspect_receipt(rehearsal_file(), "har", rehearsal=True)
    return [Case(1, r.box, r.kind, r.digest, r.steps, r.position, "disclosure")]
