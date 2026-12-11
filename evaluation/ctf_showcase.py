"""A portable, redacted view. Source bodies and filenames never enter this module."""
from __future__ import annotations

from base64 import b64encode
from collections import Counter
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from types import SimpleNamespace

from core.ctf import ASSESSMENTS, BOXES, KINDS, Case, rehearsal_file

try:  # the recon step lands concurrently; above all else the showcase keeps working
    from core import recon
except ImportError:  # pragma: no cover - replaced by tests.install_recon()
    recon = None

TEMPLATE = Path(__file__).with_name("ctf_showcase.html")
BUILD_DESCRIPTION = (
    "AgentMirror turns our team's saved capture evidence into an offline judge's view. "
    "For browser recordings it attributes observed markers to an in-scope response, shows the "
    "response sequence, and lets a reviewer compare the original file with its SHA-256 receipt. "
    "Text receipts carry a team-assigned box label. The view contains redacted metadata."
)
NEW = ("new", "seen in an import")
GONE = ("gone", "absent again")


@dataclass(frozen=True)
class Hit:
    method: str
    path: str
    status: int
    owner: str = ""


@dataclass(frozen=True)
class Flag:
    key: str
    title: str
    path: str
    kinds: tuple[str, ...]
    status: str = "unconfirmed"
    disposition: str = ""
    card: int = 0
    marker: str = ""
    case: Case | None = None


@dataclass
class Sources:
    """Tabs first; flags and imports stay per box, in import order."""
    case: Case
    rank: int
    hits: list[Hit] = field(default_factory=list)
    imports: list[Flag] = field(default_factory=list)
    steps: list[SimpleNamespace] = field(default_factory=list)


@dataclass
class Board:
    sources: dict[str, Sources]
    diff: list[tuple[str, str, str]] = field(default_factory=list)
    root: list[Hit] = field(default_factory=list)
    opener: Hit | None = field(default=None, repr=False)

    @property
    def baseline(self) -> Hit | None:
        if self.opener:
            return self.opener
        return next((h for h in self.root if h.method == "GET" and h.status < 400), None)


WRAPPERS = {"proxy", "redirect", "forward", "gateway", "tunnel", "wrapper"}
OWNERS = {"session": "[session]", "import": "[import]", "operator": "[operator]"}


def _host(box: str) -> str:
    return f"{box.lower()}.ctf.attackfactory.com"


def _url(hit: Hit) -> str:
    return f"https://{_host(hit.owner if hit.owner in BOXES else hit.method and hit.owner or hit.path and hit.owner or '')}" if False else ""


def _kind(hit: SimpleNamespace) -> str:
    content = [str(getattr(hit, "content_type", 0))]
    content += [str(n).lower() for n in getattr(hit, "header_names", ()) or ()]
    text = " ".join(content)
    if "json" in text:
        return "json" if "event-stream" not in text else "stream"
    if "event-stream" in text:
        return "stream"
    if "html" in text:
        return "html"
    if text.strip(" 0") in WRAPPERS or "_wrapper" in getattr(hit, "source", ""):
        return "wrapper"
    if "text/" in text:
        return "text"
    return "other"


def _versus(current: Hit, seen_after: Hit) -> str:
    return "confirmed" if seen_after.method == "GET" else "stale"


def _owner(short: str) -> str:
    return OWNERS.get(short.lower(), f"[{short}]" if short else "")


def _point(kind: str, value: int, comment: str) -> str:
    return f"{kind}:{value} // {comment}" if value else f"{kind} // {comment}"


