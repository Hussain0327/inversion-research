"""Extractions page — browse extractions with chunk provenance."""

import streamlit as st

from dashboard import api_client

KINDS = ["", "fact", "claim", "derived", "assumption"]
VALIDATION_STATUSES = ["", "pending", "validated", "flagged", "rejected"]


def render():
    """Renders the extraction browsing page."""
    company_id = st.session_state["company_id"]
    company_name = st.session_state["company_name"]
    st.header(f"Extractions — {company_name}")

    # ── Filters ────────────────────────────────────────────────────────
    col1, col2, col3 = st.columns(3)
    with col1:
        kind_filter = st.selectbox("Kind", KINDS, format_func=lambda x: x or "All", key="ext_kind")
    with col2:
        field_filter = st.text_input("Field Name", key="ext_field")
    with col3:
        val_filter = st.selectbox(
            "Validation Status", VALIDATION_STATUSES,
            format_func=lambda x: x or "All", key="ext_val_status",
        )

    data = api_client.list_extractions(
        company_id,
        kind=kind_filter or None,
        field_name=field_filter or None,
        validation_status=val_filter or None,
    )
    items = data.get("items", [])
    total = data.get("total", 0)

    st.caption(f"Showing {len(items)} of {total} extractions")

    if not items:
        st.info("No extractions found.")
        return

    # ── Extraction Table ───────────────────────────────────────────────
    for ext in items:
        confidence = ext.get("confidence")
        conf_str = f"{confidence:.0%}" if confidence is not None else "—"
        with st.expander(
            f"**{ext['field_name']}** = `{ext['field_value']}` | "
            f"{ext['extraction_kind']} | {ext['validation_status']} | "
            f"Confidence: {conf_str}"
        ):
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown(f"**Method:** {ext['extraction_method']}")
                st.markdown(f"**Model:** {ext['model_used']}")
                st.markdown(f"**Extracted:** {ext['extracted_at'][:19]}")
            with col_b:
                st.markdown(f"**Review Required:** {ext['review_required']}")
                st.markdown(f"**Consistency:** {ext['cross_source_consistency']}")

            # Source chunk provenance
            chunk_id = ext.get("chunk_id")
            if chunk_id:
                try:
                    chunk = api_client.get_chunk(chunk_id)
                    st.divider()
                    st.markdown("**Source Chunk**")
                    st.markdown(f"Page {chunk['page_number']}, Index {chunk['chunk_index']}")
                    st.text_area(
                        "Chunk Text",
                        chunk["chunk_text"],
                        height=120,
                        disabled=True,
                        key=f"chunk_{ext['id']}",
                    )
                except Exception:  # Intentional: UI error isolation.
                    st.caption("Could not load source chunk.")
