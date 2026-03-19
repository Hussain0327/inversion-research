"""Scorecard page — overall score and per-criterion breakdown."""

import streamlit as st

from dashboard import api_client


def render():
    """Renders the scorecard detail page."""
    company_id = st.session_state["company_id"]
    company_name = st.session_state["company_name"]
    st.header(f"Scorecard — {company_name}")

    scorecard = api_client.get_scorecard(company_id)

    if scorecard is None:
        st.info("No scorecard computed yet. Run the scorecard pipeline first.")
        return

    # ── Overall Score ──────────────────────────────────────────────────
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Overall Score", f"{scorecard['overall_score']:.1f}")
    with col2:
        st.metric("Criteria Count", len(scorecard.get("results", [])))
    with col3:
        st.metric("Computed", scorecard["computed_at"][:19])

    # ── Per-Criterion Breakdown ────────────────────────────────────────
    results = scorecard.get("results", [])
    if not results:
        st.info("No criterion results available.")
        return

    st.subheader("Per-Criterion Scores")

    # Build chart data
    criteria = []
    scores = []
    weights = []
    for r in sorted(results, key=lambda x: x.get("score") or 0, reverse=True):
        criteria.append(r["criterion"])
        scores.append(r["score"] if r["score"] is not None else 0)
        weights.append(r["weight"])

    st.bar_chart(
        data={"Criterion": criteria, "Score": scores},
        x="Criterion",
        y="Score",
        horizontal=True,
    )

    # Detail table
    rows = []
    for r in results:
        rows.append({
            "Criterion": r["criterion"],
            "Score": f"{r['score']:.1f}" if r["score"] is not None else "—",
            "Weight": f"{r['weight']:.2f}",
            "Weighted": f"{(r['score'] or 0) * r['weight']:.2f}",
        })
    st.dataframe(rows, use_container_width=True, hide_index=True)