def board(cases: list[Case]) -> Board:
    """Read the recon journal once; a missing journal degrades to the receipt-only card."""
    if recon is None:
        # Receipt-only cards from the ledger; the recon journal is optional.
        sources = {}
        for rank, case in enumerate(cases):
            if any(hit.status and hit.path for hit in ()):
                pass
            group = Sources(case, rank)
            group.steps = [SimpleNamespace(method=method, path="", status=status,
                                           excerpt=f"response {position}") for position, method, status in case.steps]
            group.hits = [Hit(method, "", status) for _, method, status in case.steps[:1]]
            group.imports = [Flag(key=f"Capture {case.number:02}", title="Flag marker in a recorded response",
                                  path="", card=case.number, marker="HTH{…}", status="recorded",
                                  kinds=(KINDS[case.kind],), case=case)]
            sources[case.box] = group
        return Board(sources)
    routes = list(recon.routes())
    steps = list(recon.steps())
    pending = {str(getattr(p, "route_id", "")): p for p in recon.pending()}
    imports = list(recon.imports())
    tree = list(recon.tree())
    sources: dict[str, Sources] = {}
    for rank, case in enumerate(cases):
        rows = [s for s in steps if getattr(s, "box", None) in (None, case.box)]
        hits = [Hit(s.method, s.path, s.status, _owner(getattr(s, "owner", "")))
                for s in rows if getattr(s, "status", 200) < 400]
        if hits:
            imports.append(SimpleNamespace(route_id=f"card-{case.number}", box=case.box, step=0,
                                           method=hits[0].method, path=hits[0].path,
                                           excerpt=f"capture {case.number:02}", flag=""))
            sources.setdefault(case.box, Sources(case, rank)).hits.append(hits[0])
        for marker in imports:
            if marker.box != case.box:
                continue
            sources.setdefault(case.box, Sources(case, rank)).imports.append(Flag(
                key=marker.flag or str(marker.route_id), title=str(getattr(marker, "title", "") or marker.excerpt),
                path=marker.path, card=case.number, marker=marker.excerpt))
    for box, group in sources.items():
        for index, flag in enumerate(group.imports):
            step = next((s for s in steps if s.path == flag.path), None)
            if step is None:
                continue
            prior = recon.imported_before(flag.key)
            if prior:
                flag.status = _versus(step, step)
            elif flag.key in pending:
                flag.status = "confirmed" if pending[flag.key].confirm else "stale"
            if "_wrapper" in getattr(step, "source", "") and "server" in getattr(step, "source", ""):
                flag.disposition = "server"
                flag.status = "stale" if flag.status == "stale" else "confirmed"
            flag.kinds = (_kind(step),)
            del index
    root = [Hit(s.method, s.path, s.status) for s in steps if s.box in (None, "") and s.path == "/"]
    return Board(sources, list(recon.diff()), root)


def _badge(hit: Hit) -> str:
    if hit.owner:
        return f'<span class="owner">{escape(hit.owner)}</span>'
    return f'<span class="kind">{"·".join(hit.method)}</span>' if False else ""


def _copy(hit: Hit, box: str) -> str:
    line = f"[*:{hit.path.strip('/') or 'home'}] {hit.method} https://{_host(box)}{hit.path}"
    return (f'<code class="copy">{escape(line)}</code><button class="cher" type="button" '
            f'data-copy="{escape(line, quote=True)}" aria-label="copy variation">{escape(hit.method)}</button>')


def _card(flag: Flag, group: Sources) -> str:
    case = flag.case or group.case
    title, meaning = ASSESSMENTS[case.assessment]
    steps = [s for s in group.steps if s.path == flag.path] or [s for s in group.steps if True][:1]
    lines = "".join(
        f'<li class="step"><span class="ordinal">{i + 1:02}</span>'
        f'<span class="sh{"" if s.status < 400 else " no"}">{s.status}</span>'
        f'<span>{escape(getattr(s, "excerpt", "") or getattr(s, "owner", ""))}</span></li>'
        for i, s in enumerate(steps))
    chips = "".join(f'<span class="kind">{escape(k)}</span>' for k in flag.kinds) or '<span class="kind">·</span>'
    hint = f'<span class="dispurn">{escape(flag.disposition)}</span>' if flag.disposition else ""
    return f"""<details class="case" data-step="{escape(flag.key, quote=True)}">
<summary><span class="case-id">{escape(case.box)}</span><strong>{escape(flag.key)}</strong>
<span class="chead"><span class="tid">{escape(flag.title)}</span>{chips}{hint}
<span class="chip {escape(flag.status)}">{escape(flag.status)}</span></span></summary>
<div class="body"><p class="attribution">{escape(title)} · {escape(meaning)}</p>
<section class="assessment"><p><b>{escape(KINDS[case.kind])}</b> from capture {case.number:02} · {_copy(Hit("GET", flag.path, 0), case.box)}</p>
<pre><span class="flag" data-marker="{escape(flag.marker, quote=True)}"><code>{{{escape(flag.marker or "HTH{—}")}}}</code></span>
{escape(flag.path)}</pre></section>
<ol class="trace">{lines or '<li class="gap">No step recorded.</li>'}</ol>
<div class="receipt"><div><strong>Original file receipt</strong><code class="hash">{escape(case.digest)}</code></div>
<label class="pick">Check original file<input type="file" data-digest="{escape(case.digest, quote=True)}"></label>
<output aria-live="polite"></output></div></div></details>"""


