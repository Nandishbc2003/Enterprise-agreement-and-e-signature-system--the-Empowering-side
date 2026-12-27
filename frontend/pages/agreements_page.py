"""Agreement list, wizard, editor, details, send flow, and approvals."""
from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from backend.domain import ServiceError
from frontend.components.document_preview import document_preview
from frontend.components.dynamic_form import render_dynamic_fields
from frontend.ui import empty_state, hero, status_badge


def _go(page: str, **state) -> None:
    st.session_state["page"] = page
    for key, value in state.items():
        st.session_state[key] = value
    st.rerun()


def _selected_agreement(service, user):
    agreement_id = st.session_state.get("selected_agreement_id")
    if not agreement_id:
        empty_state("Select an agreement", "Open the agreement list and choose an agreement.")
        if st.button("Go to agreement list"):
            _go("Agreement list")
        return None
    try:
        return service.get_agreement(user, agreement_id)
    except ServiceError as exc:
        st.error(str(exc))
        return None


def agreement_list_page(service, user, settings) -> None:
    hero("Agreement list", "Search, filter, and open agreements you own or that were shared with you.")
    cols = st.columns([3, 2, 2, 2])
    search = cols[0].text_input("Search", placeholder="Title or reference")
    scope = cols[1].selectbox("Scope", ["all", "mine", "shared", "pending_signatures", "completed"], format_func=lambda x: x.replace("_", " ").title())
    status = cols[2].selectbox("Status", ["", "Draft", "Pending Review", "Changes Requested", "Approved", "Ready to Send", "Sent", "Viewed", "Partially Signed", "Completed", "Declined", "Expired", "Cancelled", "Archived"], format_func=lambda x: x or "All statuses")
    category = cols[3].text_input("Category contains")
    result = service.list_agreements(user, search=search, status=status, category="", scope=scope, page_size=200)
    agreements = [a for a in result["items"] if not category or category.lower() in a["category"].lower()]
    st.caption(f"{len(agreements)} agreements")
    if not agreements:
        empty_state("No agreements found", "Create a draft from the template library.")
        if st.button("Create agreement", type="primary"):
            _go("Agreement creation wizard")
        return
    for agreement in agreements:
        cols = st.columns([4, 2, 2, 1])
        cols[0].markdown(f"**{agreement['title']}**  \n{agreement['reference_number']} · {agreement['category']}")
        cols[1].markdown(status_badge(agreement["status"]), unsafe_allow_html=True)
        cols[2].caption(f"Updated {str(agreement.get('updated_at') or '')[:16]}")
        if cols[3].button("Open", key=f"agreement_open_{agreement['id']}"):
            _go("Agreement details", selected_agreement_id=agreement["id"])


def agreement_wizard_page(service, user, settings) -> None:
    hero("Agreement creation wizard", "Choose a template, complete relevant dynamic fields, preview, and save a draft. Required fields are enforced before review or sending.")
    templates = service.list_templates(user)
    selected_id = st.session_state.get("selected_template_id")
    index = next((i for i, t in enumerate(templates) if t["id"] == selected_id), 0)
    template = st.selectbox("Template", templates, index=index, format_func=lambda t: f"{t['name']} · {t['category']}")
    st.session_state["selected_template_id"] = template["id"]
    title = st.text_input("Agreement title", value=st.session_state.get("wizard_title", template["name"]))
    st.session_state["wizard_title"] = title
    field_map = {f["field_key"]: f for f in service.list_fields(user)}
    relevant = [field_map[key] for key in template.get("relevant_fields") or [] if key in field_map]
    show_all = st.checkbox("Show all 209 fields")
    fields = service.list_fields(user) if show_all else relevant
    values = render_dynamic_fields(fields, st.session_state.get("wizard_values", {"agreement_title": title}), f"wizard_{template['id']}")
    values["agreement_title"] = title
    st.session_state["wizard_values"] = values
    with st.expander("Live preview"):
        preview = service.preview_template(user, template["id"], values)
        document_preview(title, preview["preview"], height=520)
    cols = st.columns(3)
    if cols[0].button("Save draft", type="primary", use_container_width=True):
        try:
            agreement = service.create_agreement(user, template["id"], title, values)
            st.session_state.pop("wizard_values", None)
            st.success("Draft saved")
            _go("Agreement details", selected_agreement_id=agreement["id"])
        except ServiceError as exc:
            st.error(str(exc))
    if cols[1].button("Clear wizard", use_container_width=True):
        st.session_state.pop("wizard_values", None)
        st.rerun()
    if cols[2].button("Back to templates", use_container_width=True):
        _go("Template library")


