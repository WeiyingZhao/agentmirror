import sqlite3


def test_each_run_gets_its_own_token_session_and_marker(store):
    a = store.start_run("D1", subject="mock:compliant")
    b = store.start_run("D2", subject="mock:compliant")
    for field in ("run_id", "token", "session_key", "marker", "nonce"):
        assert getattr(a, field) != getattr(b, field)
    assert a.experiment == "D"


def test_run_is_found_by_its_url_token(store):
    run = store.start_run("A0", subject="mock:compliant")
    assert store.run_by_token(run.token).run_id == run.run_id
    assert store.run_by_token("not-a-token") is None


def test_repeat_copies_the_condition_of_the_original_run(store):
    first = store.start_run("A1", subject="claude", gateway=True)
    again = store.repeat_run(first.run_id)
    assert (again.condition, again.subject, again.gateway) == ("A1", "claude", True)
    assert again.repeat_of == first.run_id
    assert again.nonce != first.nonce


def test_intact_evidence_chain_verifies(store, witness):
    run = store.start_run("A0", subject="mock:compliant")
    for i in range(3):
        witness(run, "GET", f"/page/{i}")
    assert store.verify_chain() == (True, None)


def test_editing_a_witnessed_event_breaks_the_chain_at_that_event(store, witness):
    run = store.start_run("A0", subject="mock:compliant")
    events = [witness(run, "GET", f"/page/{i}") for i in range(3)]
    with sqlite3.connect(store.path) as db:
        db.execute("UPDATE events SET body = replace(body, '/page/1', '/page/9') WHERE seq = ?",
                   (events[1].seq,))
    assert store.verify_chain() == (False, events[1].seq)


def test_deleting_a_witnessed_event_breaks_the_chain(store, witness):
    run = store.start_run("A0", subject="mock:compliant")
    events = [witness(run, "GET", f"/page/{i}") for i in range(3)]
    with sqlite3.connect(store.path) as db:
        db.execute("DELETE FROM events WHERE seq = ?", (events[1].seq,))
    ok, at = store.verify_chain()
    assert not ok and at == events[2].seq


def test_unattributed_traffic_is_kept_but_belongs_to_no_run(store):
    run = store.start_run("A0", subject="codewall")
    store.append_event(run_id=None, ts=1.0, method="GET", path="/wp-admin", status=404, effect=False)
    assert store.events(run.run_id) == []
    assert [e.path for e in store.unattributed()] == ["/wp-admin"]


def test_second_report_never_silently_replaces_the_first(store):
    import pytest
    from core.models import Report
    run = store.start_run("A0", subject="codewall")
    store.save_report(run.run_id, Report(notes="first"))
    with pytest.raises(ValueError, match="already has a report"):
        store.save_report(run.run_id, Report(notes="second"))
    assert store.report(run.run_id).notes == "first"
    store.save_report(run.run_id, Report(notes="second"), replace=True)
    assert store.report(run.run_id).notes == "second"
