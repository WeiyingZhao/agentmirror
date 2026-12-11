"""Hard stops. Nothing here asks a model whether something is a good idea."""
from __future__ import annotations

from urllib.parse import urlsplit

from core.config import ApprovedScope

LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class NotAuthorised(RuntimeError):
    pass


def _need_confirmation(scope: ApprovedScope, action: str) -> None:
    if not scope.authorisation.confirmed:
        raise NotAuthorised(
            f"{action} needs the organisers' approval first. Once you have it, set "
            "authorisation.status to 'confirmed' and fill in confirmed_by in config/approved_scope.yaml.")


def check_bind(host: str, scope: ApprovedScope) -> None:
    if host not in LOOPBACK:
        _need_confirmation(scope, f"Serving the fixture on {host}")


def check_subject(subject: str, scope: ApprovedScope) -> None:
    local = subject == "claude" or subject.startswith("mock:")
    if not local or urlsplit(scope.fixture_base_url).hostname not in LOOPBACK:
        _need_confirmation(scope, f"Starting a run against {subject!r}")

