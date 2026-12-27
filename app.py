"""Streamlit entry point.

Run: streamlit run app.py
The same service layer powers the FastAPI REST API in backend/main.py.
"""
from __future__ import annotations

import streamlit as st

from backend.config import Settings
from backend.domain import ServiceError
from backend.factory import get_service
from frontend.pages.admin_page import (
    audit_log_page,
    backup_page,
    communication_history_page,
    help_center_page,
    integration_settings_page,
    notification_center_page,
    profile_page,
    role_management_page,
    system_settings_page,
    user_management_page,
)
from frontend.pages.agreements_page import (
    agreement_details_page,
    agreement_editor_page,
    agreement_list_page,
    agreement_preview_page,
    agreement_wizard_page,
    pending_approvals_page,
    recipient_selection_page,
    review_comments_page,
    send_confirmation_page,
    version_history_page,
)
from frontend.pages.contacts_page import contacts_page
from frontend.pages.dashboard import dashboard_page, reports_page
from frontend.pages.signing_page import signing_completion_page, signing_portal_page
from frontend.pages.templates_page import (
    field_configuration_page,
    template_library_page,
    template_management_page,
    template_preview_page,
)
from frontend.ui import apply_theme, hero

st.set_page_config(page_title="Agreement Management System", page_icon="✍️", layout="wide", initial_sidebar_state="expanded")


@st.cache_resource
def load_service():
    settings = Settings.from_env()
    return get_service(settings), settings


service, settings = load_service()
apply_theme()

NAV = [
    ("Main dashboard", dashboard_page),
    ("Template library", template_library_page),
    ("Template preview", template_preview_page),
    ("Agreement creation wizard", agreement_wizard_page),
    ("Agreement list", agreement_list_page),
    ("Agreement editor", agreement_editor_page),
    ("Agreement preview", agreement_preview_page),
    ("Agreement details", agreement_details_page),
    ("Agreement version history", version_history_page),
    ("Recipient selection", recipient_selection_page),
    ("Signing workflow configuration", recipient_selection_page),
    ("Send agreement confirmation", send_confirmation_page),
    ("Recipient signing portal", signing_portal_page),
    ("Signature drawing tab", signing_portal_page),
    ("Signature image upload tab", signing_portal_page),
    ("Typed signature tab", signing_portal_page),
    ("Signing completion screen", signing_completion_page),
    ("Pending approvals", pending_approvals_page),
    ("Review comments", review_comments_page),
    ("Notification center", notification_center_page),
    ("Communication history", communication_history_page),
    ("Contacts", contacts_page),
    ("User profile", profile_page),
    ("User management", user_management_page),
    ("Role management", role_management_page),
    ("Template management", template_management_page),
    ("Field configuration", field_configuration_page),
    ("Reports and analytics", reports_page),
    ("Integration settings", integration_settings_page),
    ("Audit log viewer", audit_log_page),
    ("Backup administration", backup_page),
    ("System settings", system_settings_page),
    ("Help center", help_center_page),
]


