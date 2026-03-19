"""EBITDA Bridge page — run scenarios and compare results."""

import time

import streamlit as st

from dashboard import api_client

SCENARIOS = ["base", "downside", "partial_adoption"]


def render():
    """Renders the EBITDA bridge scenario page."""
    company_id = st.session_state["company_id"]
    company_name = st.session_state["company_name"]
    st.header(f"EBITDA Bridge — {company_name}")

    # ── Assumptions Form ───────────────────────────────────────────────
    st.subheader("Run Bridge Scenario")

    with st.form("bridge_form"):
        scenario_names = st.multiselect(
            "Scenarios", SCENARIOS, default=["base"], key="bridge_scenarios"
        )

        st.markdown("**Fee Compression**")
        col1, col2 = st.columns(2)
        with col1:
            fee_reduction_pct = st.number_input(
                "Fee Reduction %", min_value=0.0, max_value=100.0, value=15.0, step=1.0
            )
        with col2:
            fee_base_revenue = st.number_input(
                "Base Revenue ($)", min_value=0.0, value=10_000_000.0, step=100_000.0
            )

        st.markdown("**Settlement & Operations**")
        col3, col4 = st.columns(2)
        with col3:
            settlement_days_saved = st.number_input(
                "Settlement Days Saved", min_value=0, value=2, step=1
            )
        with col4:
            daily_float_value = st.number_input(
                "Daily Float Value ($)", min_value=0.0, value=50_000.0, step=5_000.0
            )

        st.markdown("**FX & Manual Close**")
        col5, col6 = st.columns(2)
        with col5:
            fx_spread_bps = st.number_input(
                "FX Spread Savings (bps)", min_value=0.0, value=5.0, step=1.0
            )
        with col6:
            manual_close_hours = st.number_input(
                "Manual Close Hours Saved", min_value=0.0, value=100.0, step=10.0
            )

        hourly_rate = st.number_input(
            "Hourly Rate ($)", min_value=0.0, value=75.0, step=5.0
        )

        submitted = st.form_submit_button("Run Bridge")

    if submitted and scenario_names:
        assumptions = {
            "fee_reduction_pct": fee_reduction_pct,
            "fee_base_revenue": fee_base_revenue,
            "settlement_days_saved": settlement_days_saved,
            "daily_float_value": daily_float_value,
            "fx_spread_bps": fx_spread_bps,
            "manual_close_hours": manual_close_hours,
            "hourly_rate": hourly_rate,
        }

        job_ids = []
        for scenario in scenario_names:
            try:
                result = api_client.run_bridge(company_id, scenario, assumptions)
                job_ids.append(result["id"])
                st.success(f"Queued {scenario} — Job: `{result['id']}`")
            except Exception as e:  # Intentional: UI error isolation.
                st.error(f"Failed to queue {scenario}: {e}")

        # Poll until jobs complete
        if job_ids:
            with st.spinner("Waiting for bridge computations..."):
                for _ in range(60):
                    all_done = True
                    for jid in job_ids:
                        job = api_client.get_job(jid)
                        status = job.get("status")
                        if status not in ("completed", "failed"):
                            all_done = False
                            break
                    if all_done:
                        break
                    time.sleep(2)
            st.rerun()

    # ── Existing Scenarios Table ───────────────────────────────────────
    st.subheader("Computed Scenarios")
    scenarios_data = api_client.list_bridge_scenarios(company_id)
    scenarios = scenarios_data.get("items", [])

    if not scenarios:
        st.info("No bridge scenarios computed yet.")
        return

    # Group by scenario_name for comparison
    rows = []
    for s in scenarios:
        rows.append({
            "Scenario": s["scenario_name"],
            "Fee Compression": f"${float(s['fee_compression']):,.0f}",
            "Settlement": f"${float(s['settlement_reduction']):,.0f}",
            "FX Savings": f"${float(s['fx_spread_savings']):,.0f}",
            "Manual Close": f"${float(s['manual_close_reduction']):,.0f}",
            "Working Capital": f"${float(s['working_capital_release']):,.0f}",
            "Recurring EBITDA": f"${float(s['recurring_ebitda_impact']):,.0f}",
            "Total Impact": f"${float(s['total_ebitda_impact']):,.0f}",
            "Status": s["review_status"],
            "Computed": s["computed_at"][:19],
        })

    st.dataframe(rows, use_container_width=True, hide_index=True)
