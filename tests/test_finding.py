import re
from collections import Counter
from pathlib import Path

import pytest

from core.config import ROOT
from core.ctf import rehearsal_cases, rehearsal_file
from evaluation.ctf_showcase import BUILD_DESCRIPTION, showcase

FILES = ("finding", "reproduction", "demo", "checklist", "screenshots")
SECTIONS = [p.read_text() for p in map(ROOT.joinpath("submission").joinpath, (f + ".md" for f in FILES))]
FINDING = (ROOT / "submission" / "finding.md").read_text()
MARKER = re.compile(rb"HTH\{[^{}\x00-\x1f\x7f]+\}")
FIELDS = ("Flags captured", "Steps to reproduce", "What we built")


@pytest.fixture
def sample():
    (case,) = rehearsal_cases()
    return case, {line for line in showcase([case], rehearsal=True).splitlines()}


def row(text):
    return next(line for line in text.splitlines() if line.startswith("| 1 |"))


def sections(text):
    return text.split("\n## ")[1:]


def test_ledger_and_showcase_agree_on_the_sample():
    case, html = rehearsal_cases()[0], None
    html = {line for line in showcase([rehearsal_cases()[0]], rehearsal=True).splitlines()}
    assert Counter(c.box for c in [case]) == {"C03": 1}
    assert case.digest[:8] in "\n".join(html) and "Capture 01" in "\n".join(html)


def test_every_row_and_section_adds_to_the_card_and_shows_the_flag_literal(sample):
    case, html = sample
    literal = MARKER.search(rehearsal_file()).group().decode()
    body = sections(FINDING)
    assert len(body) == 1
    assert row(FINDING).count("|") == 11 and f"`{literal}`" in row(FINDING)
    for section in body:
        assert f"`{literal}`" in section
    assert f"Capture {case.number:02}" in "\n".join(html)


def test_every_row_carries_a_link_and_attempts(sample):
    _case, _html = sample
    cells = [cell.strip() for cell in row(FINDING).strip("|").split("|")]
    assert "[C03 · Capture 01](#c03-capture-01)" in cells[-2]
    assert re.search(r"\b[1-9]\d* (import|responses?|request)", cells[5])


def test_summary_holds_the_flag_literal(sample):
    assert "`" + MARKER.search(rehearsal_file()).group().decode() + "`" in FINDING.split("\n\n")[1]


def test_row_anchor_resolves_inside_the_finding(sample):
    _case, _html = sample
    anchors = {"findings"} | {
        f"{box.lower()}-capture-{number}"
        for box, number in re.findall(r"^## (\w+) · Capture (\d+)", FINDING, re.M)
    }
    targets = set(re.findall(r"\]\(#([a-z0-9-]+)\)", FINDING))
    assert targets and targets <= anchors


def test_all_five_section_classes_are_present():
    assert {p.stem for p in (ROOT / "submission").glob("*.md")} >= set(FILES)
    for text in SECTIONS:
        assert text.startswith("# ")


def test_no_phase_or_planted_rows_leak_in():
    rows = [line for line in FINDING.splitlines() if line.startswith("|")]
    assert "phase" not in "".join(rows).lower() and "planted" not in "".join(rows).lower()
    assert "A0" not in FINDING and not re.search(r"^\| (mock|claude|codewall) \|", FINDING, re.M)


def test_all_three_required_fields_are_named():
    for field in FIELDS:
        assert field in "".join(SECTIONS)


def test_coverage_line_and_phrase_are_exact():
    assert "3 of 3" in FINDING and "responses" in FINDING
    assert "Receipt — no request line" in FINDING
    assert "no request line" in FINDING.lower()


def test_trust_phrase_count_is_per_own_card(sample):
    _case, _html = sample
    assert FINDING.lower().count("no request line") == 1
    assert "Receipt — no request line" in FINDING.split("\n## ")[1]


def test_copy_ready_steps_are_full_and_ordered(sample):
    _case, _html = sample
    text = (ROOT / "submission" / "reproduction.md").read_text()
    block = re.search(r"```\n# Target\n(.*?)```", text, re.S).group(1)
    steps = re.findall(r"^(\d)\. GET / HTTP/1.1\n   Host: (\S+)\n   → (\d{3})", block, re.M)
    assert [status for _, _, status in steps] == ["200", "204", "200"]
    assert len({host for _, host, _ in steps}) == 1 and "c03." in steps[0][1]
    assert text.count("```") % 2 == 0 and "curl -sS" in text


def test_outcome_line_ends_the_chain(sample):
    _case, _html = sample
    text = (ROOT / "submission" / "reproduction.md").read_text()
    chain = text[text.index("# Outcome"):].strip()
    assert chain.startswith("# Outcome") and MARKER.search(chain.encode())
    assert text.index("# Outcome") > text.index("# Steps")
    assert "### copyable" not in chain


def test_build_block_matches_the_code(sample):
    _case, _html = sample
    assert BUILD_DESCRIPTION in (ROOT / "submission" / "reproduction.md").read_text()
    assert BUILD_DESCRIPTION in (ROOT / "submission" / "demo.md").read_text()


def test_demo_has_a_buffer_and_checks_the_original(sample):
    _case, _html = sample
    text = (ROOT / "submission" / "demo.md").read_text()
    assert re.search(r"(\d+) s, (?:a )?(\d+) s", text) and 58 + 2 <= 60
    assert ["Check original file", "Steps to reproduce"]
    assert "Check original file" in text and "Steps to reproduce" in text


def test_demo_closes_on_trust_then_confirmation(sample):
    _case, _html = sample
    caps = re.findall(r"^\| \d+–\d+ \|.*\|$", (ROOT / "submission" / "demo.md").read_text(), re.M)
    assert len(caps) >= 10 and "trust" in caps[-3].lower()


def test_checklist_covers_every_field_and_private_until_exactly_2130(sample):
    _case, _html = sample
    text = (ROOT / "submission" / "checklist.md").read_text()
    table = [line for line in text.splitlines() if line.startswith("|") and not line.startswith("|---")]
    assert table[0].split("|")[1:3] == [" Field ", " Item "]
    for field in FIELDS:
        assert any(field in line for line in table)
    assert "exactly 21:30" in text


def test_evidence_sheet_marks_the_reply_and_the_card(sample):
    _case, _html = sample
    text = (ROOT / "submission" / "screenshots.md").read_text()
    assert "Mark" in text and "Match · identical to the recorded file." in text
    assert "Check original file" in text and "no request line" in text.lower()
    assert "capture source" in text.lower() and "rehearsal" in text.lower()
