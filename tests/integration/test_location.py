"""TC071-TC080 location and consent tests."""
from datetime import datetime, timezone

import pytest

from backend.domain import ServiceError, format_local, validate_location
from tests.conftest import signature_data_url

GRANTED = {"permission_status": "granted", "latitude": 12.9716, "longitude": 77.5946, "accuracy": 12, "timezone": "Asia/Kolkata"}


def test_tc071_location_permission_granted(service, admin, sent_factory):
    """Objective: granted location stored | Preconditions: sent agreement, optional policy | Input: Bengaluru coordinates | Steps: sign with location | Expected: consent granted with coordinates"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    service.sign_agreement(recipient["id"], "draw", True, signature_data_url=signature_data_url(), location=GRANTED)
    locations = service.signing_evidence(admin, recipient["id"])["location"]
    assert locations[0]["consent_status"] == "granted"
    assert locations[0]["latitude"] == 12.9716


def test_tc072_location_permission_denied_optional(service, admin, sent_factory):
    """Objective: denied location allowed when optional | Preconditions: optional policy | Input: denied permission | Steps: sign | Expected: Signed with declined consent record"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    result = service.sign_agreement(recipient["id"], "draw", True, signature_data_url=signature_data_url(), location={"permission_status": "denied", "timezone": "Asia/Kolkata"})
    assert result["status"] == "Signed"
    locations = service.signing_evidence(admin, recipient["id"])["location"]
    assert locations[0]["consent_status"] == "declined"


def test_tc073_location_required_policy(service, admin, sent_factory):
    """Objective: required location policy enforced | Preconditions: location policy required | Input: denied permission | Steps: attempt sign | Expected: location required error"""
    service.set_setting(admin, "location_policy", "required")
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    with pytest.raises(ServiceError) as exc:
        service.sign_agreement(recipient["id"], "draw", True, signature_data_url=signature_data_url(), location={"permission_status": "denied"})
    assert exc.value.code == "location_required"


def test_tc074_invalid_latitude_rejection():
    """Objective: invalid latitude rejection | Preconditions: location validator | Input: latitude 120 | Steps: validate location | Expected: invalid latitude error"""
    with pytest.raises(ServiceError) as exc:
        validate_location({**GRANTED, "latitude": 120}, "optional")
    assert exc.value.code == "invalid_latitude"


def test_tc075_invalid_longitude_rejection():
    """Objective: invalid longitude rejection | Preconditions: location validator | Input: longitude 200 | Steps: validate location | Expected: invalid longitude error"""
    with pytest.raises(ServiceError) as exc:
        validate_location({**GRANTED, "longitude": 200}, "optional")
    assert exc.value.code == "invalid_longitude"


def test_tc076_timezone_conversion():
    """Objective: timezone conversion | Preconditions: fixed UTC moment | Input: 2026-12-27 06:30 UTC, Asia/Kolkata | Steps: format local | Expected: 27 December 2026, 12:00 PM, Sunday"""
    local = format_local(datetime(2026, 12, 27, 6, 30, tzinfo=timezone.utc), "Asia/Kolkata")
    assert local["local_date"] == "27 December 2026"
    assert local["local_time"] == "12:00 PM"
    assert local["weekday"] == "Sunday"


def test_tc077_local_date_time_display(service, admin, sent_factory):
    """Objective: local date/time in signing result | Preconditions: sent agreement | Input: granted location Asia/Kolkata | Steps: sign | Expected: local date, time, weekday, timezone returned"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    result = service.sign_agreement(recipient["id"], "draw", True, signature_data_url=signature_data_url(), location=GRANTED)
    assert result["local"]["local_date"]
    assert result["local"]["local_time"]
    assert result["local"]["weekday"]
    assert result["local"]["timezone"] == "Asia/Kolkata"


def test_tc078_location_accuracy_storage(service, admin, sent_factory):
    """Objective: accuracy stored | Preconditions: sent agreement | Input: accuracy 12 metres | Steps: sign, load evidence | Expected: accuracy 12 stored"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    service.sign_agreement(recipient["id"], "draw", True, signature_data_url=signature_data_url(), location=GRANTED)
    locations = service.signing_evidence(admin, recipient["id"])["location"]
    assert locations[0]["accuracy"] == 12


def test_tc079_location_consent_audit(service, admin, sent_factory):
    """Objective: location consent auditable | Preconditions: signed with location | Input: recipient ID | Steps: load evidence and audit logs | Expected: consent record and signing audit event exist"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    service.sign_agreement(recipient["id"], "draw", True, signature_data_url=signature_data_url(), location=GRANTED)
    assert service.signing_evidence(admin, recipient["id"])["location"]
    assert any(log["action"] == "signing.signed" for log in service.audit_logs(admin))


def test_tc080_location_retention_policy(service, admin, sent_factory):
    """Objective: retention date recorded | Preconditions: signed with location | Input: default retention | Steps: load consent record | Expected: retention_until in future"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    service.sign_agreement(recipient["id"], "draw", True, signature_data_url=signature_data_url(), location=GRANTED)
    locations = service.signing_evidence(admin, recipient["id"])["location"]
    assert locations[0]["retention_until"] > locations[0]["created_at"]