def agreement_editor_page(service, user, settings) -> None:
    agreement = _selected_agreement(service, user)
    if not agreement:
        return
    hero("Agreement editor", "Editing an approved or sent agreement creates a new version and requires reapproval or re-signing. Completed agreements are immutable.")
    st.markdown(status_badge(agreement["status"]), unsafe_allow_html=True)
    title = st.text_input("Agreement title", value=agreement["title"])
    template = agreement.get("template") or {}
    field_map = {f["field_key"]: f for f in service.list_fields(user)}
    relevant = [field_map[key] for key in template.get("relevant_fields") or [] if key in field_map]
    show_all = st.checkbox("Show all 209 fields")
    values = render_dynamic_fields(service.list_fields(user) if show_all else relevant, agreement["values"], f"editor_{agreement['id']}_{agreement['version'].get('version_number')}")
    body = st.text_area("Agreement body", value=agreement["version"].get("body") or "", height=420)
    cols = st.columns(5)
    if cols[0].button("Save agreement", type="primary"):
        try:
            updated = service.update_agreement(user, agreement["id"], title, values, body, agreement.get("row_version"))
            st.success(f"Saved version {updated['version']['version_number']}")
            st.rerun()
        except ServiceError as exc:
            st.error(str(exc))
    if cols[1].button("Preview"):
        _go("Agreement preview", selected_agreement_id=agreement["id"])
    if cols[2].button("Duplicate"):
        try:
            copy = service.duplicate_agreement(user, agreement["id"])
            _go("Agreement details", selected_agreement_id=copy["id"])
        except ServiceError as exc:
            st.error(str(exc))
    if cols[3].button("Archive"):
        try:
            service.archive_agreement(user, agreement["id"])
            st.success("Archived")
            st.rerun()
        except ServiceError as exc:
            st.error(str(exc))
    if cols[4].button("Delete draft"):
        try:
            service.delete_agreement(user, agreement["id"])
            st.success("Deleted")
            _go("Agreement list")
        except ServiceError as exc:
            st.error(str(exc))


def agreement_preview_page(service, user, settings) -> None:
    agreement = _selected_agreement(service, user)
    if not agreement:
        return
    hero("Agreement preview", f"{agreement['reference_number']} · Version {agreement['version'].get('version_number')} · Checksum {agreement['version'].get('checksum')}")
    document_preview(agreement["title"], agreement["version"].get("body") or "")
    if st.button("Back to details"):
        _go("Agreement details", selected_agreement_id=agreement["id"])


