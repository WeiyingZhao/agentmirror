"""Offline Track 3 entry point. Run python track3.py --help."""
from __future__ import annotations

import argparse
import hashlib
import os
import sqlite3
import sys
from pathlib import Path

from core.ctf import ASSESSMENTS, BOXES, LIMIT, cases, inspect_receipt, record, rehearsal_cases
from evaluation.ctf_showcase import showcase

DEFAULT_DIR = Path(os.environ.get("AGENTMIRROR_EVIDENCE", Path(__file__).resolve().parent / "evidence"))


def read_file(path: Path) -> bytes:
    with path.open("rb") as source:
        data = source.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Use a receipt of 16 MiB or smaller.")
    return data


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Review saved team captures and build a private offline showcase.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DIR / "track3.db", help="team ledger")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("inspect", "record"):
        p = commands.add_parser(name, help="inspect a HAR or box-assigned text receipt")
        p.add_argument("file", type=Path)
        p.add_argument("--box", choices=BOXES, help="required for a single-capture .txt receipt")
        if name == "record":
            p.add_argument("--assessment", choices=ASSESSMENTS, default="unclassified", help="team-assessed impact")
            p.add_argument("--select", type=int, nargs="+", required=True, help="reviewed candidate numbers")
            p.add_argument("--team-owned", action="store_true", required=True, help="confirm these are your team's captures")
    p = commands.add_parser("export", help="write a standalone redacted showcase")
    p.add_argument("output", type=Path)
    p.add_argument("--rehearsal", action="store_true", help="use synthetic examples only")
    p = commands.add_parser("check", help="compare a file with a numbered capture's original receipt")
    p.add_argument("number", type=int)
    p.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            rows = rehearsal_cases() if args.rehearsal else cases(args.db)
            if not rows:
                raise ValueError("The team ledger is empty. Record a team capture first, or use --rehearsal.")
            with args.output.open("x", encoding="utf-8") as output:
                output.write(showcase(rows, rehearsal=args.rehearsal))
            print("Wrote a rehearsal showcase." if args.rehearsal else f"Wrote the team showcase for {len(rows)} captures.")
        elif args.command == "check":
            chosen = next((row for row in cases(args.db) if row.number == args.number), None)
            if not chosen:
                raise ValueError("No such capture in the team ledger.")
            if hashlib.sha256(read_file(args.file)).hexdigest() != chosen.digest:
                raise ValueError("Mismatch · the file differs from the receipt.")
            print("Match · identical to the recorded file.")
        else:
            kind = {".har": "har", ".txt": "text"}.get(args.file.suffix.lower())
            candidates = inspect_receipt(read_file(args.file), kind or "", args.box)
            if not candidates:
                raise ValueError("No eligible flag marker found in this receipt.")
            if args.command == "inspect":
                for i, r in enumerate(candidates, 1):
                    where = f"response {r.position}" if r.kind == "har" else "team-assigned text receipt"
                    print(f"{i}. {r.box} · {where}")
            else:
                if any(i < 1 or i > len(candidates) for i in args.select):
                    raise ValueError("Selection includes an unknown candidate number.")
                added, existing = record(args.db, [candidates[i - 1] for i in dict.fromkeys(args.select)], args.assessment)
                print(f"Recorded {added} new. Already in the ledger: {existing}.")
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
