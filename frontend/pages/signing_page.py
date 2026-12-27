"""Recipient signing portal and signature capture tabs."""
from __future__ import annotations

import streamlit as st

from backend.domain import ServiceError
from frontend.components.document_preview import document_preview
from frontend.components.geolocation import geolocation
from frontend.components.signature_pad import signature_pad
from frontend.ui import empty_state, hero, status_badge


def _go(page: str, **state) -> None:
    st.session_state["page"] = page
    for key, value in state.items():
        st.session_state[key] = value
    st.rerun()


def signing_portal_page(service, user, settings) -> None:
    hero("Recipient signing portal", "Review the frozen agreement version, complete assigned fields, consent, and sign by drawing, uploading, or typing.")
    token = st.session_state.get("sign_token") or st.query_params.get("sign_token")
    recipient_id = st.session_state.get("selected_recipient_id")
    if not token and not recipient_id:
        requests = service.list_signing_requests(user) if user else []
        if not requests:
            empty_state("No signing requests", "Open a secure invitation link or ask the sender to send an agreement to your email.")
            return
        for item in requests:
            agreement = item["agreement"]
            recipient = item["recipient"]
            cols = st.columns([4, 2, 1])
            cols[0].markdown(f"**{agreement['title']}**  \n{agreement['reference_number']} · {recipient['recipient_role']}")
            cols[1].markdown(status_badge(recipient["status"]), unsafe_allow_html=True)
            if cols[2].button("Open", key=f"sign_open_{recipient['id']}"):
                _go("Recipient signing portal", selected_recipient_id=recipient["id"])
        return
    try:
        context = service.signing_context(recipient_id=recipient_id, token=token, actor=user)
    except ServiceError as exc:
        st.error(str(exc))
        return
    recipient = context["recipient"]
    agreement = context["agreement"]
    version = context["version"]
    st.markdown(f"### {agreement['title']}")
    st.caption(f"Recipient: {recipient['name']} <{recipient['email']}> · Role: {recipient['recipient_role']} · Status: {recipient['status']}")
    st.caption(f"Frozen version {version.get('version_number')} · SHA-256 {version.get('checksum')} · Expires {context['request'].get('expires_at') if context.get('request') else '-'}")
    if recipient["status"] == "Signed":
        signing_completion_page(service, user, settings, context)
        return
    document_preview(agreement["title"], version.get("body") or "", height=520)
    st.subheader("Assigned fields")
    field_values = dict(recipient.get("field_values") or {})
    for field in context["assigned_fields"]:
        key = field["field_key"]
        if key == "signature":
            continue
        field_values[key] = st.text_input(field["label"], value=str(field_values.get(key) or ""), key=f"assigned_{recipient['id']}_{key}")
    if st.button("Save assigned fields"):
        try:
            service.recipient_save_fields(recipient["id"], field_values, token=token, actor=user)
            st.success("Assigned fields saved")
        except ServiceError as exc:
            st.error(str(exc))
    st.subheader("Location consent")
    st.write(f"Organization location policy: **{context['location_policy']}**. Coordinates are stored only with browser permission and used as signing evidence.")
    location = geolocation(key=f"geo_{recipient['id']}")
    if location:
        st.session_state[f"location_{recipient['id']}"] = location
        st.info(f"Location status: {location.get('permission_status')} · Timezone: {location.get('timezone')}")
    location = st.session_state.get(f"location_{recipient['id']}", location)
    consent = st.checkbox("I consent to sign electronically and agree that my electronic signature is intended to sign this agreement")
    tabs = st.tabs(["Signature drawing tab", "Signature image upload tab", "Typed signature tab"])
    signature_data = None
    upload_bytes = None
    typed_name = None
    font_name = "Script"
    method = st.radio("Signature method", ["draw", "upload", "typed"], format_func=lambda x: {"draw": "Draw", "upload": "Upload image", "typed": "Type"}[x], horizontal=True)
    with tabs[0]:
        drawn = signature_pad(key=f"pad_{recipient['id']}")
        if drawn:
            st.session_state[f"drawn_{recipient['id']}"] = drawn
            st.success(f"Signature captured with {drawn.get('strokes')} stroke(s). Clear or undo inside the pad if needed.")
        signature_data = (st.session_state.get(f"drawn_{recipient['id']}") or {}).get("data_url")
    with tabs[1]:
        uploaded = st.file_uploader("Upload PNG or JPEG signature", type=["png", "jpg", "jpeg"], key=f"sig_upload_{recipient['id']}")
        if uploaded:
            upload_bytes = uploaded.getvalue()
            st.image(upload_bytes, caption="Uploaded signature preview", width=320)
    with tabs[2]:
        typed_name = st.text_input("Type your full legal name", value=recipient["name"], key=f"typed_{recipient['id']}")
        font_name = st.selectbox("Typed signature style", ["Script", "Serif", "Sans"], key=f"font_{recipient['id']}")
        st.markdown(f"<div style='font-size:42px; font-family: cursive; border:1px solid #d8e0f3; border-radius:16px; padding:18px; background:white'>{typed_name}</div>", unsafe_allow_html=True)
    cols = st.columns(3)
    if cols[0].button("Sign agreement", type="primary", use_container_width=True):
        try:
            result = service.sign_agreement(
                recipient["id"], method, consent,
                signature_data_url=signature_data,
                upload_bytes=upload_bytes,
                typed_name=typed_name,
                font_name=font_name,
                location=location,
                field_values=field_values,
                token=token,
                actor=user,
                user_agent="Streamlit browser",
            )
            st.session_state["signing_result"] = result
            _go("Signing completion screen", selected_recipient_id=recipient["id"])
        except ServiceError as exc:
            st.error(str(exc))
    with cols[1]:
        reason = st.text_input("Decline reason", key=f"decline_reason_{recipient['id']}")
        if st.button("Decline", use_container_width=True):
            try:
                service.decline_signing(recipient["id"], reason, token=token, actor=user)
                st.warning("Agreement declined")
                st.rerun()
            except ServiceError as exc:
                st.error(str(exc))
    with cols[2]:
        comment = st.text_input("Requested changes", key=f"changes_{recipient['id']}")
        if st.button("Request changes", use_container_width=True):
            try:
                service.recipient_request_changes(recipient["id"], comment, token=token, actor=user)
                st.success("Changes requested")
            except ServiceError as exc:
                st.error(str(exc))


def signing_completion_page(service, user, settings, context=None) -> None:
    hero("Signing completion screen", "Your signature and evidence record have been stored.")
    result = st.session_state.get("signing_result") or {}
    if result:
        st.success(f"Signed at {result.get('signed_at')} · Agreement status: {result.get('agreement_status')}")
        local = result.get("local") or {}
        if local:
            st.write(f"Local signing time: **{local.get('local_date')} {local.get('local_time')} {local.get('weekday')} ({local.get('timezone')})**")
    recipient_id = st.session_state.get("selected_recipient_id")
    if recipient_id and user:
        try:
            evidence = service.signing_evidence(user, recipient_id)
            st.subheader("Evidence")
            st.dataframe([{k: e.get(k) for k in ("signed_at_utc", "timezone", "document_checksum", "event_hash")} for e in evidence["evidence"]], use_container_width=True, hide_index=True)
            st.subheader("Location consent record")
            st.dataframe([{k: loc.get(k) for k in ("permission_status", "latitude", "longitude", "accuracy", "timezone", "captured_at")} for loc in evidence["location"]], use_container_width=True, hide_index=True)
        except ServiceError as exc:
            st.info(str(exc))
    if st.button("Back to dashboard", type="primary"):
        _go("Main dashboard")
