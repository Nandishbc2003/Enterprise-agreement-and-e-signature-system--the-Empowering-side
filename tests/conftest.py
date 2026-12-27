"""Shared fixtures: isolated SQLite database per test, realistic users/agreements."""
from __future__ import annotations

import base64
import io
import os
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import Settings  # noqa: E402
from backend.domain import now_iso  # noqa: E402
from backend.factory import get_service  # noqa: E402

PASSWORD = "StrongPass1!"


@pytest.fixture()
def service(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path}/app.db",
        secret_key="test-secret-key-at-least-32-characters-long",
        jwt_secret="test-jwt-secret-at-least-32-characters-long",
        frontend_url="http://localhost:8501",
    )
    return get_service(settings)


@pytest.fixture()
def admin(service):
    result = service.register_organization("Acme Legal Services", "Admin User", "admin@example.com", PASSWORD, "Super Administrator")
    service.verify_email(result["verification_token"])
    return service.authenticate("admin@example.com", PASSWORD)["user"]


@pytest.fixture()
def make_user(service, admin):
    counter = {"n": 0}

    def _make(role="Agreement Creator", email=None, name=None):
        counter["n"] += 1
        email = email or f"user{counter['n']}@example.com"
        user = service.create_user(admin, name or f"User {counter['n']}", email, PASSWORD, role)
        service.repo.update("users", user["id"], {"email_verified_at": now_iso()})
        return service.public_user(service.repo.get("users", user["id"]))

    return _make


def complete_values(service, user, template, overrides=None):
    fields = {f["field_key"]: f for f in service.list_fields(user)}
    values = {}
    for key in template.get("relevant_fields") or []:
        field = fields.get(key, {})
        field_type = field.get("field_type", "text")
        if key == "agreement_reference_number":
            values[key] = "AGR-TEST-001"
        elif "email" in key:
            values[key] = "person@example.com"
        elif "date" in key:
            values[key] = "2027-12-27" if any(word in key for word in ("expiry", "end", "termination")) else "2026-12-27"
        elif field_type in ("number", "currency", "percentage"):
            values[key] = 1000
        elif field_type == "select":
            values[key] = (field.get("options") or ["Sample"])[0]
        elif field_type == "checkbox":
            values[key] = True
        elif "mobile" in key or "phone" in key:
            values[key] = "+919999999999"
        elif field_type == "time":
            values[key] = "10:00"
        else:
            values[key] = "Sample " + key.replace("_", " ")
    values.update(overrides or {})
    return values


@pytest.fixture()
def agreement_factory(service, admin):
    def _create(user=None, template_name="Mutual NDA", title="Mutual NDA Test", overrides=None):
        user = user or admin
        template = next(t for t in service.list_templates(user) if t["name"] == template_name)
        values = complete_values(service, user, template, overrides)
        return service.create_agreement(user, template["id"], title, values)

    return _create


@pytest.fixture()
def sent_factory(service, admin, agreement_factory):
    def _send(recipients=None, workflow="Sequential", user=None, agreement=None):
        user = user or admin
        agreement = agreement or agreement_factory(user=user)
        recipients = recipients or [{"name": "Signer One", "email": "signer@example.com", "recipient_role": "Signer", "permission": "sign"}]
        result = service.send_agreement(user, agreement["id"], recipients, workflow, "2027-01-15", "Weekly", "Please review and sign")
        return agreement, result

    return _send


def signature_png_bytes():
    image = Image.new("RGBA", (420, 140), (255, 255, 255, 0))
    draw = ImageDraw.Draw(image)
    draw.line([(20, 95), (110, 35), (200, 105), (300, 45), (390, 80)], fill=(20, 30, 90, 255), width=5)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def signature_data_url():
    return "data:image/png;base64," + base64.b64encode(signature_png_bytes()).decode()


@pytest.fixture()
def api_client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/api.db")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-at-least-32-characters-long")
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-at-least-32-characters-long")
    monkeypatch.setenv("APP_ENV", "development")
    pytest.importorskip("fastapi", reason="FastAPI not installed; run pip install -r requirements-dev.txt")
    import importlib

    import backend.main as main

    importlib.reload(main)
    from fastapi.testclient import TestClient

    return TestClient(main.app)
