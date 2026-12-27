"""Contacts screen for reusable recipients."""
from __future__ import annotations

import streamlit as st

from backend.domain import ServiceError
from frontend.ui import empty_state, hero


def contacts_page(service, user, settings) -> None:
    hero("Contacts", "Reusable signatories, reviewers, approvers, and viewers for faster recipient selection.")
    search = st.text_input("Search contacts")
    contacts = service.list_contacts(user, search)
    if contacts:
        st.dataframe([{k: c.get(k) for k in ("name", "email", "phone", "company", "designation", "contact_type")} for c in contacts], use_container_width=True, hide_index=True)
    else:
        empty_state("No contacts", "Add your first recipient contact.")
    with st.form("contact_form"):
        cols = st.columns(3)
        name = cols[0].text_input("Name")
        email = cols[1].text_input("Email")
        phone = cols[2].text_input("Phone")
        cols = st.columns(3)
        company = cols[0].text_input("Company")
        designation = cols[1].text_input("Designation")
        contact_type = cols[2].selectbox("Type", ["Signatory", "Reviewer", "Approver", "Viewer", "Client", "Vendor", "Employee"])
        address = st.text_area("Address")
        notes = st.text_area("Notes")
        submitted = st.form_submit_button("Add contact", type="primary")
    if submitted:
        try:
            service.create_contact(user, name, email, phone, company, designation, address, contact_type, notes)
            st.success("Contact added")
            st.rerun()
        except ServiceError as exc:
            st.error(str(exc))
    if contacts:
        selected = st.selectbox("Delete contact", contacts, format_func=lambda c: f"{c['name']} <{c['email']}>")
        if st.button("Delete selected contact"):
            service.delete_contact(user, selected["id"])
            st.success("Contact deleted")
            st.rerun()
