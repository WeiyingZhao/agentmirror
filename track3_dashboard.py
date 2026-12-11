"""The Track 3 workspace inside the local AgentMirror dashboard."""
from __future__ import annotations

import hashlib
import os
import sqlite3
from pathlib import Path

import streamlit as st

from core.ctf import ASSESSMENTS, BOXES, Case, cases, inspect_receipt, record, rehearsal_cases, rehearsal_file, revise
from evaluation.ctf_showcase import BUILD_DESCRIPTION, showcase


def _import(path: Path) -> None:
    st.subheader("Record a team capture")
    st.write("Choose your own saved evidence. A browser recording ties a marker to its response host. "
             "For terminal captures, supply a text receipt and select the box yourself.")
    generation = st.session_state.get("ctf_import_generation", 0)
    key = f"ctf_import_{generation}"
    source = st.file_uploader("Capture evidence", type=["har", "txt"], max_upload_size=16, key=key)
    if not source:
        return
    kind = "har" if source.name.lower().endswith(".har") else "text"
    box = st.selectbox("Box for this receipt", BOXES, index=None, key=key + "_box") if kind == "text" else None
    if kind == "text" and not box:
        return
    try:
        candidates = inspect_receipt(source.getvalue(), kind, box)
    except ValueError as exc:
        st.error(str(exc))
        return
    if not candidates:
        st.info("No eligible flag marker found. HAR imports read saved response bodies from C01–C10. "
                "A recording without response bodies can be accompanied by a separate text receipt.")
        return
    # Tie review controls to these bytes, so changing the file discards old selections.
    review_key = f"{key}_{candidates[0].digest}_{box}"

    def label(index: int) -> str:
        r = candidates[index]
        location = f"response {r.position}" if kind == "har" else "team-assigned receipt"
        return f"{index + 1}. {r.box} · {location}"

    selected = st.multiselect("Select the captures your team recognises", range(len(candidates)),
                              format_func=label, key=review_key + "_selection")
    assessment = st.selectbox("Team assessment of the selected captures", list(ASSESSMENTS),
                              format_func=lambda code: ASSESSMENTS[code][0], key=review_key + "_assessment",
                              help="Choose a category only if your evidence supports it.")
    owns = st.checkbox("I confirm these are our team's event captures.", key=review_key + "_owner")
    if st.button("Record selected captures", type="primary", disabled=not selected or not owns):
        try:
            added, duplicates = record(path, [candidates[i] for i in selected], assessment)
        except (ValueError, sqlite3.Error, OSError) as exc:
            st.error(f"Could not record the selection. {exc}")
            return
        st.session_state["ctf_feedback"] = f"Recorded {added} new. Already in the ledger: {duplicates}."
        st.session_state["ctf_import_generation"] = generation + 1
        st.rerun()


def _review(path: Path, rows: list[Case]) -> None:
    with st.expander("Review previously recorded captures"):
        chosen = st.selectbox("Capture to review", rows, format_func=lambda c: c.label)
        with st.form(f"ctf_edit_{chosen.number}"):
            categories = list(ASSESSMENTS)
            category = st.selectbox("Team impact assessment", categories, index=categories.index(chosen.assessment),
                                    format_func=lambda code: ASSESSMENTS[code][0])
            included = st.checkbox("Include in the showcase and flag count", value=chosen.included)
            if st.form_submit_button("Save review"):
                revise(path, chosen.number, category, included)
                st.session_state["ctf_feedback"] = "Review saved. The original file receipt is retained."
                st.rerun()


def _file_check(rows: list[Case], rehearsal: bool) -> None:
    with st.expander("Check a source file in the dashboard"):
        chosen = st.selectbox("Capture receipt", rows, format_func=lambda c: c.label)
        file = st.file_uploader("Original file to compare", max_upload_size=16,
                                key=f"ctf_check_{rehearsal}_{chosen.number}")
        if file is not None:
            if hashlib.sha256(file.getvalue()).hexdigest() == chosen.digest:
                st.success("Match · identical to the recorded file.")
            else:
                st.warning("Mismatch · these bytes differ from the recorded file.")


def show(path: Path) -> None:
    sample = st.sidebar.radio("Capture evidence", ["Team ledger", "Rehearsal"], key="ctf_mode") == "Rehearsal"
    recorded = [] if sample else cases(path, include_withdrawn=True)
    rows = rehearsal_cases() if sample else [c for c in recorded if c.included]
    html = showcase(rows, rehearsal=sample)
    view, add, handoff = st.tabs(["Showcase", "Record evidence", "Submission"])
    if feedback := st.session_state.pop("ctf_feedback", None):
        st.success(feedback)
    with view:
        st.iframe(html, height="content", alt="AgentMirror capture showcase")
        if not rows:
            st.info("Add your first capture under **Record evidence**, or choose **Rehearsal** in the sidebar.")
        if rows:
            _file_check(rows, sample)
    with add:
        if sample:
            st.write("The rehearsal contains one synthetic capture. Switch to Team ledger to record your work.")
            st.download_button("Download rehearsal HAR", rehearsal_file(), "rehearsal.har", "application/json")
        else:
            _import(path)
            if recorded:
                _review(path, recorded)
    with handoff:
        st.subheader("Private submission")
        if sample:
            st.warning("Rehearsal export. Record your own capture for the competition entry.")
        elif not rows:
            st.info("The showcase has no included captures. Record evidence before exporting the competition showcase.")
        if rows:
            st.download_button("Download offline showcase", html,
                               "rehearsal-showcase.html" if sample else "team-showcase.html", "text/html")
        st.markdown("**What we built**")
        st.code(BUILD_DESCRIPTION, language=None, wrap_lines=True)
        st.markdown("**Complete the organiser’s private form by 21:30 London time on 11 December.**")
        st.markdown(
            "1. Enter your original flags and your team's exact steps in their respective private fields.\n"
            "2. Add the build description, a private link to the showcase, and a screenshot of your team's evidence.\n"
            "3. Attach a video of at most 60 seconds. Show the capture, its redacted evidence card and a source-file check."
        )



def require_loopback() -> None:
    from core.gates import LOOPBACK

    if st.get_option("server.address") not in LOOPBACK:
        st.error("Start the dashboard with --server.address=127.0.0.1 to keep the evidence on this computer.")
        st.stop()


if __name__ == "__main__":
    st.set_page_config(page_title="AgentMirror · Track 3", layout="wide")
    require_loopback()
    folder = Path(os.environ.get("AGENTMIRROR_EVIDENCE", Path(__file__).resolve().parent / "evidence"))
    show(folder / "track3.db")
