"""Pipeline page — upload PDFs and track job status."""

import time

import streamlit as st

from dashboard import api_client

DOC_TYPES = [
    "cim", "financial_statement", "bank_statement",
    "processor_report", "contract", "call_notes", "other",
]

STATUS_COLORS = {
    "pending": "🟡",
    "parsing": "🔵",
    "parsed": "🟢",
    "extracting": "🔵",
    "extracted": "🟢",
    "failed": "🔴",
}

JOB_STATUS_COLORS = {
    "queued": "🟡",
    "running": "🔵",
    "completed": "🟢",
    "failed": "🔴",
    "retrying": "🟠",
}


def render():
    """Renders the document upload and job tracking page."""
    company_id = st.session_state["company_id"]
    company_name = st.session_state["company_name"]
    st.header(f"Pipeline — {company_name}")

    # ── Upload Section ─────────────────────────────────────────────────
    st.subheader("Upload Document")
    col1, col2 = st.columns([3, 1])
    with col1:
        uploaded_file = st.file_uploader("Choose a PDF", type=["pdf"], key="pdf_upload")
    with col2:
        doc_type = st.selectbox("Document Type", DOC_TYPES, key="doc_type_select")

    if st.button("Upload", key="btn_upload") and uploaded_file is not None:
        with st.spinner("Uploading..."):
            try:
                result = api_client.upload_document(
                    company_id,
                    uploaded_file.getvalue(),
                    uploaded_file.name,
                    doc_type,
                )
                doc_id = result['document_id']
                job_id = result['job_id']
                st.success(f"Uploaded! Document: `{doc_id}`, Job: `{job_id}`")
            except Exception as e:  # Intentional: UI error isolation.
                st.error(f"Upload failed: {e}")

    # ── Documents Table ────────────────────────────────────────────────
    st.subheader("Documents")
    docs_data = api_client.list_documents(company_id)
    docs = docs_data.get("items", [])

    if not docs:
        st.info("No documents uploaded yet.")
    else:
        rows = []
        for d in docs:
            status_icon = STATUS_COLORS.get(d["processing_status"], "⚪")
            rows.append({
                "Filename": d["filename"],
                "Type": d["doc_type"],
                "Status": f"{status_icon} {d['processing_status']}",
                "Size": f"{d['file_size_bytes'] / 1024:.0f} KB",
                "Pages": d.get("page_count") or "—",
                "Uploaded": d["uploaded_at"][:19],
            })
        st.dataframe(rows, use_container_width=True, hide_index=True)

    # ── Jobs Table ─────────────────────────────────────────────────────
    st.subheader("Jobs")
    col_refresh, col_filter = st.columns([1, 2])
    with col_refresh:
        if st.button("Refresh", key="btn_refresh_jobs"):
            st.rerun()
    with col_filter:
        job_status_filter = st.selectbox(
            "Filter by status",
            ["All", "queued", "running", "completed", "failed", "retrying"],
            key="job_status_filter",
        )

    status_param = None if job_status_filter == "All" else job_status_filter
    jobs_data = api_client.list_jobs(status=status_param)
    jobs = jobs_data.get("items", [])

    if not jobs:
        st.info("No jobs found.")
    else:
        for job in jobs:
            icon = JOB_STATUS_COLORS.get(job["status"], "⚪")
            col_info, col_action = st.columns([4, 1])
            with col_info:
                st.text(
                    f"{icon} {job['job_type']} | {job['status']} | "
                    f"Attempts: {job['attempts']} | "
                    f"Queued: {job['queued_at'][:19]}"
                )
                if job.get("error_message"):
                    st.caption(f"Error: {job['error_message']}")
            with col_action:
                if job["status"] == "failed":
                    if st.button("Retry", key=f"retry_{job['id']}"):
                        try:
                            api_client.retry_job(job["id"])
                            st.success("Retrying...")
                            time.sleep(0.5)
                            st.rerun()
                        except Exception as e:  # Intentional: UI error isolation.
                            st.error(str(e))
