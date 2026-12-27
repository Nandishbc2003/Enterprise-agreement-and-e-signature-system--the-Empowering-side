"""Dashboard and reports screens."""
from __future__ import annotations

import streamlit as st

from frontend.ui import empty_state, hero, status_badge


def _go(page: str, **state) -> None:
    st.session_state["page"] = page
    for key, value in state.items():
        st.session_state[key] = value
    st.rerun()


def dashboard_page(service, user, settings) -> None:
    hero("Main dashboard", "Create agreements from 100 templates, route approvals, collect electronic signatures, and keep a complete audit trail.")
    data = service.dashboard(user)
    cols = st.columns(5)
    cols[0].metric("Total agreements", data["total"])
    cols[1].metric("Drafts", data["counts"].get("Draft", 0))
    cols[2].metric("Awaiting signature", data["counts"].get("Sent", 0) + data["counts"].get("Viewed", 0) + data["counts"].get("Partially Signed", 0))
    cols[3].metric("Completed", data["counts"].get("Completed", 0))
    cols[4].metric("Signing completion", f"{data['signing_completion_percent']}%")
    actions = st.columns(4)
    if actions[0].button("Create agreement", type="primary", use_container_width=True):
        _go("Agreement creation wizard")
    if actions[1].button("Browse templates", use_container_width=True):
        _go("Template library")
    if actions[2].button("My signing requests", use_container_width=True):
        _go("Recipient signing portal")
    if actions[3].button("Pending approvals", use_container_width=True):
        _go("Pending approvals")
    left, right = st.columns([3, 2])
    with left:
        st.subheader("Agreement status")
        st.bar_chart(data["counts"])
        st.subheader("Recent agreements")
        if not data["recent"]:
            empty_state("No agreements yet", "Start from a template and save your first draft.")
        for agreement in data["recent"]:
            cols = st.columns([4, 2, 1])
            cols[0].markdown(f"**{agreement['title']}**  \n{agreement['reference_number']} · {agreement['category']}")
            cols[1].markdown(status_badge(agreement["status"]), unsafe_allow_html=True)
            if cols[2].button("Open", key=f"dash_open_{agreement['id']}"):
                _go("Agreement details", selected_agreement_id=agreement["id"])
    with right:
        st.subheader("Expiring within 30 days")
        if not data["expiring"]:
            st.info("No agreements are expiring soon.")
        for agreement in data["expiring"]:
            st.warning(f"{agreement['title']} expires {agreement.get('expiry_date')}")
        st.subheader("Monthly creation trend")
        if data["trends"]:
            st.line_chart(data["trends"])
        else:
            st.info("Trend data appears after agreements are created.")
        st.info("Templates are drafting aids. Obtain appropriate legal review for your jurisdiction and transaction.")


def reports_page(service, user, settings) -> None:
    hero("Reports and analytics", "Operational reporting by status, category, month, and signing completion.")
    data = service.reports(user)
    cols = st.columns(3)
    with cols[0]:
        st.subheader("By status")
        st.bar_chart(data["by_status"] or {"None": 0})
    with cols[1]:
        st.subheader("By category")
        st.bar_chart(data["by_category"] or {"None": 0})
    with cols[2]:
        st.subheader("By month")
        st.bar_chart(data["by_month"] or {"None": 0})
    st.subheader("Agreement register")
    rows = [{k: a.get(k) for k in ("reference_number", "title", "category", "status", "priority", "effective_date", "expiry_date", "created_at")} for a in data["agreements"]]
    st.dataframe(rows, use_container_width=True, hide_index=True)
    if rows:
        import csv
        import io
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        st.download_button("Download CSV report", buffer.getvalue(), "agreement-report.csv", "text/csv")
