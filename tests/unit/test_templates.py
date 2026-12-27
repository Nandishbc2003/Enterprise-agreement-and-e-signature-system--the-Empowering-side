"""TC021-TC030 template tests."""
import pytest

from backend.domain import ServiceError
from frontend.components.dynamic_form import field_visible


def test_tc021_load_all_100_templates(service, admin):
    """Objective: load all templates | Preconditions: seeded DB | Input: list templates | Steps: call list_templates | Expected: exactly 100 system templates"""
    templates = service.list_templates(admin)
    assert len(templates) == 100


def test_tc022_verify_template_uniqueness(service, admin):
    """Objective: template uniqueness | Preconditions: seeded DB | Input: template names and slugs | Steps: compare sets | Expected: 100 unique names and slugs"""
    templates = service.list_templates(admin)
    assert len({t["name"] for t in templates}) == 100
    assert len({t["slug"] for t in templates}) == 100


def test_tc023_create_custom_template(service, admin):
    """Objective: create custom template | Preconditions: admin | Input: name, category, body with placeholders | Steps: create template | Expected: custom template stored"""
    template = service.create_template(admin, "Custom Retainer", "Custom", "Retainer", "This {{agreement_title}} is between {{first_party_full_name}} and {{second_party_full_name}}.", ["agreement_title", "first_party_full_name", "second_party_full_name"])
    assert template["name"] == "Custom Retainer"
    assert template["is_system"] is False


def test_tc024_edit_template(service, admin):
    """Objective: edit template | Preconditions: custom template | Input: changed description/body | Steps: update template | Expected: version increments and changes saved"""
    template = service.create_template(admin, "Editable Template", "Custom", "Before", "Body {{agreement_title}}", ["agreement_title"])
    updated = service.update_template(admin, template["id"], {"description": "After", "body": "Updated {{agreement_title}}"})
    assert updated["description"] == "After"
    assert updated["version"] == template["version"] + 1


def test_tc025_preview_template(service, admin):
    """Objective: preview template | Preconditions: Mutual NDA template | Input: party values | Steps: preview | Expected: rendered preview contains values"""
    template = next(t for t in service.list_templates(admin) if t["name"] == "Mutual NDA")
    preview = service.preview_template(admin, template["id"], {"agreement_title": "Mutual NDA", "first_party_full_name": "Asha Rao", "second_party_full_name": "Ravi Menon"})
    assert "Asha Rao" in preview["preview"]
    assert "Ravi Menon" in preview["preview"]


def test_tc026_assign_dynamic_fields(service, admin):
    """Objective: assign dynamic fields | Preconditions: admin | Input: relevant field keys | Steps: create template with fields | Expected: fields stored on template"""
    template = service.create_template(admin, "Field Template", "Custom", "", "{{agreement_title}} {{currency}}", ["agreement_title", "currency"])
    assert template["relevant_fields"] == ["agreement_title", "currency"]


def test_tc027_validate_209_field_definitions(service, admin):
    """Objective: validate 209 fields | Preconditions: seeded DB | Input: list fields | Steps: count and uniqueness check | Expected: 209 unique field keys"""
    fields = service.list_fields(admin)
    assert len(fields) == 209
    assert len({f["field_key"] for f in fields}) == 209


def test_tc028_conditional_field_visibility():
    """Objective: conditional field visibility | Preconditions: dynamic form rules | Input: payment type values | Steps: evaluate visibility | Expected: bank fields only for bank transfer"""
    field = {"field_key": "bank_account_number"}
    assert field_visible(field, {"payment_method": "Bank transfer"}) is True
    assert field_visible(field, {"payment_method": "Cash"}) is False


def test_tc029_required_field_validation(service, admin, agreement_factory):
    """Objective: required field validation | Preconditions: draft missing required values | Input: blank required party fields | Steps: attempt send | Expected: validation error listing missing fields"""
    agreement = agreement_factory(overrides={"first_party_full_name": "", "second_party_full_name": "", "agreement_title": ""})
    with pytest.raises(ServiceError) as exc:
        service.send_agreement(admin, agreement["id"], [{"name": "Signer", "email": "signer@example.com", "recipient_role": "Signer", "permission": "sign"}], "Sequential", "2027-01-15")
    assert "required" in str(exc.value).lower() or "missing" in str(exc.value).lower()


def test_tc030_template_version_history(service, admin):
    """Objective: template version history | Preconditions: custom template edited once | Input: template ID | Steps: get template versions | Expected: at least two versions recorded"""
    template = service.create_template(admin, "Versioned Template", "Custom", "", "Version one {{agreement_title}}", ["agreement_title"])
    service.update_template(admin, template["id"], {"body": "Version two {{agreement_title}}"})
    full = service.get_template(admin, template["id"])
    assert len(full["versions"]) >= 2
