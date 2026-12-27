"""TC061-TC070 permission tests."""
import pytest

from backend.domain import ServiceError
from tests.conftest import PASSWORD


def test_tc061_super_administrator_access(service, admin):
    """Objective: Super Administrator access | Preconditions: super admin | Input: list users and audit logs | Steps: call admin functions | Expected: access granted"""
    assert service.list_users(admin)
    assert isinstance(service.audit_logs(admin), list)


def test_tc062_organization_administrator_access(service, admin, make_user):
    """Objective: Organization Administrator access | Preconditions: org admin user | Input: list users | Steps: call list_users | Expected: organization users returned"""
    org_admin = make_user("Organization Administrator", email="orgadmin@example.com")
    users = service.list_users(org_admin)
    assert any(u["email"] == "orgadmin@example.com" for u in users)


def test_tc063_agreement_creator_permissions(service, admin, make_user, agreement_factory):
    """Objective: Agreement Creator permissions | Preconditions: creator user | Input: create agreement, attempt user admin | Steps: create, list users | Expected: create allowed, admin denied"""
    creator = make_user("Agreement Creator", email="creator@example.com")
    agreement = agreement_factory(user=creator)
    assert agreement["owner_id"] == creator["id"]
    with pytest.raises(ServiceError):
        service.list_users(creator)


def test_tc064_reviewer_permissions(service, admin, make_user, agreement_factory):
    """Objective: Reviewer permissions | Preconditions: agreement submitted to reviewer | Input: pending approvals | Steps: list pending as reviewer | Expected: assigned approval visible"""
    reviewer = make_user("Reviewer", email="reviewer@example.com")
    agreement = agreement_factory()
    service.submit_for_review(admin, agreement["id"], reviewer_email="reviewer@example.com")
    pending = service.pending_approvals(reviewer)
    assert any(item["agreement"]["id"] == agreement["id"] for item in pending)


def test_tc065_approver_permissions(service, admin, make_user, agreement_factory):
    """Objective: Approver permissions | Preconditions: agreement submitted to approver | Input: approve action | Steps: submit to approver, approve | Expected: status Approved"""
    approver = make_user("Approver", email="approver@example.com")
    agreement = agreement_factory()
    service.submit_for_review(admin, agreement["id"], approver_email="approver@example.com")
    updated = service.approval_action(approver, agreement["id"], "approve", "Approved")
    assert updated["status"] == "Approved"
    assert "Approver" in approver["roles"]


def test_tc066_signatory_permissions(service, admin, make_user, sent_factory):
    """Objective: Signatory permissions | Preconditions: signatory user is recipient | Input: signing requests list | Steps: send to signatory, list requests | Expected: assigned request visible"""
    signatory = make_user("Signatory", email="signatory@example.com")
    agreement, sent = sent_factory(recipients=[{"name": "Signatory", "email": "signatory@example.com", "recipient_role": "Signer", "permission": "sign"}])
    requests = service.list_signing_requests(signatory)
    assert any(item["agreement"]["id"] == agreement["id"] for item in requests)


def test_tc067_cross_organization_access_denied(service, admin, agreement_factory):
    """Objective: cross-organization access denied | Preconditions: agreement in org A, creator in org B | Input: org B user reads agreement | Steps: register org B, attempt read | Expected: not found error"""
    agreement = agreement_factory()
    result = service.register_organization("Other Org", "Other Admin", "other@example.com", PASSWORD, "Organization Administrator")
    service.verify_email(result["verification_token"])
    other = service.authenticate("other@example.com", PASSWORD)["user"]
    with pytest.raises(ServiceError):
        service.get_agreement(other, agreement["id"])


def test_tc068_viewer_cannot_edit(service, admin, make_user, agreement_factory):
    """Objective: Viewer cannot edit | Preconditions: agreement shared view-only with viewer | Input: viewer update attempt | Steps: share view, update as viewer | Expected: forbidden error"""
    viewer = make_user("Viewer", email="viewer@example.com")
    agreement = agreement_factory()
    service.share_agreement(admin, agreement["id"], "viewer@example.com", "view")
    assert service.get_agreement(viewer, agreement["id"])["id"] == agreement["id"]
    with pytest.raises(ServiceError):
        service.update_agreement(viewer, agreement["id"], "Viewer edit")


def test_tc069_viewer_cannot_download(service, admin, make_user, agreement_factory):
    """Objective: Viewer cannot download | Preconditions: agreement shared view-only with viewer | Input: viewer PDF download | Steps: share view, generate as viewer | Expected: download forbidden error"""
    viewer = make_user("Viewer", email="viewer@example.com")
    agreement = agreement_factory()
    service.share_agreement(admin, agreement["id"], "viewer@example.com", "view")
    with pytest.raises(ServiceError) as exc:
        service.generate_document(viewer, agreement["id"], "pdf")
    assert exc.value.code == "download_forbidden"


def test_tc070_unauthorized_role_change(service, admin, make_user):
    """Objective: unauthorized role change denied | Preconditions: creator and viewer users | Input: creator changes viewer role | Steps: update user as creator | Expected: forbidden error"""
    creator = make_user("Agreement Creator", email="creator@example.com")
    viewer = make_user("Viewer", email="viewer@example.com")
    with pytest.raises(ServiceError):
        service.update_user(creator, viewer["id"], {"role_name": "Super Administrator"})
