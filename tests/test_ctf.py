import base64
import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

import pytest
from streamlit.testing.v1 import AppTest

import track3
from core.config import ROOT
from core.ctf import LIMIT, cases, inspect_receipt, record, rehearsal_cases, rehearsal_file
from evaluation.ctf_showcase import showcase


def response(host="c01.ctf.attackfactory.com", *, text="", status=200, method="GET", encoding=None, time=None):
    return {"startedDateTime": time,
            "request": {"url": f"https://{host}/private-path?secret=private-query", "method": method,
                        "headers": [{"name": "X-Private", "value": "HTH{header-only}"}]},
            "response": {"status": status, "content": {"text": text, "encoding": encoding}}}


def har(*entries):
    return json.dumps({"log": {"entries": entries}}).encode()


def receipt(value=b"HTH{fixture-one}", box="C01"):
    return inspect_receipt(value, "text", box)[0]


def test_scope_body_only_and_chronological_attribution():
    data = har(response(text=base64.b64encode(b"secret HTH{fixture-one}").decode(), encoding="base64",
                        time="2026-12-11T18:01:00Z"),
               response(time="2026-12-11T18:00:00Z"),
               response("c01.ctf.attackfactory.com.invalid", text="HTH{foreign}"),
               response("example.invalid@c01.ctf.attackfactory.com", text="HTH{userinfo}"),
               response("c01.ctf.attackfactory.com:bad", text="HTH{port}"),
               response("c11.ctf.attackfactory.com", text="HTH{outside}"))
    (result,) = inspect_receipt(data, "har")
    assert result.box == "C01" and result.marker == b"HTH{fixture-one}"
    assert result.steps == ((1, "GET", 200), (2, "GET", 200))
    assert result.digest == sha256(data).hexdigest()
    assert b"fixture-one" not in repr(result).encode()


def test_responses_grouped_by_box_and_capture_with_bounded_trail():
    data = har(*[response(status=204) for _ in range(8)],
               response("C10.CTF.ATTACKFACTORY.COM:8443", text="HTH{ten}"),
               response(text="HTH{one} HTH{two} HTH{one}", method="unsafe method"),
               response(text="HTH{two}"))
    rows = inspect_receipt(data, "har")
    assert [(r.box, r.position) for r in rows] == [("C01", 9), ("C01", 9), ("C10", 1)]
    assert [s[0] for s in rows[0].steps] == [1, 2, 6, 7, 8, 9]
    assert rows[0].steps[-1][1] == "OTHER"


def test_unsupported_or_missing_evidence_is_not_counted():
    assert not inspect_receipt(har(None, {}, response(text="%%%!", encoding="base64"),
                                   response(text="HTH{...}"), response(text="HTH{REDACTED}")), "har")
    with pytest.raises(ValueError, match="entries"):
        inspect_receipt(b'{"log": []}', "har")
    with pytest.raises(ValueError, match="16 MiB"):
        inspect_receipt(b"x" * (LIMIT + 1), "har")
    assert receipt(b"HTH{fixture with spaces}").marker == b"HTH{fixture with spaces}"
    with pytest.raises(ValueError, match="multiple"):
        inspect_receipt(b"HTH{one} HTH{two}", "text", "C01")
    with pytest.raises(ValueError, match="box"):
        inspect_receipt(b"HTH{one}", "text", "C99")


def test_rehearsal_never_enters_team_ledger(tmp_path):
    path = tmp_path / "team.db"
    assert not inspect_receipt(rehearsal_file(), "har")
    staged = inspect_receipt(rehearsal_file(), "har", rehearsal=True)
    with pytest.raises(ValueError, match="Rehearsal"):
        record(path, staged)
    assert not path.exists()
    assert not cases(path)
    assert "Rehearsal · synthetic evidence" in showcase(rehearsal_cases(), rehearsal=True)