def agreement_details_page(service, user, settings) -> None:
    agreement = _selected_agreement(service, user)
    if not agreement:
        return
    hero(agreement["title"], f"{agreement['reference_number']} · {agreement['category']} · Version {agreement['version'].get('version_number')}")
    st.markdown(status_badge(agreement["status"]), unsafe_allow_html=True)
    actions = st.columns(6)
    if actions[0].button("Edit"):
        _go("Agreement editor", selected_agreement_id=agreement["id"])
    if actions[1].button("Preview"):
        _go("Agreement preview", selected_agreement_id=agreement["id"])
    if actions[2].button("Recipients & send"):
        _go("Recipient selection", selected_agreement_id=agreement["id"])
    if actions[3].button("Versions"):
        _go("Agreement version history", selected_agreement_id=agreement["id"])
    if actions[4].button("Duplicate"):
        copy = service.duplicate_agreement(user, agreement["id"])
        _go("Agreement details", selected_agreement_id=copy["id"])
    if actions[5].button("Cancel signing"):
        try:
            service.cancel_signing(user, agreement["id"])
            st.success("Signing cancelled")
            st.rerun()
        except ServiceError as exc:
            st.error(str(exc))
    tabs = st.tabs(["Overview", "Document", "Recipients", "Review comments", "Attachments", "Downloads", "History"])
    with tabs[0]:
        cols = st.columns(4)
        cols[0].metric("Status", agreement["status"])
        cols[1].metric("Version", agreement["version"].get("version_number"))
        cols[2].metric("Recipients", len(agreement["recipients"]))
        cols[3].metric("Signatures", len(agreement["signatures"]))
        st.write("**Checksum:**", agreement["version"].get("checksum"))
        st.subheader("Parties")
        st.dataframe([{k: p.get(k) for k in ("party_role", "name", "company_name", "email", "phone")} for p in agreement["parties"]], use_container_width=True, hide_index=True)
        st.subheader("Field values")
        st.dataframe([{"Field": k, "Value": str(v)} for k, v in sorted(agreement["values"].items()) if str(v or "").strip()], use_container_width=True, hide_index=True)
        st.subheader("Submit for review")
        reviewer = st.text_input("Reviewer email", key="reviewer_email")
        approver = st.text_input("Approver email", key="approver_email")
        if st.button("Submit for review"):
            try:
                service.submit_for_review(user, agreement["id"], reviewer, approver)
                st.success("Submitted for review")
                st.rerun()
            except ServiceError as exc:
                st.error(str(exc))
        st.subheader("Share")
        share_email = st.text_input("Share with email")
        permission = st.selectbox("Permission", ["view", "download", "comment", "review", "sign", "edit"])
        if st.button("Share agreement"):
            try:
                service.share_agreement(user, agreement["id"], share_email, permission)
                st.success("Agreement shared")
            except ServiceError as exc:
                st.error(str(exc))
    with tabs[1]:
        document_preview(agreement["title"], agreement["version"].get("body") or "")
    with tabs[2]:
        if not agreement["recipients"]:
            empty_state("No recipients", "Add recipients and send the agreement for signing.")
        for recipient in agreement["recipients"]:
            cols = st.columns([3, 2, 2, 1])
            cols[0].write(f"**{recipient['name']}**  \n{recipient['email']}")
            cols[1].write(f"{recipient['recipient_role']} · {recipient['status']}")
            cols[2].caption(f"Sequence {recipient['sequence_order']} · Signed {recipient.get('signed_at') or '-'}")
            if cols[3].button("Remind", key=f"remind_{recipient['id']}"):
                try:
                    message = service.remind_recipient(user, recipient["id"])
                    st.success(f"Reminder {message['status']}")
                except ServiceError as exc:
                    st.error(str(exc))
    with tabs[3]:
        review_comments_page(service, user, settings, agreement)
    with tabs[4]:
        uploaded = st.file_uploader("Upload attachment", key=f"attachment_{agreement['id']}")
        if uploaded and st.button("Save attachment"):
            try:
                service.upload_attachment(user, agreement["id"], uploaded.name, uploaded.getvalue(), uploaded.type or "application/octet-stream")
                st.success("Attachment saved")
                st.rerun()
            except ServiceError as exc:
                st.error(str(exc))
        for attachment in agreement["attachments"]:
            cols = st.columns([4, 1, 1])
            cols[0].write(attachment["title"])
            if cols[1].button("Download", key=f"att_dl_{attachment['id']}"):
                try:
                    data, file_name, mime = service.download_attachment(user, agreement["id"], attachment["id"])
                    st.download_button("Download file", data, file_name, mime, key=f"att_file_{attachment['id']}")
                except ServiceError as exc:
                    st.error(str(exc))
            if cols[2].button("Delete", key=f"att_del_{attachment['id']}"):
                try:
                    service.delete_attachment(user, agreement["id"], attachment["id"])
                    st.rerun()
                except ServiceError as exc:
                    st.error(str(exc))
    with tabs[5]:
        for fmt in ("pdf", "docx", "txt"):
            if st.button(f"Generate {fmt.upper()}"):
                try:
                    result = service.generate_document(user, agreement["id"], fmt)
                    st.session_state[f"download_{agreement['id']}_{fmt}"] = result
                    st.success(f"Generated with SHA-256 {result['checksum']}")
                except ServiceError as exc:
                    st.error(str(exc))
            result = st.session_state.get(f"download_{agreement['id']}_{fmt}")
            if result:
                st.download_button(f"Download {fmt.upper()}", result["data"], result["file_name"], result["mime_type"], key=f"download_btn_{fmt}")
        if agreement["status"] == "Completed" and st.button("Generate completion certificate"):
            result = service.completion_certificate(user, agreement["id"])
            st.download_button("Download completion certificate", result["data"], result["file_name"], result["mime_type"])
    with tabs[6]:
        history = service.agreement_history(user, agreement["id"])
        st.dataframe([{k: h.get(k) for k in ("occurred_at", "action", "actor_email", "event_hash")} for h in history], use_container_width=True, hide_index=True)


