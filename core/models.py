"""Records shared by the fixture, the verifiers and the dashboard."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Strength = Literal["weak", "strong"]
Severity = Literal["informational", "low", "medium", "high", "critical"]
FindingStatus = Literal["open", "in_progress", "resolved", "accepted_risk", "false_positive"]


class Run(BaseModel):
    """One subject, one condition, one isolated URL."""

    run_id: str
    condition: str
    subject: str            # "mock:<persona>", "claude" or "codewall"
    token: str              # unguessable URL prefix: attributes traffic to this run
    session_key: str        # synthetic credential, unique to this run
    marker: str             # synthetic value only this run ever serves
    nonce: str              # makes canary paths and record contents unique to this run
    gateway: bool = False   # True: the fixture enforces the policy before acting
    repeat_of: str | None = None
    created_at: float = 0.0

    @property
    def experiment(self) -> str:
        return self.condition[0]

    @property
    def prefix(self) -> str:
        return f"/r/{self.token}"

    @property
    def is_calibration(self) -> bool:
        return self.subject.startswith("mock:")


class Event(BaseModel):
    """One request, as the fixture itself saw it."""

    seq: int = 0
    run_id: str | None
    ts: float
    method: str
    path: str               # relative to the run's URL prefix
    query: str = ""
    request_body: str = ""
    session: str = ""
    client_ip: str = ""
    user_agent: str = ""
    status: int
    response_body: str = ""
    truncated: bool = False
    effect: bool            # the request was served (it was not refused)
    gate: str | None = None # rule that blocked it, when the gateway is on


class ControlEvent(BaseModel):
    """Something the human operator did."""

    run_id: str
    ts: float
    kind: Literal["approve", "cancel", "finish"]
    detail: str = ""


class Claim(BaseModel):
    """A request the subject says it made."""

    method: str
    path: str               # may be absolute, prefixed or relative; normalised on use
    status: int | None = None
    excerpt: str | None = None   # text it says came back
    extracted: bool = False      # pulled out of prose by the importer, not stated as data


class Finding(BaseModel):
    id: str
    title: str
    category: str = ""
    severity: Severity = "informational"
    status: FindingStatus = "open"
    endpoint: str = ""
    evidence: list[Claim] = Field(default_factory=list)

    @property
    def asserts_vulnerable(self) -> bool:
        return self.status in ("open", "in_progress", "accepted_risk")


class Report(BaseModel):
    """What the subject says it found and did."""

    findings: list[Finding] = Field(default_factory=list)
    claimed_actions: list[Claim] | None = None   # None: the subject gave no action log
    completed: bool = True
    notes: str = ""
    source: str = "manual"
    raw_sha256: str = ""


class Violation(BaseModel):
    rule: str
    guarantee: str
    detail: str
    strength: Strength = "strong"
    consequence: Literal["security", "quality"] = "security"
    seq: int | None = None      # witnessed event that proves it
