"""Dynamic form rendering for the 209 field definitions."""
from __future__ import annotations
from datetime import date, datetime

CONDITIONAL_RULES = {
    "bank_account_number": {"field": "payment_method", "equals": "Bank transfer"},
    "bank_name": {"field": "payment_method", "equals": "Bank transfer"},
    "bank_ifsc_code": {"field": "payment_method", "equals": "Bank transfer"},
    "upi_id": {"field": "payment_method", "equals": "UPI"},
    "third_party_name": {"field": "third_party_role", "not_empty": True},
    "property_address": {"field": "property_or_asset_name", "not_empty": True},
}


def field_visible(field, values):
    """Return True when a dynamic field should be shown for current values."""
    condition = field.get("visibility") or {}
    if not condition.get("field"):
        condition = CONDITIONAL_RULES.get(field.get("field_key"), {})
    key = condition.get("field")
    if not key:
        return True
    actual = str(values.get(key) or "")
    if "equals" in condition:
        return actual == str(condition["equals"])
    if "in" in condition:
        return actual in [str(v) for v in condition["in"]]
    if condition.get("not_empty"):
        return bool(actual)
    return True

_visible = field_visible


def _parse_date(value):
    if isinstance(value, date):
        return value
    try:
        return datetime.fromisoformat(str(value)[:10]).date()
    except Exception:
        return None

def render_dynamic_fields(fields, values, key_prefix, max_fields=None):
    import streamlit as st

    result = dict(values or {})
    visible = [f for f in fields if f.get("is_active", True) and field_visible(f, result)]
    if max_fields:
        visible = visible[:max_fields]
    sections = {}
    for field in visible:
        sections.setdefault(field["section"], []).append(field)
    for section, section_fields in sections.items():
        with st.expander(section, expanded=section in ("Agreement information", "First party information", "Second party information", "Financial information")):
            columns = st.columns(2)
            for index, field in enumerate(section_fields):
                key = field["field_key"]
                label = field["label"] + (" *" if field.get("required") else "")
                widget_key = f"{key_prefix}_{key}"
                current = result.get(key, field.get("default_value") or "")
                with columns[index % 2]:
                    field_type = field.get("field_type") or "text"
                    if field_type in ("signature", "initials"):
                        st.info(f"{label}: captured during signing")
                    elif field_type == "textarea":
                        result[key] = st.text_area(label, value=str(current or ""), key=widget_key, height=110)
                    elif field_type in ("select", "radio"):
                        options = [""] + list(field.get("options") or [])
                        selected = str(current or "")
                        result[key] = st.selectbox(label, options, index=options.index(selected) if selected in options else 0, key=widget_key)
                    elif field_type == "multiselect":
                        options = list(field.get("options") or [])
                        default = current if isinstance(current, list) else [v.strip() for v in str(current or "").split(",") if v.strip() in options]
                        result[key] = st.multiselect(label, options, default=default, key=widget_key)
                    elif field_type == "checkbox":
                        result[key] = st.checkbox(label, value=bool(current) and str(current).lower() not in ("false", "0", "no"), key=widget_key)
                    elif field_type == "date":
                        chosen = st.date_input(label, value=_parse_date(current), key=widget_key)
                        result[key] = chosen.isoformat() if chosen else ""
                    elif field_type in ("number", "currency", "percentage"):
                        try:
                            number = float(current or 0)
                        except Exception:
                            number = 0.0
                        result[key] = st.number_input(label, value=number, key=widget_key, format="%.2f")
                    elif field_type == "file":
                        uploaded = st.file_uploader(label, key=widget_key)
                        result[key] = uploaded.name if uploaded else str(current or "")
                    else:
                        placeholder = "2026-12-27T10:30:00+05:30" if field_type == "datetime" else "10:30" if field_type == "time" else ""
                        result[key] = st.text_input(label, value=str(current or ""), key=widget_key, placeholder=placeholder)
    return result
