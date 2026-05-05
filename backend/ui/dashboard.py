"""LoopGuard demo dashboard (Streamlit).

Phase 1 ships a placeholder with the synthetic-data banner and a stub for the four panels
(Patient Timeline, Handoff Contract, Loop Status, Escalation). Phase 7 fleshes these out and
wires them to the FastAPI backend.

Run with: ``make dashboard`` (or ``uv run streamlit run backend/ui/dashboard.py``).
"""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="LoopGuard — Synthetic Demo",
    page_icon="🩺",
    layout="wide",
)

st.warning(
    "Synthetic data — for demonstration only. LoopGuard runs entirely on synthetic FHIR "
    "resources. No real patient data, no PHI, no live FHIR servers."
)

st.title("LoopGuard")
st.caption(
    "Healthcare agents should not just make recommendations. "
    "They should make sure someone owns the next step."
)

with st.sidebar:
    st.header("Demo controls")
    st.selectbox(
        "FHIR bundle",
        options=["open_loop_bundle", "closed_loop_bundle"],
        index=0,
        help="Open: no Appointment yet. Closed: Appointment + Communication exist.",
        disabled=True,
    )
    st.button("Create contract", disabled=True)
    st.button("Check loop status", disabled=True)
    st.button("Escalate", disabled=True)
    st.caption("Wiring lands in Phase 7. Phase 1 is layout only.")

col_timeline, col_contract = st.columns(2)
with col_timeline:
    st.subheader("Patient timeline")
    st.info(
        "ED visit → CT chest → Suspicious nodule → Pulmonology referral → "
        "(no Appointment yet)\n\n_Populated in Phase 7._"
    )

with col_contract:
    st.subheader("Handoff contract")
    st.info(
        "`loop-contract-001` — Pulmonology follow-up within 14 days. "
        "Owner: care_coordinator.\n\n_Populated in Phase 7._"
    )

col_status, col_escalation = st.columns(2)
with col_status:
    st.subheader("Loop status")
    st.error("Open Risk — pulmonology appointment missing 7 days past due. _(Phase 7 stub.)_")

with col_escalation:
    st.subheader("Escalation")
    st.info("Care Coordinator Agent. Drafted message + audit receipt. _(Phase 7 stub.)_")

st.divider()
st.caption(
    "Phase 1 stub. The red 'Open Risk' card flips to green 'Loop Closed' once "
    "`closed_loop_bundle.json` is loaded — implemented in Phase 7."
)
