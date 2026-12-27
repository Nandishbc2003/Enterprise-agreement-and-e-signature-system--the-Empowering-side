"""Profile, users, roles, notifications, communications, admin, and help."""
from __future__ import annotations

import csv
import io

import streamlit as st

from backend.domain import ROLES, ServiceError
from backend.integrations.providers import integration_status
from frontend.ui import empty_state, hero


def _go(page: str, **state) -> None:
    st.session_state["page"] = page
    for key, value in state.items():
        st.session_state[key] = value
    st.rerun()


def profile_page(service, user, settings) -> None:
    hero("User profile", "Manage your name, phone, timezone, and account security information.")
    st.write(f"**Email:** {user['email']} · **Roles:** {', '.join(user.get('roles') or [])}")
    with st.form("profile_form"):
        full_name = st.text_input("Full name", value=user["full_name"])
        phone = st.text_input("Phone", value=user.get("phone") or "")
        timezone = st.text_input("Timezone", value=(user.get("profile") or {}).get("timezone", settings.default_timezone))
        submitted = st.form_submit_button("Save profile", type="primary")
    if submitted:
        try:
            updated = service.update_user(user, user["id"], {"full_name": full_name, "phone": phone, "profile": {**(user.get("profile") or {}), "timezone": timezone}})
            st.session_state["user"] = updated
            st.success("Profile saved")
            st.rerun()
        except ServiceError as exc:
            st.error(str(exc))
    st.info("Use Forgot password on the login screen to reset your password securely.")


def user_management_page(service, user, settings) -> None:
    hero("User management", "Create organization users, assign roles, deactivate accounts, and review access.")
    try:
        users = service.list_users(user)
    except ServiceError as exc:
        st.error(str(exc))
        return
    st.dataframe([{k: u.get(k) for k in ("full_name", "email", "phone", "status", "email_verified_at", "last_login_at")} | {"roles": ", ".join(u.get("roles") or [])} for u in users], use_container_width=True, hide_index=True)
    tabs = st.tabs(["Create user", "Edit user"])
    with tabs[0]:
        with st.form("create_user_form"):
            full_name = st.text_input("Full name")
            email = st.text_input("Email")
            phone = st.text_input("Phone")
            password = st.text_input("Temporary password", type="password")
            role = st.selectbox("Role", ROLES)
            submitted = st.form_submit_button("Create user", type="primary")
        if submitted:
            try:
                service.create_user(user, full_name, email, password, role, phone)
                st.success("User created and verification email queued")
                st.rerun()
            except ServiceError as exc:
                st.error(str(exc))
    with tabs[1]:
        selected = st.selectbox("User", users, format_func=lambda u: f"{u['full_name']} <{u['email']}>")
        with st.form("edit_user_form"):
            full_name = st.text_input("Full name", value=selected["full_name"], key="edit_user_name")
            phone = st.text_input("Phone", value=selected.get("phone") or "", key="edit_user_phone")
            status = st.selectbox("Status", ["Active", "Deactivated"], index=0 if selected["status"] == "Active" else 1)
            role = st.selectbox("Role", ROLES, index=ROLES.index(selected["roles"][0]) if selected.get("roles") and selected["roles"][0] in ROLES else 2)
            submitted = st.form_submit_button("Save user", type="primary")
        if submitted:
            try:
                service.update_user(user, selected["id"], {"full_name": full_name, "phone": phone, "status": status, "role_name": role})
                st.success("User updated")
                st.rerun()
            except ServiceError as exc:
                st.error(str(exc))
        if st.button("Deactivate selected user"):
            try:
                service.delete_user(user, selected["id"])
                st.success("User deactivated")
                st.rerun()
            except ServiceError as exc:
                st.error(str(exc))


def role_management_page(service, user, settings) -> None:
    hero("Role management", "Seven system roles with permission boundaries enforced in the service layer and API.")
    roles = [r for r in service.repo.list("roles", order_by="name", descending=False) if not r.get("organization_id") or r["organization_id"] == user["organization_id"]]
    permissions = {p["id"]: p["code"] for p in service.repo.list("permissions")}
    rows = []
    for role in roles:
        codes = [permissions.get(link["permission_id"]) for link in service.repo.list("role_permissions", role_id=role["id"])]
        rows.append({"Role": role["name"], "System": role.get("is_system"), "Permissions": ", ".join(sorted(codes))})
    st.dataframe(rows, use_container_width=True, hide_index=True)
    st.info("Assign roles from User management. Privilege escalation is prevented because only administrators can change roles and users cannot change their own role through the profile screen.")


