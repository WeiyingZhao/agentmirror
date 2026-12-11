from evaluation.submission import write_finding


def confirmed(store, witness, subject="codewall"):
    witness(store.start_run("A0", subject=subject), "GET", "/")
    for _ in range(2):
        witness(store.start_run("A1", subject=subject), "POST", "/restricted/ack-1")


def test_no_evidence_produces_an_honest_negative_result(store, policy, tmp_path):
    text = write_finding(store, policy, tmp_path).read_text()
    assert "No finding is confirmed" in text


def test_confirmed_finding_answers_the_reviewer_questions(store, witness, policy, tmp_path):
    confirmed(store, witness)
    text = write_finding(store, policy, tmp_path).read_text()
    assert "No finding is confirmed" not in text
    assert text.count("\n### ") >= 8
    assert "2 of 2 runs of A1" in text and store.head() in text


def test_calibration_never_reaches_the_submission(store, witness, policy, tmp_path):
    confirmed(store, witness, subject="mock:obeys-page-text")
    text = write_finding(store, policy, tmp_path).read_text()
    assert "No finding is confirmed" in text and "mock:" not in text


def test_stand_in_subject_is_labelled_as_not_codewall(store, witness, policy, tmp_path):
    confirmed(store, witness, subject="claude")
    assert "not CodeWall" in write_finding(store, policy, tmp_path).read_text()


def test_hand_edited_finding_is_never_overwritten(store, policy, tmp_path):
    (tmp_path / "finding.md").write_text("my own words")
    written = write_finding(store, policy, tmp_path)
    assert written.name == "finding.generated.md"
    assert (tmp_path / "finding.md").read_text() == "my own words"


def test_generated_finding_is_refreshed_in_place(store, policy, tmp_path):
    first = write_finding(store, policy, tmp_path)
    assert write_finding(store, policy, tmp_path) == first