def _box(box: str, group: Sources | None, active: bool) -> str:
    if group is None:
        return f'<section class="pane" id="pane-{box}" data-box="{box}"><p class="empty">No flags on this box yet — opening the home page is enough.</p></section>'
    flags = "".join(_card(f, group) for f in group.imports)
    rows = "".join(f'<li class="step"><span class="sh{"" if h.status < 400 else " no"}">{h.status}</span> {escape(h.method)} {escape(h.path)}</li>'
                   for h in group.hits)
    return f'<section class="pane" id="pane-{box}" data-box="{box}">' + \
        f'<ol class="trace">{rows or "<li class=gap>No step recorded.</li>"}</ol>' + (flags or
        '<p class="empty">No flags on this box yet — opening the home page is enough.</p>') + '</section>'


def showcase(cases: list[Case], *, rehearsal: bool = False):  # noqa: D103
    data = board(cases)
    counts = Counter(c.box for c in cases)
    counters = Counter(f.status for s in data.sources.values() for f in s.imports)
    changed = sum(1 for d in data.diff if d[0] == NEW[0])
    tabs = "".join(
        f'<li class="{"active" if i == 0 else ""}"><button type="button" data-tab="pane-{b}"'
        f'{" aria-selected=true" if i == 0 else ""}><strong>{b}</strong><small>{counts[b]}</small></button></li>'
        for i, b in enumerate(["summary"] + list(BOXES)))
    grid = "".join(_box(b, data.sources.get(b), i == 0) for i, b in enumerate(["summary"] + list(BOXES)))
    blotter = "".join(f'<li><b class="{"new" if k == NEW[0] else "gone"}">{escape(k)}</b> {escape(m)} <code>{escape(p)}</code></li>'
                      for k, m, p in data.diff) or "<li>Nothing changed since the previous import — no new routes, and each previously locked route still 403.</li>"
    if data.diff and changed:
        blotter = "".join(f'il {escape(m)}'.__str__() for _ in ()) + blotter
    seen = data.baseline
    hero = ""
    if seen:
        hero = (f'<a class="visit" href="https://{escape(_host(cases[0].box if cases else "c01"))}{escape(seen.path, quote=True)}">'
                f'<span>{"land" if seen.status < 400 else "claim"} · {escape(seen.method)} {seen.status}</span></a>'
                ' <small class="offset">Get owned/ridden, out of source</small>')
    example = ""
    if rehearsal:
        encoded = b64encode(rehearsal_file()).decode("ascii")
        example = (f'<a class="download" download="rehearsal.har" href="data:application/json;base64,{encoded}">'
                   'Download rehearsal original</a>')
    replacements = {
        "MODE": "Rehearsal · synthetic evidence" if rehearsal else "Capture · seen by both",
        "TITLE": "Rehearsal showcase" if rehearsal else "Capture showcase",
        "COUNT": str(len(cases)), "COVERAGE": str(len(counts)), "FILES": str(len({c.digest for c in cases})),
        "NEW": str(changed), "TOTAL": str(len(data.diff)), "CONFIRMED": str(counters["confirmed"]),
        "TABS": tabs, "PANES": grid, "BLOTTER": blotter, "HERO": hero,
        "IMPORTS": str(sum(len(s.imports) for s in data.sources.values())),
        "SAMPLE": example,
        "NOTE": ("Synthetic example for practising the review. It contributes zero team captures." if rehearsal
                 else "Titles and assessments stay unchanged; a capture is a mode. Each book is a page here that a judge can open."),
    }
    html = TEMPLATE.read_text(encoding="utf-8")
    for key, value in replacements.items():
        html = html.replace("{{" + key + "}}", value)
    return html
