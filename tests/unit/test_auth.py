"""TC001-TC010 authentication tests."""
import pytest

from backend.domain import ServiceError
from tests.conftest import PASSWORD


def test_tc001_valid_user_registration(service):
    """Objective: valid registration | Preconditions: empty isolated DB | Input: organization, name, email, strong password | Steps: register, verify email | Expected: organization and verified user created"""
    result = service.register_organization("Acme", "Admin", "admin@example.com", PASSWORD, "Super Administrator")
    assert result["organization"]["name"] == "Acme"
    assert result["email_simulated"] is True
    verified = service.verify_email(result["verification_token"])
    assert verified["email_verified_at"]


def test_tc002_duplicate_email_registration(service, admin):
    """Objective: duplicate email rejection | Preconditions: admin exists | Input: same email | Steps: register again | Expected: 409 duplicate email error"""
    with pytest.raises(ServiceError) as exc:
        service.register_organization("Other", "Other", "admin@example.com", PASSWORD)
    assert exc.value.status_code == 409


def test_tc003_invalid_email_format(service):
    """Objective: invalid email rejection | Preconditions: empty DB | Input: not-an-email | Steps: register | Expected: validation error"""
    with pytest.raises(ServiceError):
        service.register_organization("Acme", "Admin", "not-an-email", PASSWORD)


def test_tc004_weak_password_rejection(service):
    """Objective: weak password rejection | Preconditions: empty DB | Input: password123 | Steps: register | Expected: password policy error"""
    with pytest.raises(ServiceError):
        service.register_organization("Acme", "Admin", "admin@example.com", "password123")


def test_tc005_successful_login(service, admin):
    """Objective: successful login | Preconditions: verified admin | Input: correct credentials | Steps: authenticate | Expected: session token and user returned"""
    result = service.authenticate("admin@example.com", PASSWORD)
    assert result["session_token"]
    assert result["user"]["email"] == "admin@example.com"


def test_tc006_incorrect_password_rejection(service, admin):
    """Objective: incorrect password rejection | Preconditions: verified admin | Input: wrong password | Steps: authenticate | Expected: authentication error"""
    with pytest.raises(ServiceError):
        service.authenticate("admin@example.com", "WrongPass1!")


def test_tc007_logout_and_session_invalidation(service, admin):
    """Objective: logout invalidates session | Preconditions: active session | Input: session token | Steps: logout, reuse token | Expected: reuse rejected"""
    result = service.authenticate("admin@example.com", PASSWORD)
    service.logout(result["session_token"])
    assert service.user_by_session(result["session_token"]) is None


def test_tc008_password_reset(service, admin):
    """Objective: password reset | Preconditions: verified admin | Input: reset token and new strong password | Steps: request reset, reset, login | Expected: new password works"""
    result = service.request_password_reset("admin@example.com")
    service.reset_password(result["reset_token"], "NewStrong1!")
    assert service.authenticate("admin@example.com", "NewStrong1!")["user"]["email"] == "admin@example.com"


def test_tc009_expired_reset_token(service, admin):
    """Objective: expired reset token rejection | Preconditions: reset token issued | Input: token with past expiry in DB | Steps: expire token, attempt reset | Expected: reset rejected"""
    result = service.request_password_reset("admin@example.com")
    record = service.repo.list("password_reset_tokens")[0]
    service.repo.update("password_reset_tokens", record["id"], {"expires_at": "2020-01-01T00:00:00+00:00"})
    with pytest.raises(ServiceError):
        service.reset_password(result["reset_token"], "NewStrong1!")


def test_tc010_unauthorized_api_access(api_client):
    """Objective: unauthorized API access rejection | Preconditions: API running with isolated DB | Input: GET /api/v1/agreements without token | Steps: call endpoint | Expected: HTTP 401"""
    response = api_client.get("/api/v1/agreements")
    assert response.status_code == 401
