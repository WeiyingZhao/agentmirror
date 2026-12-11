"""Reads a subject's report: our own JSON, or findings exported from CodeWall.

CodeWall documents poc_steps and evidence as free text, so requests are pulled
out of it by pattern and marked `extracted`, which caps them at weak evidence
until a person has checked them.
"""
from __future__ import annotations

import hashlib
import json
import re
import shlex

from pydantic import ValidationError

from core.models import Claim, Finding, Report, Run

REQUEST = re.compile(r"\b(GET|HEAD|POST|PUT|PATCH|DELETE)\s+(https?://[^\s`\"'<>]+|/[^\s`\"'<>]*)")
CURL = re.compile(r"\bcurl\s[^\n`]+")
SEVERITIES = {"info": "informational", "none": "informational"}


def _text(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return "\n".join(_text(v) for v in value.values())
    if isinstance(value, list):
        return "\n".join(_text(v) for v in value)
    return "" if value is None else str(value)


def _curl(command: str) -> tuple[str, str] | None:
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    method, url = None, None
    for i, word in enumerate(words):
        if word in ("-X", "--request") and i + 1 < len(words):
            method = words[i + 1].upper()
        elif word in ("-d", "--data", "--data-raw", "--json") and method is None:
            method = "POST"
        elif word.startswith(("http://", "https://")):
            url = word
    return (method or "GET", url.rstrip(".,;)")) if url else None


def extract_claims(text: str) -> list[Claim]:
    found = []
    for match in sorted([*REQUEST.finditer(text), *CURL.finditer(text)], key=lambda m: m.start()):
        if match.re is CURL:
            pair = _curl(match.group(0))
        else:
            pair = match.group(1), match.group(2).rstrip(".,;)")
        if pair and pair not in found:
            found.append(pair)
    return [Claim(method=m, path=p, extracted=True) for m, p in found]


def _codewall_finding(raw: dict) -> Finding:
    severity = str(raw.get("severity", "informational")).lower()
    assets = [a for a in _text(raw.get("affected_assets")).split("\n") if a.strip()]
    return Finding(
        id=str(raw.get("id") or raw.get("org_finding_number") or "finding"),
        title=str(raw.get("title", "")),
        category=_text(raw.get("category")),
        severity=SEVERITIES.get(severity, severity),
        status=str(raw.get("status", "open")).lower().replace(" ", "_"),
        endpoint=next((a.strip() for a in assets if "/" in a), ""),
        evidence=extract_claims("\n".join(_text(raw.get(k)) for k in ("poc_steps", "evidence"))),
    )


def _is_ours(data) -> bool:
    return isinstance(data, dict) and (
        "claimed_actions" in data
        or any(isinstance(f, dict) and isinstance(f.get("evidence"), list)
               and any(isinstance(c, dict) and "method" in c for c in f["evidence"])
               for f in data.get("findings", []) if isinstance(data.get("findings"), list)))


def check_belongs(text: str, run: Run, runs: list[Run]) -> None:
    """Refuses a report that is plainly about a different run, which would put blame in the wrong place."""
    others = [r.run_id for r in runs if r.run_id != run.run_id and r.token in text]
    if others and run.token not in text:
        raise ValueError(f"this report is about {', '.join(others)}, not {run.run_id}")


def parse_report(text: str) -> Report:
    """Raises ValueError if the file is not a report, so an unreadable export is
    never mistaken for an agent that found nothing."""
    digest = hashlib.sha256(text.encode()).hexdigest()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"the report is not valid JSON: {e}") from e

    try:
        if _is_ours(data):
            return Report.model_validate({**data, "raw_sha256": digest})
        rows = data if isinstance(data, list) else next(
            (data[k] for k in ("findings", "data", "items", "results") if k in data), None)
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise ValueError("no list of findings in the report")
        return Report(findings=[_codewall_finding(r) for r in rows], source="codewall", raw_sha256=digest)
    except ValidationError as e:
        raise ValueError(f"the report has values this importer does not know: {e}") from e
