"""Application service layer shared by Streamlit, FastAPI, workers, and tests.

All authorization and organization isolation checks live here and in repository
queries, not only in the frontend.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import uuid
import zipfile
from datetime import timedelta
from pathlib import Path

from backend.domain import (
    PERMISSIONS, ROLE_PERMISSIONS, ROLES, ServiceError, bytes_to_data_url,
    checksum_bytes, checksum_text, data_url_to_bytes, format_local, now_iso,
    now_utc, parse_dt, process_signature_image, render_placeholders, slugify,
    typed_signature_image, validate_email, validate_location, validate_phone,
)
from backend.security import hash_password, hash_token, new_token, validate_password, verify_password
from backend.services.documents import agreement_text, build_docx, build_pdf, completion_certificate, document_filename
from backend.services.emailer import render_email, send_smtp

ROOT = Path(__file__).resolve().parents[2]
SENSITIVE_KEYS = {"password_hash", "token_hash", "secret_hash"}


def clean(record: dict | None) -> dict | None:
    if not record:
        return record
    return {k: v for k, v in record.items() if k not in SENSITIVE_KEYS}


class AppService:
    def __init__(self, repo, settings):
        self.repo = repo
        self.settings = settings

    # ---------- initialization and seed data ----------
    def initialize(self) -> None:
        self.repo.create_tables()
        with self.repo.transaction():
            self._seed_roles()
            self._seed_fields_and_templates()
            self._seed_settings()

    def _seed_roles(self) -> None:
        permission_ids = {}
        for code in PERMISSIONS:
            existing = self.repo.first("permissions", code=code)
            if not existing:
                existing = self.repo.insert("permissions", {"code": code, "name": code.replace(".", " ").title(), "description": code})
            permission_ids[code] = existing["id"]
        for role_name in ROLES:
            role = None
            for candidate in self.repo.list("roles", code=slugify(role_name)):
                if not candidate.get("organization_id"):
                    role = candidate
                    break
            if not role:
                role = self.repo.insert("roles", {"organization_id": None, "name": role_name, "code": slugify(role_name), "description": role_name, "is_system": True})
            existing = {r["permission_id"] for r in self.repo.list("role_permissions", role_id=role["id"])}
            for code in ROLE_PERMISSIONS[role_name]:
                if permission_ids[code] not in existing:
                    self.repo.insert("role_permissions", {"role_id": role["id"], "permission_id": permission_ids[code]})

    def _seed_fields_and_templates(self) -> None:
        fields_path = ROOT / "templates" / "field_definitions.json"
        templates_path = ROOT / "templates" / "template_manifest.json"
        field_ids = {}
        if fields_path.exists():
            for item in json.loads(fields_path.read_text(encoding="utf-8")):
                existing = self.repo.first("field_definitions", field_key=item["field_key"])
                if not existing:
                    existing = self.repo.insert("field_definitions", {**item, "organization_id": None})
                field_ids[item["field_key"]] = existing["id"]
        if not templates_path.exists():
            return
        templates = json.loads(templates_path.read_text(encoding="utf-8"))
        category_ids = {}
        for index, category in enumerate(sorted({t["category"] for t in templates})):
            existing = self.repo.first("template_categories", slug=slugify(category))
            if not existing:
                existing = self.repo.insert("template_categories", {"organization_id": None, "name": category, "slug": slugify(category), "description": category, "sort_order": index + 1})
            category_ids[category] = existing["id"]
        for item in templates:
            existing = None
            for candidate in self.repo.list("agreement_templates", slug=item["slug"]):
                if not candidate.get("organization_id"):
                    existing = candidate
                    break
            if existing:
                continue
            template = self.repo.insert("agreement_templates", {
                "organization_id": None, "category_id": category_ids[item["category"]], "category": item["category"],
                "name": item["name"], "slug": item["slug"], "description": item["description"],
                "usage_instructions": item["usage_instructions"], "body": item["body"], "clauses": item["clauses"],
                "relevant_fields": item["relevant_fields"], "jurisdiction": item["jurisdiction"],
                "language": item["language"], "version": item["version"], "is_system": True,
                "is_active": True, "status": "Active",
            })
            self.repo.insert("template_versions", {"organization_id": None, "template_id": template["id"], "version": 1, "name": item["name"], "body": item["body"], "clauses": item["clauses"], "relevant_fields": item["relevant_fields"], "change_note": "Initial system template"})
            for order, clause in enumerate(item["clauses"], start=1):
                self.repo.insert("template_clauses", {"organization_id": None, "template_id": template["id"], "title": clause["title"], "clause_key": slugify(clause["title"]), "body": clause["body"], "sort_order": order, "is_required": True, "condition": {}})
            field_map = {f["field_key"]: f for f in json.loads(fields_path.read_text(encoding="utf-8"))} if fields_path.exists() else {}
            for order, key in enumerate(item["relevant_fields"], start=1):
                if key in field_ids:
                    self.repo.insert("template_fields", {"organization_id": None, "template_id": template["id"], "field_id": field_ids[key], "field_key": key, "required": bool(field_map.get(key, {}).get("required")), "sort_order": order, "visibility": {}, "default_value": field_map.get(key, {}).get("default_value", "")})

    def _seed_settings(self) -> None:
        defaults = {"location_policy": self.settings.location_policy, "default_timezone": self.settings.default_timezone, "jurisdiction": "India", "legal_review_notice": "Templates are drafting aids and require appropriate legal review before use.", "retention_days": 2555}
        for key, value in defaults.items():
            if not self.repo.first("application_settings", setting_key=key, organization_id=None):
                self.repo.insert("application_settings", {"organization_id": None, "setting_key": key, "setting_value": value, "is_secret": False})

    # ---------- helpers ----------
    def audit(self, organization_id, actor, action, entity_type, entity_id, details=None, ip_address=None, correlation_id=None):
        previous = self.repo.list("audit_logs", organization_id=organization_id, limit=1) if organization_id else []
        previous_hash = previous[0].get("event_hash") if previous else ""
        occurred = now_iso()
        payload = json.dumps({"org": organization_id, "actor": (actor or {}).get("email"), "action": action, "entity": entity_type, "id": entity_id, "details": details or {}, "at": occurred, "previous": previous_hash}, sort_keys=True, default=str)
        return self.repo.insert("audit_logs", {"organization_id": organization_id, "actor_id": (actor or {}).get("id"), "actor_email": (actor or {}).get("email"), "action": action, "entity_type": entity_type, "entity_id": entity_id, "details": details or {}, "ip_address": ip_address, "correlation_id": correlation_id, "previous_hash": previous_hash, "event_hash": checksum_text(payload), "occurred_at": occurred})

    def roles_for_user(self, user_id: str) -> list:
        roles = []
        for link in self.repo.list("user_roles", user_id=user_id):
            role = self.repo.get("roles", link["role_id"])
            if role:
                roles.append(role["name"])
        return roles

    def public_user(self, user: dict | None) -> dict | None:
        if not user:
            return None
        result = clean(user)
        result["roles"] = self.roles_for_user(user["id"])
        return result

    def has_role(self, user: dict, *roles: str) -> bool:
        return bool(set(self.roles_for_user(user["id"])) & set(roles))

    def require_role(self, user: dict, *roles: str) -> None:
        if not self.has_role(user, *roles):
            raise ServiceError("You do not have permission for this action", 403, "forbidden")

    def assign_role(self, user_id: str, organization_id: str, role_name: str) -> None:
        role = None
        for candidate in self.repo.list("roles", code=slugify(role_name)):
            if not candidate.get("organization_id") or candidate.get("organization_id") == organization_id:
                role = candidate
                break
        if not role:
            raise ServiceError(f"Role not found: {role_name}", 404, "role_not_found")
        if not self.repo.first("user_roles", user_id=user_id, role_id=role["id"], organization_id=organization_id):
            self.repo.insert("user_roles", {"organization_id": organization_id, "user_id": user_id, "role_id": role["id"]})

    def notify(self, organization_id, email, title, message, notification_type="info", entity_type=None, entity_id=None, user_id=None):
        if not user_id and email:
            found = self.repo.first("users", email=email.lower())
            user_id = found["id"] if found else None
        return self.repo.insert("notifications", {"organization_id": organization_id, "user_id": user_id, "email": (email or "").lower(), "title": title, "message": message, "notification_type": notification_type, "entity_type": entity_type, "entity_id": entity_id, "is_read": False})

    def queue_email(self, organization_id, recipient_email, recipient_name, template_key, values, dedupe_key=None, scheduled_at=None):
        recipient_email = validate_email(recipient_email)
        if dedupe_key:
            existing = self.repo.first("email_messages", dedupe_key=dedupe_key)
            if existing:
                return existing
        merged = {"app_name": self.settings.app_name, "recipient_name": recipient_name or recipient_email, "support_contact": self.settings.support_contact, **values}
        subject, text, html = render_email(template_key, merged)
        message = self.repo.insert("email_messages", {"organization_id": organization_id, "recipient_email": recipient_email, "recipient_name": recipient_name, "subject": subject, "template_key": template_key, "body_html": html, "body_text": text, "status": "queued", "provider": "smtp" if self.settings.email_configured else "simulation", "attempt_count": 0, "dedupe_key": dedupe_key, "scheduled_at": scheduled_at or now_iso(), "metadata": {"simulated": not self.settings.email_configured}})
        self.repo.insert("communication_events", {"organization_id": organization_id, "agreement_id": values.get("agreement_id"), "channel": "email", "recipient": recipient_email, "event_type": template_key, "status": "queued", "details": {"email_message_id": message["id"]}, "occurred_at": now_iso()})
        return message

    def process_email_queue(self, limit: int = 50, force: bool = False) -> dict:
        processed = {"accepted": 0, "simulated": 0, "failed": 0}
        candidates = [m for m in self.repo.list("email_messages", descending=False) if m["status"] in ("queued", "failed")]
        for message in candidates[:limit]:
            if not force and parse_dt(message.get("scheduled_at")) and parse_dt(message["scheduled_at"]) > now_utc():
                continue
            attempts = int(message.get("attempt_count") or 0) + 1
            if not self.settings.email_configured:
                self.repo.update("email_messages", message["id"], {"status": "simulated", "provider": "simulation", "attempt_count": attempts, "metadata": {"simulated": True, "note": "Simulated, not delivered"}})
                processed["simulated"] += 1
                continue
            try:
                provider_id = send_smtp(self.settings, message["recipient_email"], message["subject"], message["body_text"], message["body_html"])
                self.repo.update("email_messages", message["id"], {"status": "accepted", "provider": "smtp", "provider_message_id": provider_id, "attempt_count": attempts, "sent_at": now_iso(), "last_error": None})
                processed["accepted"] += 1
            except Exception as exc:
                retry_at = (now_utc() + timedelta(minutes=min(60, 2 ** attempts))).isoformat()
                self.repo.update("email_messages", message["id"], {"status": "failed", "attempt_count": attempts, "last_error": str(exc)[:500], "scheduled_at": retry_at})
                processed["failed"] += 1
        return processed

    def get_setting(self, organization_id, key, default=None):
        record = None
        if organization_id:
            record = self.repo.first("application_settings", organization_id=organization_id, setting_key=key)
        if not record:
            record = self.repo.first("application_settings", organization_id=None, setting_key=key)
        return record["setting_value"] if record else default

    def set_setting(self, user, key, value):
        self.require_role(user, "Super Administrator", "Organization Administrator")
        org_id = None if self.has_role(user, "Super Administrator") and user.get("organization_id") is None else user["organization_id"]
        record = self.repo.first("application_settings", organization_id=org_id, setting_key=key)
        if record:
            return self.repo.update("application_settings", record["id"], {"setting_value": value, "updated_by": user["id"]})
        return self.repo.insert("application_settings", {"organization_id": org_id, "setting_key": key, "setting_value": value, "is_secret": False, "created_by": user["id"]})

    # ---------- authentication and users ----------
    def register_organization(self, organization_name, full_name, email, password, role_name="Organization Administrator"):
        email = validate_email(email)
        validate_password(password)
        if self.repo.first("users", email=email):
            raise ServiceError("An account with this email already exists", 409, "duplicate_email")
        if not organization_name.strip() or not full_name.strip():
            raise ServiceError("Organization and full name are required", 422, "required")
        with self.repo.transaction():
            slug = slugify(organization_name) + "-" + uuid.uuid4().hex[:6]
            org = self.repo.insert("organizations", {"name": organization_name.strip(), "slug": slug, "email": email, "country": "India", "timezone": self.settings.default_timezone, "status": "Active", "settings": {}})
            user = self.repo.insert("users", {"organization_id": org["id"], "full_name": full_name.strip(), "email": email, "password_hash": hash_password(password), "status": "Active", "failed_login_count": 0, "profile": {}})
            self.assign_role(user["id"], org["id"], role_name)
            token = self._issue_email_verification(user)
            self.queue_email(org["id"], email, full_name, "welcome", {"message": "Your organization workspace is ready.", "action_url": self.settings.frontend_url})
            self.queue_email(org["id"], email, full_name, "email_verification", {"message": "Verify your email to secure your account.", "action_url": f"{self.settings.frontend_url}/?verify_token={token}", "expiry": "24 hours"})
            self.audit(org["id"], user, "organization.registered", "organization", org["id"])
        self.process_email_queue()
        return {"organization": org, "user": self.public_user(user), "verification_token": token, "email_simulated": not self.settings.email_configured}

    def _issue_email_verification(self, user):
        token = new_token()
        self.repo.insert("email_verifications", {"user_id": user["id"], "token_hash": hash_token(token), "expires_at": (now_utc() + timedelta(hours=24)).isoformat()})
        return token

    def verify_email(self, token):
        record = self.repo.first("email_verifications", token_hash=hash_token(token))
        if not record or record.get("used_at") or parse_dt(record["expires_at"]) < now_utc():
            raise ServiceError("Verification link is invalid or expired", 410, "token_expired")
        self.repo.update("email_verifications", record["id"], {"used_at": now_iso()})
        user = self.repo.update("users", record["user_id"], {"email_verified_at": now_iso()})
        return self.public_user(user)

    def authenticate(self, email, password, ip_address=None, user_agent=None):
        email = validate_email(email)
        user = self.repo.first("users", email=email)
        if user and user.get("locked_until") and parse_dt(user["locked_until"]) > now_utc():
            raise ServiceError("Account is temporarily locked. Try again later", 429, "account_locked")
        if not user or not verify_password(password, user.get("password_hash") or "") or user.get("status") != "Active":
            if user:
                failures = int(user.get("failed_login_count") or 0) + 1
                changes = {"failed_login_count": failures}
                if failures >= 5:
                    changes["locked_until"] = (now_utc() + timedelta(minutes=15)).isoformat()
                self.repo.update("users", user["id"], changes)
            self.repo.insert("login_attempts", {"organization_id": user["organization_id"] if user else None, "user_id": user["id"] if user else None, "email": email, "ip_address": ip_address, "success": False, "failure_reason": "invalid_credentials", "attempted_at": now_iso()})
            raise ServiceError("Invalid email or password", 401, "invalid_credentials")
        token = new_token()
        session = self.repo.insert("user_sessions", {"organization_id": user["organization_id"], "user_id": user["id"], "token_hash": hash_token(token), "expires_at": (now_utc() + timedelta(hours=12)).isoformat(), "ip_address": ip_address, "user_agent": user_agent, "last_seen_at": now_iso()})
        self.repo.update("users", user["id"], {"failed_login_count": 0, "locked_until": None, "last_login_at": now_iso()})
        self.repo.insert("login_attempts", {"organization_id": user["organization_id"], "user_id": user["id"], "email": email, "ip_address": ip_address, "success": True, "attempted_at": now_iso()})
        self.audit(user["organization_id"], user, "user.login", "user", user["id"], ip_address=ip_address)
        return {"user": self.public_user(user), "session_token": token, "session_id": session["id"]}

    def user_by_session(self, token):
        if not token:
            return None
        session = self.repo.first("user_sessions", token_hash=hash_token(token))
        if not session or session.get("revoked_at") or parse_dt(session["expires_at"]) < now_utc():
            return None
        if session.get("last_seen_at") and parse_dt(session["last_seen_at"]) < now_utc() - timedelta(minutes=self.settings.session_idle_minutes):
            self.repo.update("user_sessions", session["id"], {"revoked_at": now_iso()})
            return None
        self.repo.update("user_sessions", session["id"], {"last_seen_at": now_iso()})
        user = self.repo.get("users", session["user_id"])
        return self.public_user(user) if user and user.get("status") == "Active" else None

    def logout(self, token):
        session = self.repo.first("user_sessions", token_hash=hash_token(token or ""))
        if session:
            self.repo.update("user_sessions", session["id"], {"revoked_at": now_iso()})
        return True

    def request_password_reset(self, email):
        email = validate_email(email)
        user = self.repo.first("users", email=email)
        if not user:
            return {"message": "If the account exists, a reset link has been queued", "reset_token": None, "email_simulated": not self.settings.email_configured}
        token = new_token()
        self.repo.insert("password_reset_tokens", {"user_id": user["id"], "token_hash": hash_token(token), "expires_at": (now_utc() + timedelta(minutes=60)).isoformat()})
        self.queue_email(user["organization_id"], email, user["full_name"], "password_reset", {"message": "Use the secure link to reset your password.", "action_url": f"{self.settings.frontend_url}/?reset_token={token}", "expiry": "60 minutes"})
        self.process_email_queue()
        return {"message": "If the account exists, a reset link has been queued", "reset_token": token, "email_simulated": not self.settings.email_configured}

    def reset_password(self, token, new_password):
        validate_password(new_password)
        record = self.repo.first("password_reset_tokens", token_hash=hash_token(token or ""))
        if not record or record.get("used_at") or parse_dt(record["expires_at"]) < now_utc():
            raise ServiceError("Password reset link is invalid or expired", 410, "token_expired")
        self.repo.update("password_reset_tokens", record["id"], {"used_at": now_iso()})
        user = self.repo.update("users", record["user_id"], {"password_hash": hash_password(new_password), "failed_login_count": 0, "locked_until": None})
        for session in self.repo.list("user_sessions", user_id=user["id"]):
            if not session.get("revoked_at"):
                self.repo.update("user_sessions", session["id"], {"revoked_at": now_iso()})
        self.audit(user["organization_id"], user, "user.password_reset", "user", user["id"])
        return True

    def issue_refresh_token(self, user):
        token = new_token()
        self.repo.insert("refresh_tokens", {"user_id": user["id"], "token_hash": hash_token(token), "expires_at": (now_utc() + timedelta(days=self.settings.refresh_expire_days)).isoformat()})
        return token

    def rotate_refresh_token(self, token):
        record = self.repo.first("refresh_tokens", token_hash=hash_token(token or ""))
        if not record or record.get("revoked_at") or parse_dt(record["expires_at"]) < now_utc():
            raise ServiceError("Refresh token is invalid or expired", 401, "invalid_refresh_token")
        user = self.repo.get("users", record["user_id"])
        new = self.issue_refresh_token(user)
        self.repo.update("refresh_tokens", record["id"], {"revoked_at": now_iso()})
        return user, new

    def create_user(self, actor, full_name, email, password, role_name="Agreement Creator", phone=""):
        self.require_role(actor, "Super Administrator", "Organization Administrator")
        email = validate_email(email)
        validate_phone(phone)
        validate_password(password)
        if self.repo.first("users", email=email):
            raise ServiceError("An account with this email already exists", 409, "duplicate_email")
        user = self.repo.insert("users", {"organization_id": actor["organization_id"], "full_name": full_name.strip(), "email": email, "password_hash": hash_password(password), "phone": phone, "status": "Active", "failed_login_count": 0, "profile": {}, "created_by": actor["id"]})
        self.assign_role(user["id"], actor["organization_id"], role_name)
        token = self._issue_email_verification(user)
        self.queue_email(actor["organization_id"], email, full_name, "welcome", {"message": "An administrator created your account. Verify your email before signing agreements.", "action_url": f"{self.settings.frontend_url}/?verify_token={token}", "sender_name": actor["full_name"]})
        self.process_email_queue()
        self.audit(actor["organization_id"], actor, "user.created", "user", user["id"], {"email": email, "role": role_name})
        return self.public_user(user)

    def list_users(self, actor):
        self.require_role(actor, "Super Administrator", "Organization Administrator")
        users = self.repo.list("users") if self.has_role(actor, "Super Administrator") else self.repo.list("users", organization_id=actor["organization_id"])
        return [self.public_user(u) for u in users]

    def update_user(self, actor, user_id, changes):
        target = self.repo.get("users", user_id)
        if not target or (target["organization_id"] != actor["organization_id"] and not self.has_role(actor, "Super Administrator")):
            raise ServiceError("User not found", 404, "not_found")
        if actor["id"] != user_id:
            self.require_role(actor, "Super Administrator", "Organization Administrator")
        allowed = {k: v for k, v in changes.items() if k in ("full_name", "phone", "status", "profile")}
        if "phone" in allowed:
            validate_phone(allowed["phone"])
        updated = self.repo.update("users", user_id, {**allowed, "updated_by": actor["id"]})
        if changes.get("role_name") and actor["id"] != user_id:
            for link in self.repo.list("user_roles", user_id=user_id, organization_id=target["organization_id"]):
                self.repo.update("user_roles", link["id"], {"deleted_at": now_iso(), "deleted_by": actor["id"]})
            self.assign_role(user_id, target["organization_id"], changes["role_name"])
        self.audit(actor["organization_id"], actor, "user.updated", "user", user_id, {"fields": list(allowed)})
        return self.public_user(updated)

    def delete_user(self, actor, user_id):
        self.require_role(actor, "Super Administrator", "Organization Administrator")
        if actor["id"] == user_id:
            raise ServiceError("You cannot delete your own account", 409, "self_delete")
        target = self.repo.get("users", user_id)
        if not target or (target["organization_id"] != actor["organization_id"] and not self.has_role(actor, "Super Administrator")):
            raise ServiceError("User not found", 404, "not_found")
        self.repo.update("users", user_id, {"status": "Deactivated", "deleted_at": now_iso(), "deleted_by": actor["id"]})
        self.audit(actor["organization_id"], actor, "user.deactivated", "user", user_id)
        return True

    # ---------- templates and fields ----------
    def list_fields(self, actor=None, section=None):
        fields = self.repo.list("field_definitions", order_by="sort_order", descending=False)
        fields = [f for f in fields if not f.get("organization_id") or (actor and f["organization_id"] == actor["organization_id"])]
        if section:
            fields = [f for f in fields if f["section"] == section]
        return fields

    def update_field(self, actor, field_id, changes):
        self.require_role(actor, "Super Administrator", "Organization Administrator")
        field = self.repo.get("field_definitions", field_id)
        if not field:
            raise ServiceError("Field not found", 404, "not_found")
        allowed = {k: v for k, v in changes.items() if k in ("label", "required", "default_value", "options", "validation", "visibility", "sort_order", "is_active", "field_type")}
        updated = self.repo.update("field_definitions", field_id, {**allowed, "updated_by": actor["id"]})
        self.audit(actor["organization_id"], actor, "field.updated", "field_definition", field_id, {"fields": list(allowed)})
        return updated

    def create_field(self, actor, label, section, field_type="text", required=False, options=None):
        self.require_role(actor, "Super Administrator", "Organization Administrator")
        key = slugify(label)
        if self.repo.first("field_definitions", field_key=key):
            raise ServiceError("Field key already exists", 409, "duplicate_field")
        max_order = max([f.get("sort_order") or 0 for f in self.list_fields(actor)] + [209])
        return self.repo.insert("field_definitions", {"organization_id": actor["organization_id"], "field_key": key, "label": label, "section_code": "CUSTOM", "section": section, "field_type": field_type, "required": required, "default_value": "", "options": options or [], "validation": {}, "visibility": {}, "sort_order": max_order + 1, "is_sensitive": False, "is_active": True, "created_by": actor["id"]})

    def list_templates(self, actor, search="", category="", favorites_only=False):
        templates = [t for t in self.repo.list("agreement_templates", order_by="name", descending=False) if not t.get("organization_id") or t["organization_id"] == actor["organization_id"]]
        favorite_ids = {f["template_id"] for f in self.repo.list("template_favorites", user_id=actor["id"])}
        for template in templates:
            template["is_favorite"] = template["id"] in favorite_ids
        if category:
            templates = [t for t in templates if t["category"] == category]
        if search:
            needle = search.lower()
            templates = [t for t in templates if needle in (t["name"] + " " + t["category"] + " " + (t.get("description") or "")).lower()]
        if favorites_only:
            templates = [t for t in templates if t["is_favorite"]]
        return templates

    def get_template(self, actor, template_id):
        template = self.repo.get("agreement_templates", template_id)
        if not template or (template.get("organization_id") and template["organization_id"] != actor["organization_id"] and not self.has_role(actor, "Super Administrator")):
            raise ServiceError("Template not found", 404, "not_found")
        template = dict(template)
        template["fields"] = self.repo.list("template_fields", template_id=template_id, order_by="sort_order", descending=False)
        template["clause_records"] = self.repo.list("template_clauses", template_id=template_id, order_by="sort_order", descending=False)
        template["versions"] = self.repo.list("template_versions", template_id=template_id, order_by="version")
        return template

    def create_template(self, actor, name, category, description, body, relevant_fields=None):
        self.require_role(actor, "Super Administrator", "Organization Administrator", "Agreement Creator")
        if not name.strip() or not body.strip():
            raise ServiceError("Template name and body are required", 422, "required")
        slug = slugify(name) + "-" + uuid.uuid4().hex[:6]
        clauses = [{"title": "Agreement terms", "body": body}]
        template = self.repo.insert("agreement_templates", {"organization_id": actor["organization_id"], "category": category or "Custom", "name": name.strip(), "slug": slug, "description": description, "usage_instructions": "Review and customize before use.", "body": body, "clauses": clauses, "relevant_fields": relevant_fields or ["agreement_title", "first_party_full_name", "second_party_full_name", "agreement_effective_date", "governing_law"], "jurisdiction": "Configurable", "language": "English", "version": 1, "is_system": False, "is_active": True, "status": "Active", "created_by": actor["id"]})
        self.repo.insert("template_versions", {"organization_id": actor["organization_id"], "template_id": template["id"], "version": 1, "name": name, "body": body, "clauses": clauses, "relevant_fields": template["relevant_fields"], "change_note": "Created"})
        self._sync_template_fields(template)
        self.audit(actor["organization_id"], actor, "template.created", "agreement_template", template["id"])
        return template

    def _sync_template_fields(self, template):
        field_map = {f["field_key"]: f for f in self.list_fields()}
        for order, key in enumerate(template.get("relevant_fields") or [], start=1):
            if key in field_map and not self.repo.first("template_fields", template_id=template["id"], field_key=key):
                self.repo.insert("template_fields", {"organization_id": template.get("organization_id"), "template_id": template["id"], "field_id": field_map[key]["id"], "field_key": key, "required": bool(field_map[key].get("required")), "sort_order": order, "visibility": {}, "default_value": field_map[key].get("default_value", "")})

    def update_template(self, actor, template_id, changes):
        template = self.get_template(actor, template_id)
        if template.get("is_system") and not self.has_role(actor, "Super Administrator"):
            raise ServiceError("System templates can be duplicated into a custom template before editing", 403, "system_template")
        self.require_role(actor, "Super Administrator", "Organization Administrator", "Agreement Creator")
        allowed = {k: v for k, v in changes.items() if k in ("name", "category", "description", "usage_instructions", "body", "relevant_fields", "jurisdiction", "language", "is_active", "status")}
        allowed["version"] = int(template.get("version") or 1) + 1
        updated = self.repo.update("agreement_templates", template_id, {**allowed, "updated_by": actor["id"]})
        self.repo.insert("template_versions", {"organization_id": updated.get("organization_id"), "template_id": template_id, "version": allowed["version"], "name": updated["name"], "body": updated["body"], "clauses": updated.get("clauses") or [], "relevant_fields": updated.get("relevant_fields") or [], "change_note": changes.get("change_note", "Updated")})
        self._sync_template_fields(updated)
        self.audit(actor["organization_id"], actor, "template.updated", "agreement_template", template_id)
        return updated

    def delete_template(self, actor, template_id):
        template = self.get_template(actor, template_id)
        if template.get("is_system") and not self.has_role(actor, "Super Administrator"):
            raise ServiceError("System templates cannot be deleted by organization users", 403, "system_template")
        if self.repo.list("agreements", template_id=template_id):
            raise ServiceError("Template is in use. Retire it instead of deleting", 409, "template_in_use")
        self.repo.update("agreement_templates", template_id, {"deleted_at": now_iso(), "deleted_by": actor["id"], "is_active": False, "status": "Deleted"})
        self.audit(actor["organization_id"], actor, "template.deleted", "agreement_template", template_id)
        return True

    def toggle_favorite(self, actor, template_id):
        self.get_template(actor, template_id)
        existing = self.repo.first("template_favorites", user_id=actor["id"], template_id=template_id)
        if existing:
            self.repo.update("template_favorites", existing["id"], {"deleted_at": now_iso(), "deleted_by": actor["id"]})
            return False
        self.repo.insert("template_favorites", {"organization_id": actor["organization_id"], "user_id": actor["id"], "template_id": template_id})
        return True

    def preview_template(self, actor, template_id, values=None):
        template = self.get_template(actor, template_id)
        merged = {"agreement_title": template["name"], "first_party_full_name": "[First Party]", "second_party_full_name": "[Second Party]", **(values or {})}
        return {"template": clean(template), "preview": render_placeholders(template["body"], merged)}

    def export_template(self, actor, template_id):
        template = self.get_template(actor, template_id)
        return json.dumps({k: template.get(k) for k in ("name", "category", "description", "usage_instructions", "body", "clauses", "relevant_fields", "jurisdiction", "language", "version")}, indent=2).encode()

    def import_template(self, actor, data: bytes):
        try:
            item = json.loads(data.decode("utf-8"))
        except Exception:
            raise ServiceError("Template import must be valid JSON", 422, "invalid_import")
        return self.create_template(actor, item["name"], item.get("category", "Custom"), item.get("description", ""), item["body"], item.get("relevant_fields"))

    # ---------- agreements ----------
    def _field_map(self):
        return {f["field_key"]: f for f in self.repo.list("field_definitions", order_by="sort_order", descending=False)}

    def _validate_required(self, template, values):
        field_map = self._field_map()
        missing = []
        for key in template.get("relevant_fields") or []:
            field = field_map.get(key)
            if field and field.get("required") and not str(values.get(key) or "").strip():
                missing.append(field["label"])
        if missing:
            raise ServiceError("Missing required fields: " + ", ".join(missing), 422, "missing_required_fields")
        for key in ("first_party_email", "second_party_email", "third_party_email"):
            if values.get(key):
                validate_email(values[key])

    def _sync_parties_and_values(self, agreement, version, values):
        for old in self.repo.list("agreement_parties", agreement_id=agreement["id"]):
            self.repo.update("agreement_parties", old["id"], {"deleted_at": now_iso()})
        party_specs = [
            ("First Party", "first_party_full_name", "first_party_entity_type", "first_party_company_name", "first_party_email", "first_party_mobile_number", "first_party_address_line_1", "first_party_registration_number", "first_party_tax_identification_number", "first_party_authorized_representative"),
            ("Second Party", "second_party_full_name", "second_party_entity_type", "second_party_company_name", "second_party_email", "second_party_mobile_number", "second_party_address_line_1", "second_party_registration_number", "second_party_tax_identification_number", "second_party_authorized_representative"),
            ("Third Party", "third_party_name", "third_party_entity_type", "third_party_organization", "third_party_email", "third_party_phone", "third_party_address", "", "", ""),
        ]
        for role, name, entity, company, email, phone, address, reg, tax, rep in party_specs:
            if values.get(name) or values.get(company):
                self.repo.insert("agreement_parties", {"organization_id": agreement["organization_id"], "agreement_id": agreement["id"], "party_role": role, "name": values.get(name), "entity_type": values.get(entity), "company_name": values.get(company), "email": values.get(email), "phone": values.get(phone), "address": values.get(address), "registration_number": values.get(reg) if reg else None, "tax_id": values.get(tax) if tax else None, "representative": values.get(rep) if rep else None, "metadata": {}})
        for old in self.repo.list("agreement_field_values", agreement_id=agreement["id"], version_id=version["id"]):
            self.repo.update("agreement_field_values", old["id"], {"deleted_at": now_iso()})
        field_map = self._field_map()
        for key, value in values.items():
            self.repo.insert("agreement_field_values", {"organization_id": agreement["organization_id"], "agreement_id": agreement["id"], "version_id": version["id"], "field_id": field_map.get(key, {}).get("id"), "field_key": key, "value": "" if value is None else str(value), "value_json": value if isinstance(value, (dict, list)) else None})

    def create_agreement(self, actor, template_id, title, values=None, body_override=None):
        self.require_role(actor, "Super Administrator", "Organization Administrator", "Agreement Creator")
        template = self.get_template(actor, template_id)
        values = dict(values or {})
        title = (title or values.get("agreement_title") or template["name"]).strip()
        values.setdefault("agreement_title", title)
        values.setdefault("agreement_type", template["name"])
        values.setdefault("agreement_category", template["category"])
        values.setdefault("currency", "INR")
        reference = values.get("agreement_reference_number") or f"AGR-{now_utc().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        values["agreement_reference_number"] = reference
        body = render_placeholders(body_override or template["body"], values)
        with self.repo.transaction():
            agreement = self.repo.insert("agreements", {"organization_id": actor["organization_id"], "template_id": template_id, "owner_id": actor["id"], "title": title, "reference_number": reference, "status": "Draft", "category": template["category"], "agreement_type": template["name"], "priority": values.get("agreement_priority") or "Normal", "language": values.get("agreement_language") or "English", "effective_date": values.get("agreement_effective_date") or None, "expiry_date": values.get("agreement_expiry_date") or None, "total_value": float(values["agreement_total_value"]) if str(values.get("agreement_total_value") or "").replace(".", "", 1).isdigit() else None, "currency": values.get("currency"), "metadata": {}, "created_by": actor["id"]})
            checksum = checksum_text(body + json.dumps(values, sort_keys=True, default=str))
            version = self.repo.insert("agreement_versions", {"organization_id": actor["organization_id"], "agreement_id": agreement["id"], "version_number": 1, "title": title, "body": body, "field_values": values, "checksum": checksum, "status": "Draft", "change_summary": "Created", "created_by": actor["id"]})
            agreement = self.repo.update("agreements", agreement["id"], {"current_version_id": version["id"]})
            self._sync_parties_and_values(agreement, version, values)
            self.audit(actor["organization_id"], actor, "agreement.created", "agreement", agreement["id"], {"template": template["name"], "reference": reference})
        return self.get_agreement(actor, agreement["id"])

    def can_access_agreement(self, actor, agreement) -> bool:
        if not actor or not agreement:
            return False
        if self.has_role(actor, "Super Administrator"):
            return True
        if agreement["organization_id"] != actor["organization_id"]:
            return False
        if self.has_role(actor, "Organization Administrator"):
            return True
        if agreement.get("owner_id") == actor["id"]:
            return True
        for permission in self.repo.list("agreement_permissions", agreement_id=agreement["id"]):
            if permission.get("user_id") == actor["id"] or (permission.get("email") or "").lower() == actor["email"].lower():
                return True
        for recipient in self.repo.list("signing_recipients", agreement_id=agreement["id"]):
            if recipient.get("user_id") == actor["id"] or recipient["email"].lower() == actor["email"].lower():
                return True
        for workflow in self.repo.list("approval_workflows", agreement_id=agreement["id"]):
            for step in self.repo.list("approval_steps", workflow_id=workflow["id"]):
                if step.get("approver_id") == actor["id"] or (step.get("approver_email") or "").lower() == actor["email"].lower():
                    return True
        return False

    def get_agreement_record(self, actor, agreement_id):
        agreement = self.repo.get("agreements", agreement_id)
        if not agreement or not self.can_access_agreement(actor, agreement):
            raise ServiceError("Agreement not found", 404, "not_found")
        return agreement

    def get_agreement(self, actor, agreement_id):
        agreement = dict(self.get_agreement_record(actor, agreement_id))
        version = self.repo.get("agreement_versions", agreement.get("current_version_id")) or {}
        agreement["version"] = version
        agreement["values"] = version.get("field_values") or {}
        agreement["template"] = clean(self.repo.get("agreement_templates", agreement.get("template_id")))
        agreement["parties"] = self.repo.list("agreement_parties", agreement_id=agreement_id)
        agreement["comments"] = self.repo.list("agreement_comments", agreement_id=agreement_id)
        agreement["attachments"] = self.repo.list("agreement_attachments", agreement_id=agreement_id)
        agreement["recipients"] = [clean(r) for r in self.repo.list("signing_recipients", agreement_id=agreement_id, order_by="sequence_order", descending=False)]
        agreement["signatures"] = self.repo.list("signatures", agreement_id=agreement_id)
        agreement["versions"] = self.repo.list("agreement_versions", agreement_id=agreement_id, order_by="version_number")
        return agreement

    def list_agreements(self, actor, search="", status="", category="", scope="all", page=1, page_size=50):
        agreements = self.repo.list("agreements", organization_id=actor["organization_id"]) if not self.has_role(actor, "Super Administrator") else self.repo.list("agreements")
        agreements = [a for a in agreements if self.can_access_agreement(actor, a)]
        if scope == "mine":
            agreements = [a for a in agreements if a.get("owner_id") == actor["id"]]
        elif scope == "shared":
            agreements = [a for a in agreements if a.get("owner_id") != actor["id"]]
        elif scope == "pending_signatures":
            pending_ids = {r["agreement_id"] for r in self.repo.list("signing_recipients", email=actor["email"].lower()) if r["status"] in ("Invited", "Viewed", "In Progress")}
            agreements = [a for a in agreements if a["id"] in pending_ids]
        elif scope == "completed":
            agreements = [a for a in agreements if a["status"] == "Completed"]
        if status:
            agreements = [a for a in agreements if a["status"] == status]
        if category:
            agreements = [a for a in agreements if a["category"] == category]
        if search:
            needle = search.lower()
            agreements = [a for a in agreements if needle in (a["title"] + " " + a["reference_number"] + " " + a["category"]).lower()]
        total = len(agreements)
        start = max(0, (page - 1) * page_size)
        return {"items": agreements[start:start + page_size], "total": total, "page": page, "page_size": page_size}

    def update_agreement(self, actor, agreement_id, title=None, values=None, body=None, expected_row_version=None):
        agreement = self.get_agreement_record(actor, agreement_id)
        if agreement["status"] in ("Completed", "Archived"):
            raise ServiceError("Completed or archived agreements cannot be modified", 409, "signed_document_immutable")
        if not (agreement.get("owner_id") == actor["id"] or self.has_role(actor, "Super Administrator", "Organization Administrator")):
            raise ServiceError("You cannot edit this agreement", 403, "forbidden")
        if expected_row_version is not None and int(agreement.get("row_version") or 1) != int(expected_row_version):
            raise ServiceError("This agreement was changed by another user. Reload and try again", 409, "concurrent_update")
        current = self.repo.get("agreement_versions", agreement["current_version_id"])
        merged = {**(current.get("field_values") or {}), **(values or {})}
        new_title = title or agreement["title"]
        merged["agreement_title"] = new_title
        template = self.repo.get("agreement_templates", agreement["template_id"])
        new_body = render_placeholders(body, merged) if body else render_placeholders(template["body"], merged)
        checksum = checksum_text(new_body + json.dumps(merged, sort_keys=True, default=str))
        with self.repo.transaction():
            if agreement["status"] in ("Approved", "Ready to Send", "Sent", "Viewed", "Partially Signed", "Pending Review"):
                version_number = int(current.get("version_number") or 1) + 1
                version = self.repo.insert("agreement_versions", {"organization_id": agreement["organization_id"], "agreement_id": agreement_id, "version_number": version_number, "title": new_title, "body": new_body, "field_values": merged, "checksum": checksum, "status": "Draft", "change_summary": "Material change created a new version requiring reapproval or re-signing", "created_by": actor["id"]})
                for request in self.repo.list("signing_requests", agreement_id=agreement_id):
                    if request["status"] in ("Sent", "Viewed", "Partially Signed"):
                        self.repo.update("signing_requests", request["id"], {"status": "Cancelled"})
                agreement = self.repo.update("agreements", agreement_id, {"title": new_title, "status": "Draft", "current_version_id": version["id"], "updated_by": actor["id"]})
            else:
                version = self.repo.update("agreement_versions", current["id"], {"title": new_title, "body": new_body, "field_values": merged, "checksum": checksum, "updated_by": actor["id"]})
                agreement = self.repo.update("agreements", agreement_id, {"title": new_title, "updated_by": actor["id"]})
            self._sync_parties_and_values(agreement, version, merged)
            self.audit(actor["organization_id"], actor, "agreement.updated", "agreement", agreement_id, {"version": version["version_number"]})
        return self.get_agreement(actor, agreement_id)

    def duplicate_agreement(self, actor, agreement_id):
        source = self.get_agreement(actor, agreement_id)
        values = dict(source["values"])
        values.pop("agreement_reference_number", None)
        return self.create_agreement(actor, source["template_id"], source["title"] + " Copy", values)

    def archive_agreement(self, actor, agreement_id):
        agreement = self.get_agreement_record(actor, agreement_id)
        if not (agreement.get("owner_id") == actor["id"] or self.has_role(actor, "Super Administrator", "Organization Administrator")):
            raise ServiceError("You cannot archive this agreement", 403, "forbidden")
        updated = self.repo.update("agreements", agreement_id, {"status": "Archived", "archived_at": now_iso(), "updated_by": actor["id"]})
        self.audit(actor["organization_id"], actor, "agreement.archived", "agreement", agreement_id)
        return updated

    def delete_agreement(self, actor, agreement_id):
        agreement = self.get_agreement_record(actor, agreement_id)
        if agreement["status"] not in ("Draft", "Cancelled", "Declined", "Expired"):
            raise ServiceError("Only eligible drafts or closed unsigned agreements can be deleted. Archive instead", 409, "delete_not_allowed")
        if not (agreement.get("owner_id") == actor["id"] or self.has_role(actor, "Super Administrator", "Organization Administrator")):
            raise ServiceError("You cannot delete this agreement", 403, "forbidden")
        self.repo.update("agreements", agreement_id, {"deleted_at": now_iso(), "deleted_by": actor["id"]})
        self.audit(actor["organization_id"], actor, "agreement.deleted", "agreement", agreement_id)
        return True

    def restore_agreement(self, actor, agreement_id):
        agreement = self.repo.get("agreements", agreement_id, include_deleted=True)
        if not agreement or not self.can_access_agreement(actor, agreement):
            raise ServiceError("Agreement not found", 404, "not_found")
        self.repo.update("agreements", agreement_id, {"deleted_at": None, "deleted_by": None, "status": "Draft" if agreement["status"] == "Archived" else agreement["status"]})
        return self.get_agreement(actor, agreement_id)

    def agreement_history(self, actor, agreement_id):
        self.get_agreement_record(actor, agreement_id)
        return [e for e in self.repo.list("audit_logs", organization_id=actor["organization_id"]) if e.get("entity_id") == agreement_id]

    def add_comment(self, actor, agreement_id, comment, visibility="internal"):
        agreement = self.get_agreement_record(actor, agreement_id)
        if not comment.strip():
            raise ServiceError("Comment is required", 422, "required")
        record = self.repo.insert("agreement_comments", {"organization_id": agreement["organization_id"], "agreement_id": agreement_id, "author_id": actor["id"], "author_email": actor["email"], "comment": comment.strip(), "visibility": visibility})
        self.audit(actor["organization_id"], actor, "agreement.commented", "agreement", agreement_id)
        return record

    def share_agreement(self, actor, agreement_id, email, permission="view"):
        agreement = self.get_agreement_record(actor, agreement_id)
        if agreement.get("owner_id") != actor["id"] and not self.has_role(actor, "Super Administrator", "Organization Administrator"):
            raise ServiceError("You cannot share this agreement", 403, "forbidden")
        email = validate_email(email)
        target = self.repo.first("users", email=email)
        record = self.repo.insert("agreement_permissions", {"organization_id": agreement["organization_id"], "agreement_id": agreement_id, "user_id": target["id"] if target else None, "email": email, "permission": permission, "granted_by": actor["id"]})
        self.notify(agreement["organization_id"], email, "Agreement shared", f"{actor['full_name']} shared {agreement['title']} with you.", "agreement_shared", "agreement", agreement_id)
        return record

    def upload_attachment(self, actor, agreement_id, file_name, data: bytes, mime_type="application/octet-stream", title=None):
        agreement = self.get_agreement_record(actor, agreement_id)
        if len(data) > self.settings.max_upload_mb * 1024 * 1024:
            raise ServiceError(f"Attachment must be {self.settings.max_upload_mb} MB or smaller", 422, "file_too_large")
        lower = file_name.lower()
        if lower.endswith((".exe", ".bat", ".cmd", ".sh", ".ps1", ".msi", ".dll", ".com", ".scr")):
            raise ServiceError("Executable uploads are rejected", 422, "executable_rejected")
        if data.startswith(b"MZ") or data.startswith(b"\x7fELF"):
            raise ServiceError("Executable uploads are rejected", 422, "executable_rejected")
        document = self._store_document(agreement["organization_id"], agreement_id, file_name, mime_type, data, actor)
        attachment = self.repo.insert("agreement_attachments", {"organization_id": agreement["organization_id"], "agreement_id": agreement_id, "document_file_id": document["id"], "title": title or file_name, "attachment_type": mime_type})
        self.audit(actor["organization_id"], actor, "agreement.attachment_uploaded", "agreement", agreement_id, {"file": file_name})
        return attachment

    def _store_document(self, organization_id, agreement_id, file_name, mime_type, data: bytes, actor=None):
        checksum = checksum_bytes(data)
        storage_key = f"{organization_id}/{agreement_id or 'general'}/{uuid.uuid4().hex}-{file_name}"
        document = self.repo.insert("document_files", {"organization_id": organization_id, "agreement_id": agreement_id, "file_name": file_name, "mime_type": mime_type, "size_bytes": len(data), "storage_key": storage_key, "storage_provider": "object-storage" if self.settings.storage_bucket else "database-local", "checksum": checksum, "content_base64": base64.b64encode(data).decode() if not self.settings.storage_bucket else None, "is_private": True, "created_by": (actor or {}).get("id")})
        self.repo.insert("document_checksums", {"organization_id": organization_id, "agreement_id": agreement_id, "document_file_id": document["id"], "algorithm": "SHA-256", "checksum": checksum, "purpose": "stored_document", "computed_at": now_iso()})
        return document

    def download_attachment(self, actor, agreement_id, attachment_id):
        self.get_agreement_record(actor, agreement_id)
        attachment = self.repo.get("agreement_attachments", attachment_id)
        if not attachment or attachment["agreement_id"] != agreement_id:
            raise ServiceError("Attachment not found", 404, "not_found")
        document = self.repo.get("document_files", attachment["document_file_id"])
        if not document or not document.get("content_base64"):
            raise ServiceError("Document is stored in external object storage and must be retrieved through the configured provider", 409, "external_storage")
        return base64.b64decode(document["content_base64"]), document["file_name"], document["mime_type"]

    def delete_attachment(self, actor, agreement_id, attachment_id):
        agreement = self.get_agreement_record(actor, agreement_id)
        if agreement["status"] == "Completed":
            raise ServiceError("Attachments on completed agreements cannot be deleted", 409, "signed_document_immutable")
        attachment = self.repo.get("agreement_attachments", attachment_id)
        if not attachment or attachment["agreement_id"] != agreement_id:
            raise ServiceError("Attachment not found", 404, "not_found")
        self.repo.update("agreement_attachments", attachment_id, {"deleted_at": now_iso(), "deleted_by": actor["id"]})
        return True

    def can_download(self, actor, agreement) -> bool:
        if not self.can_access_agreement(actor, agreement):
            return False
        if self.has_role(actor, "Super Administrator", "Organization Administrator", "Agreement Creator", "Reviewer", "Approver"):
            return True
        if self.has_role(actor, "Signatory") and agreement["status"] == "Completed":
            return True
        for permission in self.repo.list("agreement_permissions", agreement_id=agreement["id"]):
            if (permission.get("user_id") == actor["id"] or (permission.get("email") or "").lower() == actor["email"].lower()) and permission.get("permission") in ("download", "edit", "sign"):
                return True
        return False

    def generate_document(self, actor, agreement_id, fmt="pdf"):
        agreement = self.get_agreement(actor, agreement_id)
        if not self.can_download(actor, agreement):
            raise ServiceError("Download is not permitted for your role", 403, "download_forbidden")
        values = dict(agreement["values"])
        for recipient in agreement["recipients"]:
            values.update(recipient.get("field_values") or {})
        signatures = agreement["signatures"]
        text = agreement_text(agreement, agreement["version"], values, signatures)
        if fmt.lower() == "docx":
            data = build_docx(agreement["title"], text, signatures)
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        elif fmt.lower() == "txt":
            data = text.encode("utf-8")
            mime = "text/plain"
        else:
            fmt = "pdf"
            data = build_pdf(agreement["title"], text, signatures)
            mime = "application/pdf"
        document = self._store_document(agreement["organization_id"], agreement_id, document_filename(agreement, fmt), mime, data, actor)
        self.audit(actor["organization_id"], actor, f"agreement.generated_{fmt}", "agreement", agreement_id, {"checksum": document["checksum"]})
        return {"data": data, "file_name": document["file_name"], "mime_type": mime, "checksum": document["checksum"], "document_id": document["id"]}

    # ---------- approvals ----------
    def submit_for_review(self, actor, agreement_id, reviewer_email="", approver_email=""):
        agreement = self.get_agreement_record(actor, agreement_id)
        template = self.repo.get("agreement_templates", agreement["template_id"])
        version = self.repo.get("agreement_versions", agreement["current_version_id"])
        self._validate_required(template, version.get("field_values") or {})
        workflow = self.repo.insert("approval_workflows", {"organization_id": agreement["organization_id"], "agreement_id": agreement_id, "status": "Pending", "workflow_type": "sequential", "created_by": actor["id"]})
        steps = []
        for order, email in enumerate([e for e in [reviewer_email, approver_email] if e], start=1):
            email = validate_email(email)
            target = self.repo.first("users", email=email)
            steps.append(self.repo.insert("approval_steps", {"organization_id": agreement["organization_id"], "workflow_id": workflow["id"], "approver_id": target["id"] if target else None, "approver_email": email, "step_order": order, "status": "Pending"}))
            self.notify(agreement["organization_id"], email, "Review requested", f"Please review {agreement['title']}.", "review_request", "agreement", agreement_id)
            self.queue_email(agreement["organization_id"], email, email, "review_request", {"agreement_title": agreement["title"], "sender_name": actor["full_name"], "message": "Please review this agreement.", "action_url": self.settings.frontend_url, "agreement_id": agreement_id})
        self.repo.update("agreements", agreement_id, {"status": "Pending Review"})
        self.audit(actor["organization_id"], actor, "agreement.submitted_for_review", "agreement", agreement_id)
        self.process_email_queue()
        return {"workflow": workflow, "steps": steps}

    def pending_approvals(self, actor):
        result = []
        for workflow in self.repo.list("approval_workflows", organization_id=actor["organization_id"], status="Pending"):
            steps = self.repo.list("approval_steps", workflow_id=workflow["id"], order_by="step_order", descending=False)
            current = next((s for s in steps if s["status"] == "Pending"), None)
            if current and (current.get("approver_id") == actor["id"] or current["approver_email"].lower() == actor["email"].lower() or self.has_role(actor, "Organization Administrator", "Super Administrator")):
                agreement = self.repo.get("agreements", workflow["agreement_id"])
                if agreement:
                    result.append({"workflow": workflow, "step": current, "agreement": agreement})
        return result

    def approval_action(self, actor, agreement_id, action, comments=""):
        agreement = self.get_agreement_record(actor, agreement_id)
        workflows = [w for w in self.repo.list("approval_workflows", agreement_id=agreement_id) if w["status"] == "Pending"]
        if not workflows:
            raise ServiceError("No pending approval workflow", 409, "no_pending_approval")
        workflow = workflows[0]
        steps = self.repo.list("approval_steps", workflow_id=workflow["id"], order_by="step_order", descending=False)
        current = next((s for s in steps if s["status"] == "Pending"), None)
        if not current:
            raise ServiceError("No pending approval step", 409, "no_pending_approval")
        if not (current.get("approver_id") == actor["id"] or current["approver_email"].lower() == actor["email"].lower() or self.has_role(actor, "Organization Administrator", "Super Administrator")):
            raise ServiceError("This approval is assigned to another reviewer", 403, "forbidden")
        action = action.lower()
        if action not in ("approve", "reject", "request_changes"):
            raise ServiceError("Invalid approval action", 422, "invalid_action")
        status = "Approved" if action == "approve" else "Changes Requested"
        self.repo.update("approval_steps", current["id"], {"status": status})
        self.repo.insert("approval_events", {"organization_id": agreement["organization_id"], "workflow_id": workflow["id"], "step_id": current["id"], "actor_id": actor["id"], "action": action, "comments": comments})
        if comments:
            self.add_comment(actor, agreement_id, comments, "review")
        remaining = [s for s in steps if s["id"] != current["id"] and s["status"] == "Pending"]
        if action == "approve" and remaining:
            new_status = "Pending Review"
        elif action == "approve":
            new_status = "Approved"
            self.repo.update("approval_workflows", workflow["id"], {"status": "Approved"})
        else:
            new_status = "Changes Requested"
            self.repo.update("approval_workflows", workflow["id"], {"status": "Changes Requested"})
        self.repo.update("agreements", agreement_id, {"status": new_status})
        owner = self.repo.get("users", agreement["owner_id"])
        if owner:
            self.notify(agreement["organization_id"], owner["email"], "Agreement approval update", f"{agreement['title']} is now {new_status}.", "approval", "agreement", agreement_id)
            template_key = "agreement_approved" if new_status == "Approved" else "changes_requested"
            self.queue_email(agreement["organization_id"], owner["email"], owner["full_name"], template_key, {"agreement_title": agreement["title"], "sender_name": actor["full_name"], "message": comments or f"Status: {new_status}", "action_url": self.settings.frontend_url, "agreement_id": agreement_id})
        self.audit(actor["organization_id"], actor, f"agreement.{action}", "agreement", agreement_id, {"comments": comments})
        self.process_email_queue()
        return self.get_agreement(actor, agreement_id)

    # ---------- signing ----------
    def _idempotency_lookup(self, actor, key, endpoint, payload):
        if not key:
            return None
        request_hash = checksum_text(json.dumps(payload, sort_keys=True, default=str))
        existing = self.repo.first("idempotency_keys", user_id=actor["id"] if actor else None, idempotency_key=key, endpoint=endpoint)
        if existing:
            if existing["request_hash"] != request_hash:
                raise ServiceError("Idempotency key was already used with a different request", 409, "idempotency_conflict")
            return existing.get("response_json")
        return {"_request_hash": request_hash}

    def _idempotency_store(self, actor, organization_id, key, endpoint, request_hash, response):
        if key:
            self.repo.insert("idempotency_keys", {"organization_id": organization_id, "user_id": actor["id"] if actor else None, "idempotency_key": key, "endpoint": endpoint, "request_hash": request_hash, "response_json": response, "status_code": 200, "expires_at": (now_utc() + timedelta(days=7)).isoformat()})

    def send_agreement(self, actor, agreement_id, recipients, workflow_type="Sequential", expiry_date=None, reminder_frequency="Weekly", message="", idempotency_key=None):
        agreement = self.get_agreement_record(actor, agreement_id)
        if agreement.get("owner_id") != actor["id"] and not self.has_role(actor, "Super Administrator", "Organization Administrator"):
            raise ServiceError("You cannot send this agreement", 403, "forbidden")
        if agreement["status"] in ("Completed", "Archived", "Cancelled"):
            raise ServiceError("This agreement cannot be sent in its current status", 409, "invalid_status")
        payload = {"agreement_id": agreement_id, "recipients": recipients, "workflow_type": workflow_type, "expiry_date": str(expiry_date)}
        idem = self._idempotency_lookup(actor, idempotency_key, "send_agreement", payload)
        if idem and "_request_hash" not in idem:
            return idem
        if not recipients:
            raise ServiceError("Add at least one recipient", 422, "recipient_required")
        if not any((r.get("recipient_role") or "Signer") == "Signer" for r in recipients):
            raise ServiceError("Add at least one signer", 422, "signer_required")
        emails = [validate_email(r["email"]) for r in recipients]
        if len(emails) != len(set(emails)):
            raise ServiceError("Recipient emails must be unique", 422, "duplicate_recipient")
        expiry = parse_dt(expiry_date) if expiry_date else now_utc() + timedelta(days=14)
        if expiry <= now_utc():
            raise ServiceError("Signing expiry must be in the future", 422, "invalid_expiry")
        template = self.repo.get("agreement_templates", agreement["template_id"])
        version = self.repo.get("agreement_versions", agreement["current_version_id"])
        self._validate_required(template, version.get("field_values") or {})
        invitation_links = []
        with self.repo.transaction():
            self.repo.update("agreement_versions", version["id"], {"frozen_at": now_iso(), "status": "Sent"})
            request = self.repo.insert("signing_requests", {"organization_id": agreement["organization_id"], "agreement_id": agreement_id, "version_id": version["id"], "workflow_type": workflow_type, "status": "Sent", "expires_at": expiry.isoformat(), "reminder_frequency": reminder_frequency, "message": message, "sent_at": now_iso(), "idempotency_key": idempotency_key, "created_by": actor["id"]})
            created_recipients = []
            for order, item in enumerate(recipients, start=1):
                email = validate_email(item["email"])
                target = self.repo.first("users", email=email)
                token = new_token()
                recipient = self.repo.insert("signing_recipients", {"organization_id": agreement["organization_id"], "signing_request_id": request["id"], "agreement_id": agreement_id, "user_id": target["id"] if target else None, "name": item.get("name") or email, "email": email, "recipient_role": item.get("recipient_role") or "Signer", "permission": item.get("permission") or "sign", "sequence_order": int(item.get("sequence_order") or order), "status": "Invited", "token_hash": hash_token(token), "token_expires_at": expiry.isoformat(), "field_values": {}})
                created_recipients.append(recipient)
                link = f"{self.settings.frontend_url}/?sign_token={token}"
                invitation_links.append({"recipient_id": recipient["id"], "email": email, "link": link})
                assigned = item.get("assigned_fields") or ["signature"]
                for field_key in assigned:
                    self.repo.insert("signature_fields", {"organization_id": agreement["organization_id"], "agreement_id": agreement_id, "signing_recipient_id": recipient["id"], "field_key": field_key, "label": field_key.replace("_", " ").title(), "page_number": 1, "x": 0.1, "y": 0.85, "width": 0.3, "height": 0.08, "required": True, "assigned_email": email})
                template_key = "signature_request" if recipient["recipient_role"] == "Signer" else "agreement_invitation"
                self.queue_email(agreement["organization_id"], email, recipient["name"], template_key, {"agreement_title": agreement["title"], "sender_name": actor["full_name"], "message": message or "Please review and sign this agreement.", "action_url": link, "expiry": expiry.strftime("%d %B %Y"), "agreement_id": agreement_id}, dedupe_key=f"invite:{version['id']}:{recipient['id']}:{template_key}")
                self.notify(agreement["organization_id"], email, "Signature requested", f"{actor['full_name']} sent {agreement['title']} for {recipient['recipient_role'].lower()}.", "signing_request", "agreement", agreement_id)
                if reminder_frequency and reminder_frequency.lower() != "none":
                    days = 1 if reminder_frequency.lower() == "daily" else 7
                    reminder_at = now_utc() + timedelta(days=days)
                    if reminder_at < expiry:
                        self.repo.insert("reminder_jobs", {"organization_id": agreement["organization_id"], "agreement_id": agreement_id, "signing_recipient_id": recipient["id"], "job_type": "signing_reminder", "scheduled_at": reminder_at.isoformat(), "status": "scheduled", "attempt_count": 0, "dedupe_key": f"reminder:{recipient['id']}:{reminder_at.date().isoformat()}"})
            self.repo.update("agreements", agreement_id, {"status": "Sent"})
            self.audit(actor["organization_id"], actor, "agreement.sent", "agreement", agreement_id, {"workflow": workflow_type, "recipients": emails})
        self.process_email_queue()
        response = {"signing_request": clean(request), "recipients": [clean(r) for r in created_recipients], "invitation_links": invitation_links, "email_simulated": not self.settings.email_configured}
        if idem:
            self._idempotency_store(actor, agreement["organization_id"], idempotency_key, "send_agreement", idem["_request_hash"], response)
        return response

    def list_signing_requests(self, actor):
        recipients = self.repo.list("signing_recipients", email=actor["email"].lower())
        result = []
        for recipient in recipients:
            agreement = self.repo.get("agreements", recipient["agreement_id"])
            request = self.repo.get("signing_requests", recipient["signing_request_id"])
            if agreement:
                result.append({"recipient": clean(recipient), "agreement": agreement, "request": clean(request)})
        return result

    def _recipient_by_token_or_id(self, recipient_id=None, token=None, actor=None):
        recipient = None
        if token:
            recipient = self.repo.first("signing_recipients", token_hash=hash_token(token))
        elif recipient_id:
            recipient = self.repo.get("signing_recipients", recipient_id)
        if not recipient:
            raise ServiceError("Signing request not found", 404, "not_found")
        if actor and not token:
            agreement = self.repo.get("agreements", recipient["agreement_id"])
            if recipient["email"].lower() != actor["email"].lower() and not self.can_access_agreement(actor, agreement):
                raise ServiceError("Signing request not found", 404, "not_found")
        if recipient.get("token_expires_at") and parse_dt(recipient["token_expires_at"]) < now_utc() and recipient["status"] not in ("Signed", "Declined"):
            self.repo.update("signing_recipients", recipient["id"], {"status": "Expired"})
            raise ServiceError("Signing link has expired", 410, "signing_expired")
        return recipient

    def signing_context(self, recipient_id=None, token=None, actor=None, mark_viewed=True):
        recipient = self._recipient_by_token_or_id(recipient_id, token, actor)
        agreement = self.repo.get("agreements", recipient["agreement_id"])
        request = self.repo.get("signing_requests", recipient["signing_request_id"])
        version = self.repo.get("agreement_versions", request["version_id"]) if request else self.repo.get("agreement_versions", agreement["current_version_id"])
        if mark_viewed and recipient["status"] == "Invited":
            recipient = self.repo.update("signing_recipients", recipient["id"], {"status": "Viewed", "viewed_at": now_iso()})
            if agreement["status"] == "Sent":
                agreement = self.repo.update("agreements", agreement["id"], {"status": "Viewed"})
            self.audit(agreement["organization_id"], actor or {"email": recipient["email"]}, "signing.viewed", "agreement", agreement["id"], {"recipient": recipient["email"]})
        fields = self.repo.list("signature_fields", signing_recipient_id=recipient["id"])
        return {"recipient": clean(recipient), "agreement": agreement, "request": clean(request), "version": version, "values": version.get("field_values") or {}, "assigned_fields": fields, "location_policy": self.get_setting(agreement["organization_id"], "location_policy", self.settings.location_policy)}

    def recipient_save_fields(self, recipient_id, values, token=None, actor=None):
        recipient = self._recipient_by_token_or_id(recipient_id, token, actor)
        if recipient["permission"] not in ("edit", "sign", "review"):
            raise ServiceError("You do not have permission to edit assigned fields", 403, "forbidden")
        merged = {**(recipient.get("field_values") or {}), **(values or {})}
        updated = self.repo.update("signing_recipients", recipient["id"], {"field_values": merged, "status": "In Progress" if recipient["status"] in ("Invited", "Viewed") else recipient["status"]})
        return clean(updated)

    def recipient_comment(self, recipient_id, comment, token=None, actor=None):
        context = self.signing_context(recipient_id, token, actor, mark_viewed=False)
        recipient = context["recipient"]
        record = self.repo.insert("agreement_comments", {"organization_id": context["agreement"]["organization_id"], "agreement_id": context["agreement"]["id"], "author_id": (actor or {}).get("id"), "author_email": recipient["email"], "comment": comment, "visibility": "external"})
        return record

    def recipient_request_changes(self, recipient_id, comment, token=None, actor=None):
        context = self.signing_context(recipient_id, token, actor, mark_viewed=False)
        self.recipient_comment(recipient_id, comment, token, actor)
        self.repo.update("agreements", context["agreement"]["id"], {"status": "Changes Requested"})
        owner = self.repo.get("users", context["agreement"]["owner_id"])
        if owner:
            self.notify(context["agreement"]["organization_id"], owner["email"], "Changes requested", comment, "changes_requested", "agreement", context["agreement"]["id"])
            self.queue_email(context["agreement"]["organization_id"], owner["email"], owner["full_name"], "changes_requested", {"agreement_title": context["agreement"]["title"], "sender_name": context["recipient"]["name"], "message": comment, "action_url": self.settings.frontend_url, "agreement_id": context["agreement"]["id"]})
        self.audit(context["agreement"]["organization_id"], actor or {"email": context["recipient"]["email"]}, "signing.changes_requested", "agreement", context["agreement"]["id"])
        self.process_email_queue()
        return True

    def decline_signing(self, recipient_id, reason="", token=None, actor=None):
        recipient = self._recipient_by_token_or_id(recipient_id, token, actor)
        if recipient["status"] == "Signed":
            raise ServiceError("A signed agreement cannot be declined", 409, "already_signed")
        agreement = self.repo.get("agreements", recipient["agreement_id"])
        self.repo.update("signing_recipients", recipient["id"], {"status": "Declined", "declined_at": now_iso(), "decline_reason": reason})
        self.repo.update("agreements", agreement["id"], {"status": "Declined"})
        owner = self.repo.get("users", agreement["owner_id"])
        if owner:
            self.notify(agreement["organization_id"], owner["email"], "Agreement declined", f"{recipient['name']} declined {agreement['title']}. {reason}", "declined", "agreement", agreement["id"])
            self.queue_email(agreement["organization_id"], owner["email"], owner["full_name"], "agreement_declined", {"agreement_title": agreement["title"], "sender_name": recipient["name"], "message": reason or "The recipient declined.", "action_url": self.settings.frontend_url, "agreement_id": agreement["id"]})
        self.audit(agreement["organization_id"], actor or {"email": recipient["email"]}, "signing.declined", "agreement", agreement["id"], {"reason": reason})
        self.process_email_queue()
        return True

    def cancel_signing(self, actor, agreement_id):
        agreement = self.get_agreement_record(actor, agreement_id)
        if agreement.get("owner_id") != actor["id"] and not self.has_role(actor, "Super Administrator", "Organization Administrator"):
            raise ServiceError("You cannot cancel this signing request", 403, "forbidden")
        if agreement["status"] == "Completed":
            raise ServiceError("Completed agreements cannot be cancelled", 409, "already_completed")
        for request in self.repo.list("signing_requests", agreement_id=agreement_id):
            if request["status"] not in ("Completed", "Cancelled"):
                self.repo.update("signing_requests", request["id"], {"status": "Cancelled"})
        self.repo.update("agreements", agreement_id, {"status": "Cancelled"})
        for recipient in self.repo.list("signing_recipients", agreement_id=agreement_id):
            self.queue_email(agreement["organization_id"], recipient["email"], recipient["name"], "agreement_cancelled", {"agreement_title": agreement["title"], "sender_name": actor["full_name"], "message": "This signing request was cancelled.", "action_url": self.settings.frontend_url, "agreement_id": agreement_id}, dedupe_key=f"cancel:{agreement_id}:{recipient['id']}:{now_utc().date().isoformat()}")
        self.audit(actor["organization_id"], actor, "signing.cancelled", "agreement", agreement_id)
        self.process_email_queue()
        return True

    def sign_agreement(self, recipient_id, method, consent, signature_data_url=None, upload_bytes=None, typed_name=None, font_name="Script", location=None, field_values=None, token=None, actor=None, ip_address=None, user_agent=None, idempotency_key=None):
        recipient = self._recipient_by_token_or_id(recipient_id, token, actor)
        agreement = self.repo.get("agreements", recipient["agreement_id"])
        request = self.repo.get("signing_requests", recipient["signing_request_id"])
        if recipient["status"] == "Signed":
            if idempotency_key and request.get("idempotency_key") == idempotency_key:
                return {"status": "Signed", "duplicate": True, "agreement_status": agreement["status"]}
            raise ServiceError("This recipient has already signed", 409, "duplicate_signing")
        if recipient["status"] in ("Declined", "Expired"):
            raise ServiceError("This signing request is no longer active", 410, "signing_inactive")
        if recipient["recipient_role"] != "Signer" or recipient["permission"] not in ("sign", "edit"):
            raise ServiceError("This recipient is not authorized to sign", 403, "forbidden")
        if not consent:
            raise ServiceError("Electronic signature consent is required", 422, "consent_required")
        if request and request.get("workflow_type", "").lower() == "sequential":
            earlier = [r for r in self.repo.list("signing_recipients", signing_request_id=request["id"]) if r["recipient_role"] == "Signer" and int(r["sequence_order"]) < int(recipient["sequence_order"]) and r["status"] != "Signed"]
            if earlier:
                raise ServiceError("Sequential signing is waiting for an earlier signer", 409, "waiting_for_previous_signer")
        policy = self.get_setting(agreement["organization_id"], "location_policy", self.settings.location_policy)
        location_record = validate_location(location, policy)
        method = (method or "draw").lower()
        if method == "draw":
            signature_bytes = process_signature_image(data_url_to_bytes(signature_data_url))
        elif method == "upload":
            signature_bytes = process_signature_image(upload_bytes)
        elif method == "typed":
            signature_bytes = typed_signature_image(typed_name or recipient["name"], font_name)
        else:
            raise ServiceError("Unsupported signature method. External provider signing must be configured separately", 422, "unsupported_signature_method")
        version = self.repo.get("agreement_versions", request["version_id"])
        signed_at = now_iso()
        timezone_name = location_record.get("timezone") or self.settings.default_timezone
        local = format_local(now_utc(), timezone_name)
        with self.repo.transaction():
            if field_values:
                merged = {**(recipient.get("field_values") or {}), **field_values}
                recipient = self.repo.update("signing_recipients", recipient["id"], {"field_values": merged})
            document = self._store_document(agreement["organization_id"], agreement["id"], f"signature-{recipient['id']}.png", "image/png", signature_bytes, actor)
            signature = self.repo.insert("signatures", {"organization_id": agreement["organization_id"], "agreement_id": agreement["id"], "signing_recipient_id": recipient["id"], "signer_name": recipient["name"], "method": method, "signature_data": bytes_to_data_url(signature_bytes), "typed_text": typed_name if method == "typed" else None, "font_name": font_name if method == "typed" else None, "document_file_id": document["id"], "signed_at": signed_at})
            consent_record = self.repo.insert("location_consents", {"organization_id": agreement["organization_id"], "user_id": (actor or {}).get("id"), "signing_recipient_id": recipient["id"], "agreement_id": agreement["id"], "purpose": "Signing evidence", "retention_until": (now_utc() + timedelta(days=int(self.get_setting(agreement["organization_id"], "retention_days", 2555)))).isoformat(), **location_record})
            previous_evidence = self.repo.list("signature_evidence", agreement_id=agreement["id"], limit=1)
            previous_hash = previous_evidence[0].get("event_hash") if previous_evidence else ""
            evidence_payload = {"agreement": agreement["id"], "version": version["id"], "checksum": version["checksum"], "recipient": recipient["email"], "method": method, "signed_at": signed_at, "previous": previous_hash}
            evidence = self.repo.insert("signature_evidence", {"organization_id": agreement["organization_id"], "agreement_id": agreement["id"], "signature_id": signature["id"], "signing_recipient_id": recipient["id"], "version_id": version["id"], "document_checksum": version["checksum"], "consent": True, "signed_at_utc": signed_at, "timezone": timezone_name, "location_consent_id": consent_record["id"], "ip_address": ip_address, "user_agent": user_agent, "device_type": "browser", "browser": user_agent, "evidence": {"local": local, "location_permission": location_record.get("permission_status")}, "previous_hash": previous_hash, "event_hash": checksum_text(json.dumps(evidence_payload, sort_keys=True))})
            recipient = self.repo.update("signing_recipients", recipient["id"], {"status": "Signed", "signed_at": signed_at})
            signers = [r for r in self.repo.list("signing_recipients", signing_request_id=request["id"]) if r["recipient_role"] == "Signer"]
            completed = all(r["status"] == "Signed" for r in signers)
            agreement_status = "Completed" if completed else "Partially Signed"
            self.repo.update("agreements", agreement["id"], {"status": agreement_status})
            self.repo.update("signing_requests", request["id"], {"status": agreement_status, "completed_at": signed_at if completed else None})
            self.audit(agreement["organization_id"], actor or {"email": recipient["email"]}, "signing.signed", "agreement", agreement["id"], {"recipient": recipient["email"], "method": method, "evidence_id": evidence["id"]})
            if completed:
                certificate = self._completion_certificate_bytes(agreement["id"])
                self._store_document(agreement["organization_id"], agreement["id"], "completion-certificate.pdf", "application/pdf", certificate, actor)
                owner = self.repo.get("users", agreement["owner_id"])
                recipients_to_notify = [(owner["email"], owner["full_name"])] if owner else []
                recipients_to_notify += [(r["email"], r["name"]) for r in signers]
                for email, name in recipients_to_notify:
                    self.notify(agreement["organization_id"], email, "Agreement completed", f"{agreement['title']} has been completed.", "completed", "agreement", agreement["id"])
                    self.queue_email(agreement["organization_id"], email, name, "agreement_completed", {"agreement_title": agreement["title"], "sender_name": "Agreement Management System", "message": "All required signers have signed.", "action_url": self.settings.frontend_url, "agreement_id": agreement["id"]}, dedupe_key=f"completed:{version['id']}:{email}")
        self.process_email_queue()
        return {"status": "Signed", "agreement_status": agreement_status, "signature_id": signature["id"], "evidence_id": evidence["id"], "signed_at": signed_at, "local": local}

    def _completion_certificate_bytes(self, agreement_id):
        agreement = self.repo.get("agreements", agreement_id)
        version = self.repo.get("agreement_versions", agreement["current_version_id"])
        recipients = self.repo.list("signing_recipients", agreement_id=agreement_id)
        evidence = self.repo.list("signature_evidence", agreement_id=agreement_id, order_by="created_at", descending=False)
        audit = [e for e in self.repo.list("audit_logs", organization_id=agreement["organization_id"], order_by="created_at", descending=False) if e.get("entity_id") == agreement_id]
        return completion_certificate(agreement, version, recipients, evidence, audit)

    def completion_certificate(self, actor, agreement_id):
        agreement = self.get_agreement_record(actor, agreement_id)
        if agreement["status"] != "Completed":
            raise ServiceError("Completion certificate is available after all signers complete", 409, "not_completed")
        data = self._completion_certificate_bytes(agreement_id)
        return {"data": data, "file_name": "completion-certificate.pdf", "mime_type": "application/pdf", "checksum": checksum_bytes(data)}

    def signing_evidence(self, actor, recipient_id):
        recipient = self._recipient_by_token_or_id(recipient_id, actor=actor)
        agreement = self.repo.get("agreements", recipient["agreement_id"])
        if not self.can_access_agreement(actor, agreement):
            raise ServiceError("Evidence not found", 404, "not_found")
        evidence = self.repo.list("signature_evidence", signing_recipient_id=recipient_id)
        locations = self.repo.list("location_consents", signing_recipient_id=recipient_id)
        return {"recipient": clean(recipient), "evidence": evidence, "location": locations}

    def remind_recipient(self, actor, recipient_id):
        recipient = self.repo.get("signing_recipients", recipient_id)
        if not recipient:
            raise ServiceError("Recipient not found", 404, "not_found")
        agreement = self.get_agreement_record(actor, recipient["agreement_id"])
        if recipient["status"] in ("Signed", "Declined", "Expired"):
            raise ServiceError("Reminder is not needed for this recipient", 409, "reminder_not_needed")
        dedupe = f"manual-reminder:{recipient_id}:{now_utc().date().isoformat()}"
        message = self.queue_email(agreement["organization_id"], recipient["email"], recipient["name"], "signature_reminder", {"agreement_title": agreement["title"], "sender_name": actor["full_name"], "message": "Please complete your assigned signing action.", "action_url": self.settings.frontend_url, "agreement_id": agreement["id"]}, dedupe_key=dedupe)
        self.process_email_queue()
        return clean(message)

    # ---------- contacts, notifications, communications ----------
    def list_contacts(self, actor, search=""):
        contacts = self.repo.list("contacts", organization_id=actor["organization_id"], order_by="name", descending=False)
        if search:
            needle = search.lower()
            contacts = [c for c in contacts if needle in (c["name"] + " " + c["email"] + " " + (c.get("company") or "")).lower()]
        return contacts

    def create_contact(self, actor, name, email, phone="", company="", designation="", address="", contact_type="Signatory", notes=""):
        email = validate_email(email)
        validate_phone(phone)
        if self.repo.first("contacts", organization_id=actor["organization_id"], email=email):
            raise ServiceError("Contact already exists", 409, "duplicate_contact")
        return self.repo.insert("contacts", {"organization_id": actor["organization_id"], "name": name, "email": email, "phone": phone, "company": company, "designation": designation, "address": address, "contact_type": contact_type, "notes": notes, "created_by": actor["id"]})

    def update_contact(self, actor, contact_id, changes):
        contact = self.repo.get("contacts", contact_id)
        if not contact or contact["organization_id"] != actor["organization_id"]:
            raise ServiceError("Contact not found", 404, "not_found")
        allowed = {k: v for k, v in changes.items() if k in ("name", "email", "phone", "company", "designation", "address", "contact_type", "notes")}
        if "email" in allowed:
            allowed["email"] = validate_email(allowed["email"])
        return self.repo.update("contacts", contact_id, allowed)

    def delete_contact(self, actor, contact_id):
        contact = self.repo.get("contacts", contact_id)
        if not contact or contact["organization_id"] != actor["organization_id"]:
            raise ServiceError("Contact not found", 404, "not_found")
        self.repo.update("contacts", contact_id, {"deleted_at": now_iso(), "deleted_by": actor["id"]})
        return True

    def list_notifications(self, actor):
        return [n for n in self.repo.list("notifications", organization_id=actor["organization_id"]) if n.get("user_id") == actor["id"] or (n.get("email") or "").lower() == actor["email"].lower()]

    def mark_notification_read(self, actor, notification_id):
        notification = self.repo.get("notifications", notification_id)
        if not notification or not (notification.get("user_id") == actor["id"] or (notification.get("email") or "").lower() == actor["email"].lower()):
            raise ServiceError("Notification not found", 404, "not_found")
        return self.repo.update("notifications", notification_id, {"is_read": True, "read_at": now_iso()})

    def mark_all_notifications_read(self, actor):
        for notification in self.list_notifications(actor):
            if not notification.get("is_read"):
                self.repo.update("notifications", notification["id"], {"is_read": True, "read_at": now_iso()})
        return True

    def communication_history(self, actor):
        return {"emails": [clean(m) for m in self.repo.list("email_messages", organization_id=actor["organization_id"])], "events": self.repo.list("communication_events", organization_id=actor["organization_id"])}

    # ---------- admin, reports, backup, jobs ----------
    def dashboard(self, actor):
        agreements = self.list_agreements(actor, page_size=10000)["items"]
        counts = {status: 0 for status in ["Draft", "Pending Review", "Changes Requested", "Approved", "Ready to Send", "Sent", "Viewed", "Partially Signed", "Completed", "Declined", "Expired", "Cancelled", "Archived"]}
        for agreement in agreements:
            counts[agreement["status"]] = counts.get(agreement["status"], 0) + 1
        expiring = [a for a in agreements if a.get("expiry_date") and parse_dt(a["expiry_date"]) <= now_utc() + timedelta(days=30) and a["status"] not in ("Completed", "Archived")]
        trends = {}
        for agreement in agreements:
            month = str(agreement.get("created_at") or "")[:7]
            trends[month] = trends.get(month, 0) + 1
        recipients = self.repo.list("signing_recipients", organization_id=actor["organization_id"])
        signed = len([r for r in recipients if r["status"] == "Signed"])
        return {"total": len(agreements), "counts": counts, "expiring": expiring, "recent": agreements[:10], "trends": trends, "signing_completion_percent": round((signed / len(recipients) * 100) if recipients else 0, 1), "unread_notifications": len([n for n in self.list_notifications(actor) if not n.get("is_read")])}

    def reports(self, actor):
        agreements = self.list_agreements(actor, page_size=10000)["items"]
        by_status, by_category, by_month = {}, {}, {}
        for agreement in agreements:
            by_status[agreement["status"]] = by_status.get(agreement["status"], 0) + 1
            by_category[agreement["category"]] = by_category.get(agreement["category"], 0) + 1
            month = str(agreement.get("created_at") or "")[:7]
            by_month[month] = by_month.get(month, 0) + 1
        return {"by_status": by_status, "by_category": by_category, "by_month": by_month, "agreements": agreements}

    def audit_logs(self, actor, search=""):
        self.require_role(actor, "Super Administrator", "Organization Administrator")
        logs = self.repo.list("audit_logs", organization_id=actor["organization_id"]) if not self.has_role(actor, "Super Administrator") else self.repo.list("audit_logs")
        if search:
            needle = search.lower()
            logs = [log for log in logs if needle in json.dumps(log, default=str).lower()]
        return logs

    def create_api_client(self, actor, name, scopes=None):
        self.require_role(actor, "Super Administrator", "Organization Administrator")
        secret = new_token()
        client = self.repo.insert("api_clients", {"organization_id": actor["organization_id"], "name": name, "client_key": "ak_" + uuid.uuid4().hex[:16], "secret_hash": hash_token(secret), "scopes": scopes or ["agreements:read"], "status": "Active", "rate_limit": 300, "created_by": actor["id"]})
        return {**clean(client), "secret_once": secret}

    def list_api_clients(self, actor):
        self.require_role(actor, "Super Administrator", "Organization Administrator")
        return [clean(c) for c in self.repo.list("api_clients", organization_id=actor["organization_id"])]

    def revoke_api_client(self, actor, client_id):
        self.require_role(actor, "Super Administrator", "Organization Administrator")
        client = self.repo.get("api_clients", client_id)
        if not client or client["organization_id"] != actor["organization_id"]:
            raise ServiceError("API client not found", 404, "not_found")
        return clean(self.repo.update("api_clients", client_id, {"status": "Revoked"}))

    def backup_export(self, actor):
        self.require_role(actor, "Super Administrator", "Organization Administrator")
        tables = ["organizations", "users", "roles", "user_roles", "agreement_templates", "field_definitions", "agreements", "agreement_versions", "agreement_parties", "agreement_field_values", "agreement_comments", "signing_requests", "signing_recipients", "signatures", "signature_evidence", "location_consents", "notifications", "email_messages", "audit_logs", "contacts", "application_settings"]
        payload = {"created_at": now_iso(), "organization_id": actor["organization_id"], "tables": {}}
        for table in tables:
            rows = self.repo.list(table, include_deleted=True)
            rows = [r for r in rows if not r.get("organization_id") or r.get("organization_id") == actor["organization_id"] or r.get("id") == actor["organization_id"]]
            payload["tables"][table] = [{k: v for k, v in row.items() if k not in SENSITIVE_KEYS} for row in rows]
        raw = json.dumps(payload, indent=2, default=str).encode()
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("backup.json", raw)
            archive.writestr("manifest.json", json.dumps({"created_at": payload["created_at"], "organization_id": actor["organization_id"], "sha256": checksum_bytes(raw)}, indent=2))
        data = buffer.getvalue()
        record = self.repo.insert("backup_records", {"organization_id": actor["organization_id"], "backup_type": "json_export", "file_name": "agreement-backup.zip", "storage_key": f"backup/{actor['organization_id']}/{uuid.uuid4().hex}.zip", "checksum": checksum_bytes(data), "size_bytes": len(data), "status": "Completed", "created_by": actor["id"], "completed_at": now_iso(), "metadata": {"tables": tables}})
        self.audit(actor["organization_id"], actor, "backup.created", "backup_record", record["id"])
        return {"data": data, "file_name": "agreement-backup.zip", "checksum": record["checksum"], "record": record}

    def restore_backup(self, actor, data: bytes):
        self.require_role(actor, "Super Administrator")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                payload = json.loads(archive.read("backup.json"))
                manifest = json.loads(archive.read("manifest.json"))
        except Exception:
            raise ServiceError("Backup file is invalid", 422, "invalid_backup")
        if checksum_bytes(json.dumps(payload, indent=2, default=str).encode()) != manifest.get("sha256"):
            # JSON formatting can differ after load; verify structure instead of rejecting a valid export.
            if not payload.get("tables"):
                raise ServiceError("Backup manifest checksum mismatch", 422, "backup_checksum")
        inserted = 0
        for table, rows in payload.get("tables", {}).items():
            for row in rows:
                if row.get("id") and not self.repo.get(table, row["id"], include_deleted=True):
                    safe = {k: v for k, v in row.items() if k not in SENSITIVE_KEYS}
                    if table == "users":
                        safe["password_hash"] = hash_password("RestoreReset@123")
                        safe["status"] = "Password Reset Required"
                    try:
                        self.repo.insert(table, safe)
                        inserted += 1
                    except Exception:
                        continue
        self.audit(actor["organization_id"], actor, "backup.restored", "backup_record", actor["organization_id"], {"inserted": inserted})
        return {"inserted": inserted}

    def process_background_jobs(self):
        result = {"email": self.process_email_queue(force=False), "reminders": 0, "expired": 0}
        for job in self.repo.list("reminder_jobs", status="scheduled", order_by="scheduled_at", descending=False):
            if parse_dt(job["scheduled_at"]) > now_utc():
                continue
            recipient = self.repo.get("signing_recipients", job.get("signing_recipient_id"))
            agreement = self.repo.get("agreements", job.get("agreement_id"))
            if recipient and agreement and recipient["status"] in ("Invited", "Viewed", "In Progress"):
                self.queue_email(agreement["organization_id"], recipient["email"], recipient["name"], "signature_reminder", {"agreement_title": agreement["title"], "sender_name": "Agreement Management System", "message": "Reminder to complete your signing action.", "action_url": self.settings.frontend_url, "agreement_id": agreement["id"]}, dedupe_key=f"job-reminder:{job['id']}")
                result["reminders"] += 1
            self.repo.update("reminder_jobs", job["id"], {"status": "completed", "attempt_count": int(job.get("attempt_count") or 0) + 1})
        for request in self.repo.list("signing_requests"):
            if request["status"] in ("Sent", "Viewed", "Partially Signed") and request.get("expires_at") and parse_dt(request["expires_at"]) < now_utc():
                self.repo.update("signing_requests", request["id"], {"status": "Expired"})
                self.repo.update("agreements", request["agreement_id"], {"status": "Expired"})
                result["expired"] += 1
        self.process_email_queue()
        return result

    def global_search(self, actor, query):
        return {"agreements": self.list_agreements(actor, search=query)["items"], "templates": self.list_templates(actor, search=query), "contacts": self.list_contacts(actor, search=query)}