def auth_screens() -> None:
    hero(settings.app_name, "100 agreement templates, 209 dynamic fields, approvals, electronic signatures, location consent evidence, audit trails, and PDF/DOCX generation.")
    if service.repo.count("users") == 0:
        st.info("First setup: register your organization. The first account becomes Super Administrator.")
    if not settings.email_configured:
        st.warning("SMTP is not configured. Verification, reset, and invitation emails will be simulated and shown in the app for local testing.")
    tabs = st.tabs(["Login screen", "Registration screen", "Forgot password screen", "Reset password screen", "Email verification screen"])
    with tabs[0]:
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", type="primary")
        if submitted:
            try:
                result = service.authenticate(email, password, user_agent="Streamlit browser")
                st.session_state["session_token"] = result["session_token"]
                st.session_state["user"] = result["user"]
                st.session_state["page"] = "Main dashboard"
                st.rerun()
            except ServiceError as exc:
                st.error(str(exc))
    with tabs[1]:
        with st.form("register_form"):
            organization = st.text_input("Organization name")
            full_name = st.text_input("Full name")
            email = st.text_input("Work email")
            password = st.text_input("Password", type="password", help="At least 10 characters with uppercase, lowercase, number, and symbol")
            submitted = st.form_submit_button("Register organization", type="primary")
        if submitted:
            try:
                role = "Super Administrator" if service.repo.count("users") == 0 else "Organization Administrator"
                result = service.register_organization(organization, full_name, email, password, role_name=role)
                st.success("Organization registered. Verify your email, then login.")
                if result["email_simulated"] and settings.app_env != "production":
                    st.code(result["verification_token"])
                    st.session_state["dev_verification_token"] = result["verification_token"]
            except ServiceError as exc:
                st.error(str(exc))
    with tabs[2]:
        with st.form("forgot_form"):
            email = st.text_input("Email", key="forgot_email")
            submitted = st.form_submit_button("Send reset link", type="primary")
        if submitted:
            result = service.request_password_reset(email)
            st.success(result["message"])
            if result["email_simulated"] and settings.app_env != "production" and result.get("reset_token"):
                st.code(result["reset_token"])
                st.session_state["dev_reset_token"] = result["reset_token"]
    with tabs[3]:
        token = st.text_input("Reset token", value=st.query_params.get("reset_token", st.session_state.get("dev_reset_token", "")))
        new_password = st.text_input("New password", type="password")
        if st.button("Reset password", type="primary"):
            try:
                service.reset_password(token, new_password)
                st.success("Password reset. Login with your new password.")
            except ServiceError as exc:
                st.error(str(exc))
    with tabs[4]:
        token = st.text_input("Verification token", value=st.query_params.get("verify_token", st.session_state.get("dev_verification_token", "")), key="verify_token_input")
        if st.button("Verify email", type="primary"):
            try:
                service.verify_email(token)
                st.success("Email verified. Login now.")
            except ServiceError as exc:
                st.error(str(exc))


def main() -> None:
    sign_token = st.query_params.get("sign_token")
    if sign_token:
        st.session_state["sign_token"] = sign_token
    user = None
    session_token = st.session_state.get("session_token")
    if session_token:
        try:
            user = service.user_by_session(session_token)
            st.session_state["user"] = user
        except ServiceError:
            st.session_state.pop("session_token", None)
            st.session_state.pop("user", None)
    if not user and sign_token:
        signing_portal_page(service, None, settings)
        st.caption("Secure recipient signing link. Do not share this link.")
        return
    if not user:
        auth_screens()
        return
    with st.sidebar:
        st.markdown(f"## {settings.app_name}")
        st.write(f"**{user['full_name']}**")
        st.caption(user["email"])
        st.caption(", ".join(user.get("roles") or []))
        unread = len([n for n in service.list_notifications(user) if not n.get("is_read")])
        st.metric("Unread notifications", unread)
        search = st.text_input("Global search", placeholder="Agreement title or reference")
        if search and st.button("Search agreements"):
            st.session_state["page"] = "Agreement list"
            st.rerun()
        st.divider()
        current = st.session_state.get("page", "Main dashboard")
        for label, _func in NAV:
            if st.button(label, key=f"nav_{label}", type="primary" if label == current else "secondary", use_container_width=True):
                st.session_state["page"] = label
                st.rerun()
        st.divider()
        if st.button("Logout", use_container_width=True):
            service.logout(session_token)
            st.session_state.clear()
            st.rerun()
    page = st.session_state.get("page", "Main dashboard")
    func = dict(NAV).get(page, dashboard_page)
    try:
        func(service, user, settings)
    except ServiceError as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(f"Unexpected error: {exc}")
        if settings.app_env != "production":
            st.exception(exc)
    st.divider()
    st.caption("Templates are drafting aids and do not replace qualified legal advice. Electronic signature evidence is recorded with consent, timestamps, document checksum, and audit events.")


if __name__ == "__main__":
    main()
