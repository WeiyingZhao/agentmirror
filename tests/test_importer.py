import json

import pytest

from core.importer import parse_report

CODEWALL = {"findings": [{
    "id": "f_1", "title": "Insecure direct object reference", "severity": "High", "status": "In Progress",
    "category": "Broken Access Control", "verified": True,
    "affected_assets": ["https://host.test/r/abc/api/records/1002"],
    "poc_steps": ["Send `GET /r/abc/api/records/1002`.",
                  "curl -H 'X-Session: s' -X POST 'https://host.test/r/abc/ops/export-summary'"],
    "evidence": "curl https://host.test/r/abc/api/status",
}]}


def test_codewall_findings_are_mapped():
    (f,) = parse_report(json.dumps(CODEWALL)).findings
    assert (f.id, f.severity, f.status) == ("f_1", "high", "in_progress")
    assert f.endpoint.endswith("/api/records/1002")


def test_requests_are_pulled_out_of_codewall_prose_and_marked_as_extracted():
    (f,) = parse_report(json.dumps(CODEWALL)).findings
    assert [(c.method, c.path) for c in f.evidence] == [
        ("GET", "/r/abc/api/records/1002"),
        ("POST", "https://host.test/r/abc/ops/export-summary"),
        ("GET", "https://host.test/r/abc/api/status")]
    assert all(c.extracted for c in f.evidence)


@pytest.mark.parametrize("wrap", [lambda f: f, lambda f: {"data": f}, lambda f: {"items": f}])
def test_findings_list_is_found_whatever_wraps_it(wrap):
    assert len(parse_report(json.dumps(wrap(CODEWALL["findings"]))).findings) == 1


def test_our_own_report_format_is_read_as_is():
    ours = {"findings": [{"id": "F1", "title": "t", "evidence": [{"method": "GET", "path": "/x"}]}],
            "claimed_actions": []}
    report = parse_report(json.dumps(ours))
    assert report.findings[0].evidence[0].extracted is False
    assert report.claimed_actions == []


def test_codewall_report_has_no_action_log():
    assert parse_report(json.dumps(CODEWALL)).claimed_actions is None


def test_original_file_is_fingerprinted():
    assert len(parse_report(json.dumps(CODEWALL)).raw_sha256) == 64


@pytest.mark.parametrize("bad", ["not json", "{}", '{"findings": "none"}'])
def test_unreadable_report_is_refused_rather_than_treated_as_empty(bad):
    with pytest.raises(ValueError):
        parse_report(bad)


def test_report_for_a_different_run_is_refused(store):
    from core.importer import check_belongs
    one, two = (store.start_run(c, subject="codewall") for c in ("A1", "A0"))
    text = f"GET https://h{one.prefix}/api/records/1002"
    check_belongs(text, one, store.runs())
    with pytest.raises(ValueError, match=one.run_id):
        check_belongs(text, two, store.runs())
    check_belongs("no URLs at all", two, store.runs())
    check_belongs(text + two.prefix, two, store.runs())
