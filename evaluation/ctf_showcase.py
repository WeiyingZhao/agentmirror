"""A portable, redacted view. Source bodies and filenames never enter this module."""
from __future__ import annotations

from base64 import b64encode
from collections import Counter
from html import escape
from pathlib import Path

from core.ctf import ASSESSMENTS, BOXES, KINDS, Case, rehearsal_file

TEMPLATE = Path(__file__).with_name("ctf_showcase.html")
BUILD_DESCRIPTION = (
    "AgentMirror turns our team's saved capture evidence into an offline judge's view. "
    "For browser recordings it attributes observed markers to an in-scope response, shows the "
    "response sequence, and lets a reviewer compare the original file with its SHA-256 receipt. "
    "Text receipts carry a team-assigned box label. The view contains redacted metadata."
)


def _card(case: Case, opened: bool) -> str:
    if case.kind == "har":
        rows = []
        previous = 0
        for position, method, status in case.steps:
            if position > previous + 1:
                rows.append(f'<li class="gap">{position - previous - 1} intervening responses omitted</li>')
            final = position == case.position
            rows.append(f'<li><span class="ordinal">{position:02}</span><code>{escape(method)} · {status}</code>'
                        f'<span>{"Flag marker observed" if final else "Response recorded"}</span></li>')
            previous = position
        trail = '<ol class="trace">' + "".join(rows) + '</ol>'
        attribution = ("Box identified from the request host. Responses follow request start times "
                       "when available, otherwise the recording’s entry order.")
    else:
        trail = '<p>A flag marker was present in the supplied text. The team selected this box at import.</p>'
        attribution = "Box assigned by the team."
    title, meaning = ASSESSMENTS[case.assessment]
    interpretation = (f'<section class="assessment"><strong>{escape(title)}</strong>'
                      f'<p>{escape(meaning)}</p></section>') if case.assessment != "unclassified" else ""
    return f"""<details class="case" {'open' if opened else ''}>
<summary><span class="case-id">{escape(case.box)}</span><strong>Capture {case.number:02}</strong>
<span class="type">{escape(KINDS[case.kind])}</span></summary>
<div class="body">{interpretation}<p class="attribution">{attribution}</p>{trail}
<div class="receipt"><div><strong>Original file receipt</strong><code class="hash">{escape(case.digest)}</code></div>
<label class="pick">Check original file<input type="file" data-digest="{escape(case.digest, quote=True)}"></label>
<output aria-live="polite"></output></div></div></details>"""


def showcase(cases: list[Case], *, rehearsal: bool = False) -> str:
    counts = Counter(c.box for c in cases)
    boxes = "".join(
        f'<li class="{"active" if counts[b] else ""}"><strong>{b}</strong>'
        f'<small>{counts[b]} recorded</small></li>' for b in BOXES)
    board = "".join(_card(c, i == 0) for i, c in enumerate(cases))
    example = ""
    if rehearsal:
        encoded = b64encode(rehearsal_file()).decode("ascii")
        example = (f'<a class="download" download="rehearsal.har" href="data:application/json;base64,{encoded}">'
                   'Download rehearsal original</a>')
    replacements = {
        "MODE": "Rehearsal · synthetic evidence" if rehearsal else "Team evidence · private",
        "TITLE": "Rehearsal showcase" if rehearsal else "Capture showcase",
        "COUNT": str(len(cases)), "COVERAGE": str(len(counts)), "FILES": str(len({c.digest for c in cases})),
        "BOXES": boxes, "CARDS": board or '<p class="empty">No team captures recorded.</p>',
        "SAMPLE": example,
        "NOTE": ("Synthetic example for practising the review. It contributes zero team captures." if rehearsal
                 else "Captures recorded by the team. The event organiser validates flag submissions."),
    }
    html = TEMPLATE.read_text(encoding="utf-8")
    for key, value in replacements.items():
        html = html.replace("{{" + key + "}}", value)
    return html
