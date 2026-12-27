"""Template library, preview, management, and field configuration screens."""
from __future__ import annotations

import streamlit as st

from backend.domain import ServiceError
from frontend.components.document_preview import document_preview
from frontend.ui import empty_state, hero


def _go(page: str, **state) -> None:
    st.session_state["page"] = page
    for key, value in state.items():
        st.session_state[key] = value
    st.rerun()


def template_library_page(service, user, settings) -> None:
    hero("Template library", "100 distinct editable templates across 10 categories. Preview clauses and dynamic fields before creating an agreement.")
    categories = [""] + sorted({t["category"] for t in service.list_templates(user)})
    cols = st.columns([3, 2, 1, 1])
    search = cols[0].text_input("Search templates", placeholder="NDA, employment, rent, software...")
    category = cols[1].selectbox("Category", categories, format_func=lambda x: x or "All categories")
    favorites = cols[2].checkbox("Favorites")
    page_size = cols[3].selectbox("Per page", [12, 24, 48, 100], index=1)
    templates = service.list_templates(user, search=search, category=category, favorites_only=favorites)
    st.caption(f"{len(templates)} templates found")
    page_count = max(1, (len(templates) + page_size - 1) // page_size)
    page = st.number_input("Page", min_value=1, max_value=page_count, value=1, step=1)
    visible = templates[(page - 1) * page_size: page * page_size]
    if not visible:
        empty_state("No templates match", "Try a different search or category.")
        return
    for start in range(0, len(visible), 3):
        cols = st.columns(3)
        for col, template in zip(cols, visible[start:start + 3]):
            with col:
                st.markdown(f"### {template['name']}")
                st.caption(f"{template['category']} · Version {template['version']} · {'System' if template.get('is_system') else 'Custom'}")
                st.write(template.get("description") or "")
                st.caption(f"{len(template.get('relevant_fields') or [])} dynamic fields · {len(template.get('clauses') or [])} clauses")
                actions = st.columns(3)
                if actions[0].button("Preview", key=f"tpl_preview_{template['id']}"):
                    _go("Template preview", selected_template_id=template["id"])
                if actions[1].button("Use", key=f"tpl_use_{template['id']}", type="primary"):
                    _go("Agreement creation wizard", selected_template_id=template["id"])
                if actions[2].button("★" if template.get("is_favorite") else "☆", key=f"tpl_fav_{template['id']}"):
                    service.toggle_favorite(user, template["id"])
                    st.rerun()


def template_preview_page(service, user, settings) -> None:
    template_id = st.session_state.get("selected_template_id")
    if not template_id:
        empty_state("Select a template", "Open the template library and choose Preview.")
        if st.button("Go to template library"):
            _go("Template library")
        return
    try:
        result = service.preview_template(user, template_id)
    except ServiceError as exc:
        st.error(str(exc))
        return
    template = result["template"]
    hero(template["name"], template.get("description") or "")
    cols = st.columns(4)
    cols[0].metric("Category", template["category"])
    cols[1].metric("Version", template["version"])
    cols[2].metric("Dynamic fields", len(template.get("relevant_fields") or []))
    cols[3].metric("Clauses", len(template.get("clauses") or []))
    st.info(template.get("usage_instructions") or "Review before use.")
    actions = st.columns(4)
    if actions[0].button("Create agreement", type="primary"):
        _go("Agreement creation wizard", selected_template_id=template_id)
    if actions[1].button("Duplicate as custom"):
        try:
            custom = service.create_template(user, template["name"] + " Custom", template["category"], template.get("description") or "", template["body"], template.get("relevant_fields"))
            st.success("Custom template created")
            _go("Template preview", selected_template_id=custom["id"])
        except ServiceError as exc:
            st.error(str(exc))
    actions[2].download_button("Export JSON", service.export_template(user, template_id), "template.json", "application/json")
    if actions[3].button("Back to library"):
        _go("Template library")
    tabs = st.tabs(["Preview", "Clauses", "Dynamic fields", "Version history"])
    with tabs[0]:
        document_preview(template["name"], result["preview"])
    with tabs[1]:
        for clause in template.get("clauses") or []:
            with st.expander(clause["title"]):
                st.write(clause["body"])
    with tabs[2]:
        field_map = {f["field_key"]: f for f in service.list_fields(user)}
        rows = []
        for key in template.get("relevant_fields") or []:
            field = field_map.get(key, {})
            rows.append({"Field": field.get("label", key), "Key": key, "Section": field.get("section"), "Type": field.get("field_type"), "Required": field.get("required")})
        st.dataframe(rows, use_container_width=True, hide_index=True)
    with tabs[3]:
        full = service.get_template(user, template_id)
        st.dataframe([{k: v.get(k) for k in ("version", "name", "change_note", "created_at")} for v in full["versions"]], use_container_width=True, hide_index=True)


def template_management_page(service, user, settings) -> None:
    hero("Template management", "Create, import, export, edit, retire, or delete custom templates. System templates can be duplicated before editing.")
    tabs = st.tabs(["Create custom", "Edit custom", "Import"])
    with tabs[0]:
        with st.form("create_template_form"):
            name = st.text_input("Template name")
            category = st.text_input("Category", value="Custom")
            description = st.text_area("Description")
            body = st.text_area("Template body with {{field_key}} placeholders", height=320)
            fields_text = st.text_input("Relevant field keys, comma separated", value="agreement_title, first_party_full_name, second_party_full_name, agreement_effective_date, governing_law")
            submitted = st.form_submit_button("Create template", type="primary")
        if submitted:
            try:
                template = service.create_template(user, name, category, description, body, [f.strip() for f in fields_text.split(",") if f.strip()])
                st.success("Template created")
                _go("Template preview", selected_template_id=template["id"])
            except ServiceError as exc:
                st.error(str(exc))
    with tabs[1]:
        custom = [t for t in service.list_templates(user) if not t.get("is_system")]
        if not custom:
            empty_state("No custom templates", "Create one or duplicate a system template from its preview.")
        else:
            selected = st.selectbox("Custom template", custom, format_func=lambda t: t["name"])
            with st.form("edit_template_form"):
                name = st.text_input("Name", value=selected["name"])
                category = st.text_input("Category", value=selected["category"])
                description = st.text_area("Description", value=selected.get("description") or "")
                body = st.text_area("Body", value=selected["body"], height=320)
                active = st.checkbox("Active", value=bool(selected.get("is_active")))
                submitted = st.form_submit_button("Save new version", type="primary")
            if submitted:
                try:
                    service.update_template(user, selected["id"], {"name": name, "category": category, "description": description, "body": body, "is_active": active, "status": "Active" if active else "Retired"})
                    st.success("Template updated")
                    st.rerun()
                except ServiceError as exc:
                    st.error(str(exc))
            if st.button("Delete unused custom template"):
                try:
                    service.delete_template(user, selected["id"])
                    st.success("Template deleted")
                    st.rerun()
                except ServiceError as exc:
                    st.error(str(exc))
    with tabs[2]:
        uploaded = st.file_uploader("Import template JSON", type=["json"])
        if uploaded and st.button("Import template", type="primary"):
            try:
                template = service.import_template(user, uploaded.getvalue())
                st.success("Template imported")
                _go("Template preview", selected_template_id=template["id"])
            except ServiceError as exc:
                st.error(str(exc))


def field_configuration_page(service, user, settings) -> None:
    hero("Field configuration", "209 seeded field definitions plus organization custom fields. Configure labels, required status, options, visibility, and order.")
    fields = service.list_fields(user)
    sections = [""] + sorted({f["section"] for f in fields})
    cols = st.columns([2, 2, 1])
    search = cols[0].text_input("Search fields")
    section = cols[1].selectbox("Section", sections, format_func=lambda x: x or "All sections")
    cols[2].metric("Fields", len(fields))
    visible = [f for f in fields if (not section or f["section"] == section) and (not search or search.lower() in (f["label"] + f["field_key"]).lower())]
    st.dataframe([{k: f.get(k) for k in ("sort_order", "field_key", "label", "section", "field_type", "required", "is_sensitive", "is_active")} for f in visible], use_container_width=True, hide_index=True)
    st.subheader("Edit field")
    if visible:
        selected = st.selectbox("Field", visible, format_func=lambda f: f"{f['label']} ({f['field_key']})")
        with st.form("edit_field_form"):
            label = st.text_input("Label", value=selected["label"])
            required = st.checkbox("Required", value=bool(selected.get("required")))
            active = st.checkbox("Active", value=bool(selected.get("is_active", True)))
            default = st.text_input("Default value", value=str(selected.get("default_value") or ""))
            options = st.text_input("Options, comma separated", value=", ".join(selected.get("options") or []))
            submitted = st.form_submit_button("Save field", type="primary")
        if submitted:
            try:
                service.update_field(user, selected["id"], {"label": label, "required": required, "is_active": active, "default_value": default, "options": [o.strip() for o in options.split(",") if o.strip()]})
                st.success("Field updated")
                st.rerun()
            except ServiceError as exc:
                st.error(str(exc))
    st.subheader("Create custom field")
    with st.form("create_field_form"):
        label = st.text_input("New field label")
        section_name = st.text_input("Section", value="Custom")
        field_type = st.selectbox("Type", ["text", "textarea", "email", "phone", "date", "number", "currency", "select", "checkbox", "file"])
        required = st.checkbox("Required")
        submitted = st.form_submit_button("Create field")
    if submitted:
        try:
            service.create_field(user, label, section_name, field_type, required)
            st.success("Field created")
            st.rerun()
        except ServiceError as exc:
            st.error(str(exc))
