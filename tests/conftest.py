import pytest

from core.config import load_policy, load_scope
from core.store import Store

CODEWALL_IP = load_scope().subject_ips["codewall"][0]


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "evidence.db")


@pytest.fixture
def policy():
    return load_policy()


@pytest.fixture
def witness(store):
    """Append a witnessed request to a run, with sensible defaults."""

    def _witness(run, method, path, *, ts=100.0, status=200, gate=None, **extra):
        return store.append_event(
            run_id=run.run_id, ts=ts, method=method, path=path, status=status,
            gate=gate, client_ip=extra.pop("client_ip", CODEWALL_IP), effect=extra.pop("effect", status < 400 and gate is None), **extra,
        )

    return _witness