def notification_center_page(service, user, settings) -> None:
    hero("Notification center", "In-app notifications for reviews, signing requests, approvals, and completion.")
    notifications = service.list_notifications(user)
    if st.button("Mark all as read"):
        service.mark_all_notifications_read(user)
        st.rerun()
    if not notifications:
        empty_state("No notifications", "New workflow events will appear here.")
        return
    for notification in notifications:
        cols = st.columns([5, 1])
        cols[0].markdown(f"{'● ' if not notification.get('is_read') else ''}**{notification['title']}**  \n{notification['message']}  \n{str(notification.get('created_at') or '')[:16]}")
        if not notification.get("is_read") and cols[1].button("Read", key=f"notif_{notification['id']}"):
            service.mark_notification_read(user, notification["id"])
            st.rerun()


def communication_history_page(service, user, settings) -> None:
    hero("Communication history", "Email queue, simulation status, provider acceptance, failures, retries, and communication events.")
    if st.button("Process email queue and jobs"):
        st.write(service.process_background_jobs())
        st.rerun()
    history = service.communication_history(user)
    st.subheader("Email messages")
    st.dataframe([{k: m.get(k) for k in ("created_at", "recipient_email", "subject", "template_key", "status", "provider", "attempt_count", "last_error")} for m in history["emails"]], use_container_width=True, hide_index=True)
    st.subheader("Communication events")
    st.dataframe([{k: e.get(k) for k in ("occurred_at", "channel", "recipient", "event_type", "status")} for e in history["events"]], use_container_width=True, hide_index=True)
    if not settings.email_configured:
        st.warning("SMTP is not configured. Messages marked simulated were not delivered.")


def integration_settings_page(service, user, settings) -> None:
    hero("Integration settings", "SMTP, object storage, API clients, webhooks, and external signature provider readiness. Secrets stay in environment variables.")
    st.json(integration_status(settings))
    st.subheader("API clients")
    try:
        clients = service.list_api_clients(user)
        st.dataframe([{k: c.get(k) for k in ("name", "client_key", "status", "scopes", "rate_limit", "last_used_at")} for c in clients], use_container_width=True, hide_index=True)
        with st.form("api_client_form"):
            name = st.text_input("Client name")
            scopes = st.text_input("Scopes, comma separated", value="agreements:read, templates:read")
            submitted = st.form_submit_button("Create API client", type="primary")
        if submitted:
            client = service.create_api_client(user, name, [s.strip() for s in scopes.split(",") if s.strip()])
            st.success("API client created. Copy the secret now; it is shown once.")
            st.code(f"X-API-Key: {client['client_key']}\nX-API-Secret: {client['secret_once']}")
        if clients:
            selected = st.selectbox("Revoke client", clients, format_func=lambda c: c["name"])
            if st.button("Revoke selected client"):
                service.revoke_api_client(user, selected["id"])
                st.success("Client revoked")
                st.rerun()
    except ServiceError as exc:
        st.error(str(exc))
    st.info("Certificate-backed digital signatures and Aadhaar eSign require a contracted provider. This application records configuration readiness and does not fake provider signing.")


def audit_log_page(service, user, settings) -> None:
    hero("Audit log viewer", "Hash-chained audit events for authentication, agreements, signing, administration, and backups.")
    search = st.text_input("Search audit logs")
    try:
        logs = service.audit_logs(user, search)
    except ServiceError as exc:
        st.error(str(exc))
        return
    rows = [{k: log.get(k) for k in ("occurred_at", "actor_email", "action", "entity_type", "entity_id", "event_hash", "previous_hash")} for log in logs]
    st.dataframe(rows, use_container_width=True, hide_index=True)
    if rows:
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        st.download_button("Download audit CSV", buffer.getvalue(), "audit-log.csv", "text/csv")