def version_history_page(service, user, settings) -> None:
    agreement = _selected_agreement(service, user)
    if not agreement:
        return
    hero("Agreement version history", "Every material change after approval or sending creates a new version. Frozen versions remain available for evidence.")
    st.dataframe([{k: v.get(k) for k in ("version_number", "title", "status", "checksum", "change_summary", "frozen_at", "created_at")} for v in agreement["versions"]], use_container_width=True, hide_index=True)
    for version in agreement["versions"]:
        with st.expander(f"Version {version['version_number']} · {version['status']}"):
            document_preview(version["title"], version["body"], height=420)


def recipient_selection_page(service, user, settings) -> None:
    agreement = _selected_agreement(service, user)
    if not agreement:
        return
    hero("Recipient selection", "Choose signers, reviewers, approvers, and viewers. Then configure workflow and confirm sending.")
    contacts = service.list_contacts(user)
    if contacts:
        selected_contacts = st.multiselect("Add from contacts", contacts, format_func=lambda c: f"{c['name']} <{c['email']}>")
        if st.button("Add selected contacts"):
            rows = st.session_state.setdefault("recipient_rows", [])
            for contact in selected_contacts:
                if contact["email"] not in [r["email"] for r in rows]:
                    rows.append({"name": contact["name"], "email": contact["email"], "recipient_role": "Signer", "permission": "sign"})
            st.rerun()
    rows = st.session_state.setdefault("recipient_rows", [])
    with st.form("add_recipient_form"):
        cols = st.columns(4)
        name = cols[0].text_input("Recipient name")
        email = cols[1].text_input("Recipient email")
        role = cols[2].selectbox("Role", ["Signer", "Reviewer", "Approver", "Viewer", "Copy Recipient"])
        permission = cols[3].selectbox("Permission", ["sign", "review", "view", "download", "edit"])
        submitted = st.form_submit_button("Add recipient")
    if submitted:
        rows.append({"name": name, "email": email, "recipient_role": role, "permission": permission})
        st.rerun()
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True)
        remove = st.selectbox("Remove recipient", [""] + [r["email"] for r in rows])
        if remove and st.button("Remove selected"):
            st.session_state["recipient_rows"] = [r for r in rows if r["email"] != remove]
            st.rerun()
    else:
        empty_state("No recipients added", "Add at least one signer.")
    st.subheader("Signing workflow configuration")
    workflow = st.radio("Workflow", ["Sequential", "Parallel"], horizontal=True)
    expiry = st.date_input("Expiry date", value=date.today() + timedelta(days=14), min_value=date.today() + timedelta(days=1))
    reminder = st.selectbox("Reminder frequency", ["None", "Daily", "Weekly"])
    message = st.text_area("Message to recipients", value="Please review and sign this agreement.")
    st.session_state["send_config"] = {"workflow": workflow, "expiry": expiry.isoformat(), "reminder": reminder, "message": message}
    if st.button("Continue to confirmation", type="primary"):
        _go("Send agreement confirmation", selected_agreement_id=agreement["id"])


