"""TC051-TC060 workflow tests."""
import pytest

from backend.domain import ServiceError
from tests.conftest import PASSWORD, signature_data_url


def _two_signers():
    return [
        {"name": "Signer One", "email": "one@example.com", "recipient_role": "Signer", "permission": "sign"},
        {"name": "Signer Two", "email": "two@example.com", "recipient_role": "Signer", "permission": "sign"},
    ]


def test_tc051_sequential_signing_order(service, admin, sent_factory):
    """Objective: sequential order enforced | Preconditions: sent to two signers sequentially | Input: second signer signs first | Steps: attempt out-of-order sign | Expected: waiting for previous signer error"""
    agreement, sent = sent_factory(recipients=_two_signers(), workflow="Sequential")
    second = sent["recipients"][1]
    with pytest.raises(ServiceError) as exc:
        service.sign_agreement(second["id"], "draw", True, signature_data_url=signature_data_url())
    assert exc.value.code == "waiting_for_previous_signer"


def test_tc052_parallel_signing(service, admin, sent_factory):
    """Objective: parallel signing allowed | Preconditions: sent to two signers in parallel | Input: second signer signs first | Steps: sign second, then first | Expected: Partially Signed then Completed"""
    agreement, sent = sent_factory(recipients=_two_signers(), workflow="Parallel")
    first, second = sent["recipients"]
    result = service.sign_agreement(second["id"], "draw", True, signature_data_url=signature_data_url())
    assert result["agreement_status"] == "Partially Signed"
    result = service.sign_agreement(first["id"], "draw", True, signature_data_url=signature_data_url())
    assert result["agreement_status"] == "Completed"


def test_tc053_reviewer_approval(service, admin, agreement_factory, make_user):
    """Objective: reviewer approval | Preconditions: draft submitted to reviewer | Input: approve action | Steps: submit, approve as reviewer | Expected: status Approved"""
    reviewer = make_user("Reviewer", email="reviewer@example.com")
    agreement = agreement_factory()
    service.submit_for_review(admin, agreement["id"], reviewer_email="reviewer@example.com")
    updated = service.approval_action(reviewer, agreement["id"], "approve", "Looks good")
    assert updated["status"] == "Approved"


def test_tc054_reviewer_rejection(service, admin, agreement_factory, make_user):
    """Objective: reviewer rejection | Preconditions: draft submitted to reviewer | Input: reject action with comment | Steps: submit, reject | Expected: status Changes Requested"""
    reviewer = make_user("Reviewer", email="reviewer@example.com")
    agreement = agreement_factory()
    service.submit_for_review(admin, agreement["id"], reviewer_email="reviewer@example.com")
    updated = service.approval_action(reviewer, agreement["id"], "reject", "Clause 4 is unacceptable")
    assert updated["status"] == "Changes Requested"


def test_tc055_request_changes(service, admin, sent_factory):
    """Objective: recipient requests changes | Preconditions: sent agreement | Input: change comment | Steps: request changes | Expected: status Changes Requested and comment stored"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    assert service.recipient_request_changes(recipient["id"], "Please change payment terms") is True
    loaded = service.get_agreement(admin, agreement["id"])
    assert loaded["status"] == "Changes Requested"
    assert any("payment terms" in c["comment"] for c in loaded["comments"])


def test_tc056_decline_agreement(service, admin, sent_factory):
    """Objective: decline agreement | Preconditions: sent agreement | Input: decline reason | Steps: decline | Expected: recipient and agreement Declined"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    assert service.decline_signing(recipient["id"], "Terms not accepted") is True
    assert service.get_agreement(admin, agreement["id"])["status"] == "Declined"


def test_tc057_cancel_signing_request(service, admin, sent_factory):
    """Objective: cancel signing request | Preconditions: sent agreement | Input: cancel by owner | Steps: cancel signing | Expected: status Cancelled"""
    agreement, sent = sent_factory()
    assert service.cancel_signing(admin, agreement["id"]) is True
    assert service.get_agreement(admin, agreement["id"])["status"] == "Cancelled"


def test_tc058_expired_signing_link(service, admin, sent_factory):
    """Objective: expired signing link rejection | Preconditions: sent agreement | Input: token expiry moved to past | Steps: open signing context | Expected: 410 signing expired error"""
    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    service.repo.update("signing_recipients", recipient["id"], {"token_expires_at": "2020-01-01T00:00:00+00:00"})
    with pytest.raises(ServiceError) as exc:
        service.signing_context(recipient_id=recipient["id"])
    assert exc.value.status_code == 410


def test_tc059_completion_after_all_signatures(service, admin, sent_factory):
    """Objective: completion after all signatures | Preconditions: two sequential signers | Input: both sign in order | Steps: sign first, sign second | Expected: Completed and certificate available"""
    agreement, sent = sent_factory(recipients=_two_signers(), workflow="Sequential")
    first, second = sent["recipients"]
    service.sign_agreement(first["id"], "draw", True, signature_data_url=signature_data_url())
    result = service.sign_agreement(second["id"], "draw", True, signature_data_url=signature_data_url())
    assert result["agreement_status"] == "Completed"
    certificate = service.completion_certificate(admin, agreement["id"])
    assert certificate["data"].startswith(b"%PDF")


def test_tc060_material_change_new_version(service, admin, sent_factory):
    """Objective: material change creates new version | Preconditions: sent agreement version 1 | Input: changed purpose | Steps: update agreement | Expected: version 2, status Draft, prior request cancelled"""
    agreement, sent = sent_factory()
    updated = service.update_agreement(admin, agreement["id"], values={"purpose_of_agreement": "Materially changed purpose"})
    assert updated["version"]["version_number"] == 2
    assert updated["status"] == "Draft"
    requests = service.repo.list("signing_requests", agreement_id=agreement["id"])
    assert requests[0]["status"] == "Cancelled"
