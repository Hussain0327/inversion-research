"""Rankings page — cross-company ranked table."""

import streamlit as st

from dashboard import api_client


def render():
    """Renders the cross-company rankings page."""
    st.header("Company Rankings")

    rankings = api_client.get_rankings()

    if not rankings:
        st.info(
            "No scorecards computed yet. "
            "Rankings will appear after running the scorecard pipeline."
        )
        return

    rows = []
    for i, r in enumerate(rankings, 1):
        rows.append({
            "Rank": i,
            "Company": r["company_name"],
            "Overall Score": f"{r['overall_score']:.1f}",
            "Last Computed": r["computed_at"][:19],
        })

    st.dataframe(rows, use_container_width=True, hide_index=True)

    # Navigation hint
    st.caption("Select a company in the sidebar and navigate to Scorecard for detailed breakdown.")