def test_record_is_atomic_idempotent_and_secret_free(tmp_path):
    path = tmp_path / "team.db"
    data = har(response(text="hidden-body HTH{fixture-one}"))
    rows = inspect_receipt(data, "har")
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(lambda _: record(path, rows, "access"), range(3)))
    assert sorted(results) == [(0, 1), (0, 1), (1, 0)]
    assert record(path, [receipt()]) == (0, 1)
    with pytest.raises(ValueError, match="two boxes"):
        record(path, [receipt(b"HTH{second}"), receipt(box="C02")])
    (case,) = cases(path)
    assert case.number == 1 and case.kind == "har" and case.assessment == "access"
    html = showcase([case])
    assert b"HTH{" not in path.read_bytes()
    for private in ("private-path", "private-query", "hidden-body", "X-Private", "header-only"):
        assert private.encode() not in path.read_bytes()
        assert private not in html
    assert "HTH{fixture-one}" not in html and "HTH{…}" in html
    assert "Access control" in html and "response 1" in html and case.digest in html
    assert "rehearsal.har" not in html


def test_cli_lifecycle_and_explicit_export(tmp_path, capsys):
    path = str(tmp_path / "team.db")
    original = tmp_path / "original.txt"
    original.write_bytes(b"HTH{receipt-only}")
    out = tmp_path / "team.html"

    def run(*args):
        code = track3.main(["--db", path, *map(str, args)])
        captured = capsys.readouterr()
        assert "receipt-only" not in captured.out + captured.err
        return code

    assert run("export", out) == 1 and not out.exists()
    assert run("inspect", original, "--box", "C02") == 0
    assert run("record", original, "--box", "C02", "--select", "2", "--team-owned") == 1
    assert run("record", original, "--box", "C02", "--select", "1", "--team-owned") == 0
    assert run("check", "1", original) == 0
    assert run("export", out) == 0 and "Team-assigned text receipt" in out.read_text()
    assert run("export", out) == 1  # never clobber an existing file
    original.write_bytes(original.read_bytes() + b"\n")
    assert run("check", "1", original) == 1


def test_dashboard_records_and_checks_through_normal_entry(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTMIRROR_EVIDENCE", str(tmp_path))
    app = AppTest.from_file(str(ROOT / "dashboard.py")).run()
    assert "No flags on this box yet" in app.get("iframe")[0].proto.srcdoc
    app.radio(key="ctf_mode").set_value("Rehearsal").run()
    assert "Rehearsal · synthetic evidence" in app.get("iframe")[0].proto.srcdoc
    assert not (tmp_path / "track3.db").exists()
    app.radio(key="ctf_mode").set_value("Team ledger").run()
    data = har(response(text="confidential words HTH{ui-fixture}"))
    app.file_uploader(key="ctf_import_0").upload("private-names.har", data, "application/json").run()
    assert app.button[0].disabled
    app.multiselect[0].set_value([0])
    app.checkbox[0].check().run()
    app.button[0].click().run()
    assert not app.exception
    report = app.get("iframe")[0].proto.srcdoc
    assert "response 1" in report and "ui-fixture" not in report and "private-names" not in report
    assert app.download_button[0].label == "Download offline showcase"
    check = "ctf_check_False_1"
    app.file_uploader(key=check).set_value(("original.har", data, "application/json")).run()
    assert any("Match · identical" in s.value for s in app.success)
    app.file_uploader(key=check).set_value(("edited.har", data + b" ", "application/json")).run()
    assert any("Mismatch" in s.value for s in app.warning)


def test_review_can_withdraw_and_restore_without_losing_receipt(tmp_path):
    from core.ctf import revise

    path = tmp_path / "ledger.db"
    row = receipt()
    record(path, [row])
    revise(path, 1, "disclosure", False)
    assert not cases(path)
    assert record(path, [row]) == (0, 1)
    (saved,) = cases(path, include_withdrawn=True)
    assert not saved.included and saved.digest == row.digest and saved.assessment == "disclosure"
    revise(path, 1, "identity", True)
    assert cases(path)[0].assessment == "identity"