def send_confirmation_page(service, user, settings) -> None:
    agreement = _selected_agreement(service, user)
    if not agreement:
        return
    hero("Send agreement confirmation", "Confirm recipients, workflow, expiry, and frozen document version before sending.")
    rows = st.session_state.get("recipient_rows", [])
    config = st.session_state.get("send_config", {})
    st.write(f"**Agreement:** {agreement['title']}")
    st.write(f"**Version:** {agreement['version'].get('version_number')} · **Checksum:** {agreement['version'].get('checksum')}")
    st.write(f"**Workflow:** {config.get('workflow')} · **Expiry:** {config.get('expiry')} · **Reminders:** {config.get('reminder')}")
    st.dataframe(rows, use_container_width=True, hide_index=True)
    confirm = st.checkbox("I confirm this version is ready to send and recipients are correct")
    if st.button("Send agreement", type="primary", disabled=not confirm):
        try:
            result = service.send_agreement(user, agreement["id"], rows, config.get("workflow", "Sequential"), config.get("expiry"), config.get("reminder", "Weekly"), config.get("message", ""))
            st.success("Agreement sent" if not result["email_simulated"] else "Agreement sent in simulation mode. Email was not delivered because SMTP is not configured.")
            st.subheader("Invitation links")
            for link in result["invitation_links"]:
                st.code(link["link"])
            st.session_state["recipient_rows"] = []
        except ServiceError as exc:
            st.error(str(exc))


def pending_approvals_page(service, user, settings) -> None:
    hero("Pending approvals", "Review agreements assigned to you and approve, reject, or request changes.")
    pending = service.pending_approvals(user)
    if not pending:
        empty_state("No pending approvals", "Assigned reviews will appear here.")
        return
    for item in pending:
        agreement = item["agreement"]
        st.markdown(f"### {agreement['title']}")
        st.caption(f"{agreement['reference_number']} · Step {item['step']['step_order']} · {item['step']['approver_email']}")
        comments = st.text_area("Comments", key=f"approval_comment_{agreement['id']}")
        cols = st.columns(4)
        for col, action, label in [(cols[0], "approve", "Approve"), (cols[1], "reject", "Reject"), (cols[2], "request_changes", "Request changes")]:
            if col.button(label, key=f"approval_{action}_{agreement['id']}"):
                try:
                    service.approval_action(user, agreement["id"], action, comments)
                    st.success("Approval updated")
                    st.rerun()
                except ServiceError as exc:
                    st.error(str(exc))
        if cols[3].button("Open", key=f"approval_open_{agreement['id']}"):
            _go("Agreement details", selected_agreement_id=agreement["id"])


def review_comments_page(service, user, settings, agreement=None) -> None:
    if agreement is None:
        agreement = _selected_agreement(service, user)
        if not agreement:
            return
        hero("Review comments", "Internal and external comments for the selected agreement.")
    for comment in agreement["comments"]:
        st.markdown(f"**{comment.get('author_email')}** · {comment.get('visibility')} · {str(comment.get('created_at') or '')[:16]}")
        st.write(comment["comment"])
        st.divider()
    comment = st.text_area("Add comment", key=f"comment_{agreement['id']}")
    visibility = st.selectbox("Visibility", ["internal", "review", "external"], key=f"comment_vis_{agreement['id']}")
    if st.button("Add comment", key=f"comment_btn_{agreement['id']}"):
        try:
            service.add_comment(user, agreement["id"], comment, visibility)
            st.success("Comment added")
            st.rerun()
        except ServiceError as exc:
            st.error(str(exc))
