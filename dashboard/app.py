"""Inversion Thesis Engine — Streamlit Dashboard."""

import streamlit as st

st.set_page_config(
    page_title="Inversion Thesis Engine",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

from dashboard import api_client  # noqa: E402

# ── Sidebar: Company Selector ──────────────────────────────────────────────

st.sidebar.title("Inversion Thesis Engine")

# Load companies
companies_data = api_client.list_companies()
companies = companies_data.get("items", [])

# Create new company
with st.sidebar.expander("Create Company"):
    new_name = st.text_input("Company Name", key="new_company_name")
    new_sector = st.text_input("Sector (optional)", key="new_company_sector")
    if st.button("Create", key="btn_create_company") and new_name:
        api_client.create_company(new_name, new_sector or None)
        st.rerun()

if not companies:
    st.info("No companies found. Create one in the sidebar to get started.")
    st.stop()

company_options = {c["id"]: c["name"] for c in companies}
selected_id = st.sidebar.selectbox(
    "Select Company",
    options=list(company_options.keys()),
    format_func=lambda x: company_options[x],
    key="company_selector",
)
st.session_state["company_id"] = selected_id
st.session_state["company_name"] = company_options[selected_id]

# ── Sidebar: Navigation ───────────────────────────────────────────────────

pages = {
    "Pipeline": "pipeline",
    "Extractions": "extractions",
    "Scorecard": "scorecard",
    "Contradictions": "contradictions",
    "EBITDA Bridge": "bridge",
    "Rankings": "rankings",
    "Chat": "chat",
}

selected_page = st.sidebar.radio("Navigate", list(pages.keys()), key="nav")

# ── Page Routing ───────────────────────────────────────────────────────────

page_module = pages[selected_page]

if page_module == "pipeline":
    from dashboard.pages.pipeline import render
elif page_module == "extractions":
    from dashboard.pages.extractions import render
elif page_module == "scorecard":
    from dashboard.pages.scorecard import render
elif page_module == "contradictions":
    from dashboard.pages.contradictions import render
elif page_module == "bridge":
    from dashboard.pages.bridge import render
elif page_module == "rankings":
    from dashboard.pages.rankings import render
elif page_module == "chat":
    from dashboard.pages.chat import render

render()
