"""TC081-TC090 communication tests."""
import pytest

from backend.domain import ServiceError
from tests.conftest import signature_data_url


def test_tc081_signature_request_email(service, admin, sent_factory):
    """Objective: signature request email queued/simulated | Preconditions: SMTP not configured | Input: send agreement | Steps: send, inspect communications | Expected: simulated signature_request email, clearly not delivered"""
    agreement, sent = sent_factory()
    history = service.communication_history(admin)
    emails = [e for e in history["emails"] if e["template_key"] == "signature_request"]
    assert emails
    assert emails[0]["status"] == "simulated"
    assert sent["email_simulated"] is True


def test_tc082_reminder_email(service, admin, sent_factory):
    """Objective: reminder email | Preconditions: sent agreement | Input: manual reminder | Steps: remind recipient | Expected: signature_reminder email recorded"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    service.remind_recipient(admin, recipient["id"])
    history = service.communication_history(admin)
    assert any(e["template_key"] == "signature_reminder" for e in history["emails"])


def test_tc083_completion_email(service, admin, sent_factory):
    """Objective: completion email | Preconditions: sent agreement | Input: valid signature | Steps: sign, inspect communications | Expected: agreement_completed email recorded"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    service.sign_agreement(recipient["id"], "draw", True, signature_data_url=signature_data_url())
    history = service.communication_history(admin)
    assert any(e["template_key"] == "agreement_completed" for e in history["emails"])


def test_tc084_decline_email(service, admin, sent_factory):
    """Objective: decline email | Preconditions: sent agreement | Input: decline reason | Steps: decline, inspect communications | Expected: agreement_declined email recorded"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    service.decline_signing(recipient["id"], "Not accepted")
    history = service.communication_history(admin)
    assert any(e["template_key"] == "agreement_declined" for e in history["emails"])


def test_tc085_in_app_notification(service, admin, sent_factory):
    """Objective: in-app notification | Preconditions: admin owner | Input: recipient declines | Steps: decline, list admin notifications | Expected: decline notification visible"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    service.decline_signing(recipient["id"], "Not accepted")
    notifications = service.list_notifications(admin)
    assert any("declined" in n["title"].lower() for n in notifications)


def test_tc086_mark_notification_read(service, admin, sent_factory):
    """Objective: mark notification read | Preconditions: unread notification | Input: notification ID | Steps: mark read | Expected: is_read True"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    service.decline_signing(recipient["id"], "Not accepted")
    notification = service.list_notifications(admin)[0]
    updated = service.mark_notification_read(admin, notification["id"])
    assert updated["is_read"] is True


def test_tc087_email_queue_retry(service, admin):
    """Objective: email queue retry bookkeeping | Preconditions: queued email, SMTP unconfigured | Input: process queue | Steps: queue, process | Expected: simulated status and attempt count incremented"""
    message = service.queue_email(admin["organization_id"], "person@example.com", "Person", "welcome", {"message": "Hello", "action_url": "http://localhost:8501"})
    result = service.process_email_queue()
    assert result["simulated"] >= 1
    stored = service.repo.get("email_messages", message["id"])
    assert stored["status"] == "simulated"
    assert stored["attempt_count"] >= 1


def test_tc088_invalid_recipient_email(service, admin, agreement_factory):
    """Objective: invalid recipient email rejection | Preconditions: draft agreement | Input: invalid signer email | Steps: attempt send | Expected: validation error"""
    agreement = agreement_factory()
    with pytest.raises(ServiceError):
        service.send_agreement(admin, agreement["id"], [{"name": "Bad", "email": "not-an-email", "recipient_role": "Signer", "permission": "sign"}], "Sequential", "2027-01-15")


def test_tc089_duplicate_recipient_prevention(service, admin, agreement_factory):
    """Objective: duplicate recipient prevention | Preconditions: draft agreement | Input: same email twice | Steps: attempt send | Expected: duplicate recipient error"""
    agreement = agreement_factory()
    recipients = [
        {"name": "One", "email": "same@example.com", "recipient_role": "Signer", "permission": "sign"},
        {"name": "Two", "email": "same@example.com", "recipient_role": "Signer", "permission": "sign"},
    ]
    with pytest.raises(ServiceError) as exc:
        service.send_agreement(admin, agreement["id"], recipients, "Parallel", "2027-01-15")
    assert exc.value.code == "duplicate_recipient"


def test_tc090_communication_history(service, admin, sent_factory):
    """Objective: communication history | Preconditions: sent agreement | Input: admin actor | Steps: load history | Expected: emails and events recorded"""
    agreement, sent = sent_factory()
    history = service.communication_history(admin)
    assert history["emails"]
    assert history["events"]
