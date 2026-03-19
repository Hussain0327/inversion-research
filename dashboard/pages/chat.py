"""Chat page — company-scoped LLM chat with persistent sessions."""

import streamlit as st

from dashboard import api_client


def render():
    """Renders the company-scoped chat interface."""
    company_id = st.session_state["company_id"]
    company_name = st.session_state["company_name"]
    st.header(f"Chat — {company_name}")

    # ── Session Management (sidebar area) ──────────────────────────────
    col_sessions, col_chat = st.columns([1, 3])

    with col_sessions:
        st.subheader("Sessions")
        if st.button("New Chat", key="btn_new_chat"):
            session = api_client.create_chat_session(company_id, f"Chat about {company_name}")
            st.session_state["chat_session_id"] = session["id"]
            st.rerun()

        sessions_data = api_client.list_chat_sessions(company_id)
        sessions = sessions_data.get("items", [])

        for s in sessions:
            label = f"{s['title'][:30]}..."  if len(s['title']) > 30 else s['title']
            if st.button(label, key=f"session_{s['id']}"):
                st.session_state["chat_session_id"] = s["id"]
                st.rerun()

    with col_chat:
        session_id = st.session_state.get("chat_session_id")

        if not session_id:
            if sessions:
                # Auto-select the most recent session
                session_id = sessions[0]["id"]
                st.session_state["chat_session_id"] = session_id
            else:
                st.info("Start a new chat session using the button on the left.")
                return

        # ── Load and Display Messages ──────────────────────────────────
        messages_data = api_client.list_chat_messages(session_id)
        messages = messages_data.get("items", [])

        for msg in messages:
            if msg["role"] == "system":
                continue  # Hide system messages from display
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        # ── Chat Input ─────────────────────────────────────────────────
        if prompt := st.chat_input("Ask about this company...", key="chat_input"):
            # Display user message immediately
            with st.chat_message("user"):
                st.markdown(prompt)

            # Get AI response
            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    try:
                        response = api_client.send_chat_message(session_id, prompt)
                        st.markdown(response["content"])
                    except Exception as e:  # Intentional: UI error isolation.
                        st.error(f"Failed to get response: {e}")