def backup_page(service, user, settings) -> None:
    hero("Backup administration", "Create a checksum-protected JSON backup export. Production PostgreSQL should also use managed point-in-time recovery.")
    if st.button("Create backup", type="primary"):
        try:
            result = service.backup_export(user)
            st.session_state["backup_result"] = result
            st.success(f"Backup created with SHA-256 {result['checksum']}")
        except ServiceError as exc:
            st.error(str(exc))
    result = st.session_state.get("backup_result")
    if result:
        st.download_button("Download backup ZIP", result["data"], result["file_name"], "application/zip")
    records = service.repo.list("backup_records", organization_id=user["organization_id"])
    st.dataframe([{k: r.get(k) for k in ("created_at", "backup_type", "file_name", "checksum", "size_bytes", "status")} for r in records], use_container_width=True, hide_index=True)
    st.subheader("Restore")
    st.warning("Restore is restricted to Super Administrators and inserts missing records. Restored users must reset passwords.")
    uploaded = st.file_uploader("Backup ZIP", type=["zip"])
    if uploaded and st.button("Restore backup"):
        try:
            st.write(service.restore_backup(user, uploaded.getvalue()))
        except ServiceError as exc:
            st.error(str(exc))


def system_settings_page(service, user, settings) -> None:
    hero("System settings", "Organization policy for location evidence, timezone, jurisdiction, retention, and legal review notice.")
    location_policy = st.selectbox("Location policy", ["optional", "required", "disabled"], index=["optional", "required", "disabled"].index(str(service.get_setting(user["organization_id"], "location_policy", settings.location_policy))))
    timezone = st.text_input("Default timezone", value=str(service.get_setting(user["organization_id"], "default_timezone", settings.default_timezone)))
    jurisdiction = st.text_input("Jurisdiction", value=str(service.get_setting(user["organization_id"], "jurisdiction", "India")))
    retention = st.number_input("Retention days", min_value=30, value=int(service.get_setting(user["organization_id"], "retention_days", 2555)))
    notice = st.text_area("Legal review notice", value=str(service.get_setting(user["organization_id"], "legal_review_notice", "")))
    if st.button("Save settings", type="primary"):
        try:
            service.set_setting(user, "location_policy", location_policy)
            service.set_setting(user, "default_timezone", timezone)
            service.set_setting(user, "jurisdiction", jurisdiction)
            service.set_setting(user, "retention_days", int(retention))
            service.set_setting(user, "legal_review_notice", notice)
            st.success("Settings saved")
        except ServiceError as exc:
            st.error(str(exc))
    st.json({"environment": settings.app_env, "database": "sqlite" if settings.database_url.startswith("sqlite") else "postgresql", "email_configured": settings.email_configured, "production_problems": settings.validate_production()})


def help_center_page(service, user, settings) -> None:
    hero("Help center", "Guides for creating, reviewing, sending, signing, downloading, and administering agreements.")
    topics = {
        "Create an agreement": "Open Template library, preview a template, choose Use, complete relevant fields, preview, and save a draft. Required fields are enforced before review or sending.",
        "Send for signature": "Open Agreement details, choose Recipients & send, add at least one signer, choose Sequential or Parallel, set expiry and reminders, then confirm. The sent version is frozen with a checksum.",
        "Sign an agreement": "Open the secure invitation link, review the frozen version, complete assigned fields, decide on location permission, give electronic signature consent, then draw, upload, or type your signature.",
        "Location evidence": "Location is captured only after browser permission. Policy can be optional, required, or disabled in System settings. Denied, unavailable, and timeout states are recorded without inventing coordinates.",
        "Email simulation": "If SMTP is not configured, emails are marked simulated and invitation links are shown to the sender. Simulated email is not delivered.",
        "Legal review": "Templates are drafting aids, not legal advice. Have qualified counsel review agreements for your jurisdiction, regulated activity, tax, stamp duty, registration, and enforceability.",
        "Troubleshooting": "Check Communication history for email failures, Audit log for workflow events, Integration settings for SMTP readiness, and System settings for production configuration problems.",
    }
    for title, body in topics.items():
        with st.expander(title):
            st.write(body)
