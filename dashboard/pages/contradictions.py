"""Contradictions page — review contradictions with severity indicators."""

import streamlit as st

from dashboard import api_client

SEVERITIES = ["", "low", "medium", "high", "critical"]
REVIEW_STATUSES = ["", "pending", "confirmed", "dismissed", "resolved"]

SEVERITY_COLORS = {
    "low": "🟢",
    "medium": "🟡",
    "high": "🟠",
    "critical": "🔴",
}


def render():
    """Renders the contradiction review page."""
    company_id = st.session_state["company_id"]
    company_name = st.session_state["company_name"]
    st.header(f"Contradictions — {company_name}")

    # ── Filters ────────────────────────────────────────────────────────
    col1, col2 = st.columns(2)
    with col1:
        sev_filter = st.selectbox(
            "Severity", SEVERITIES, format_func=lambda x: x or "All", key="contra_sev"
        )
    with col2:
        status_filter = st.selectbox(
            "Review Status", REVIEW_STATUSES, format_func=lambda x: x or "All", key="contra_status"
        )

    data = api_client.list_contradictions(
        company_id,
        severity=sev_filter or None,
        review_status=status_filter or None,
    )
    items = data.get("items", [])
    total = data.get("total", 0)

    # ── Summary Metrics ────────────────────────────────────────────────
    sev_counts = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for item in items:
        sev = item.get("severity", "low")
        if sev in sev_counts:
            sev_counts[sev] += 1

    cols = st.columns(5)
    cols[0].metric("Total", total)
    cols[1].metric("🟢 Low", sev_counts["low"])
    cols[2].metric("🟡 Medium", sev_counts["medium"])
    cols[3].metric("🟠 High", sev_counts["high"])
    cols[4].metric("🔴 Critical", sev_counts["critical"])

    if not items:
        st.info("No contradictions found.")
        return

    # ── Contradiction Cards ────────────────────────────────────────────
    for item in items:
        severity = item.get("severity", "low")
        icon = SEVERITY_COLORS.get(severity, "⚪")
        review_status = item.get("review_status", "pending")

        with st.container(border=True):
            col_main, col_actions = st.columns([3, 1])
            with col_main:
                st.markdown(
                    f"### {icon} {item['contradiction_type']}\n"
                    f"**Severity:** {severity} | **Status:** {review_status}\n\n"
                    f"{item['description']}"
                )
                if item.get("review_notes"):
                    st.caption(f"Notes: {item['review_notes']}")

            with col_actions:
                if review_status == "pending":
                    if st.button("Confirm", key=f"confirm_{item['id']}"):
                        try:
                            api_client.review_contradiction(item["id"], "confirmed")
                            st.rerun()
                        except Exception as e:  # Intentional: UI error isolation.
                            st.error(str(e))

                    if st.button("Dismiss", key=f"dismiss_{item['id']}"):
                        try:
                            api_client.review_contradiction(item["id"], "dismissed")
                            st.rerun()
                        except Exception as e:  # Intentional: UI error isolation.
                            st.error(str(e))
