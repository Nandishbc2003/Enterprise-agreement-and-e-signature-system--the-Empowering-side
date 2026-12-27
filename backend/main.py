"""FastAPI REST API. Run with: uvicorn backend.main:app --host 0.0.0.0 --port 8000"""
from __future__ import annotations

import os
import time
import uuid
from collections import defaultdict, deque

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from backend.config import Settings
from backend.domain import ServiceError
from backend.factory import get_service
from backend.schemas.api import *
from backend.security import create_jwt, decode_jwt, hash_token

settings = Settings.from_env()
service = get_service(settings)
app = FastAPI(title=settings.app_name + " API", version="1.0.0", description="Agreement templates, electronic signatures, workflows, audit evidence, and administration.")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
_rate_buckets = defaultdict(deque)


@app.middleware("http")
async def security_and_rate_limit(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
    client = request.client.host if request.client else "unknown"
    limit = 30 if request.url.path.startswith("/api/v1/auth") else 300
    now = time.time()
    bucket = _rate_buckets[(client, request.url.path.split("/")[3] if len(request.url.path.split("/")) > 3 else "root")]
    while bucket and bucket[0] < now - 60:
        bucket.popleft()
    if len(bucket) >= limit:
        return JSONResponse(status_code=429, content={"error": {"code": "rate_limited", "message": "Too many requests"}}, headers={"Retry-After": "60", "X-Request-ID": request_id})
    bucket.append(now)
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'self'"
    if settings.app_env == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.exception_handler(ServiceError)
async def service_error_handler(request: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.status_code, content={"error": {"code": exc.code, "message": exc.message}})


def current_user(authorization: str | None = Header(default=None), x_api_key: str | None = Header(default=None), x_api_secret: str | None = Header(default=None)):
    if x_api_key and x_api_secret:
        client = service.repo.first("api_clients", client_key=x_api_key)
        if not client or client.get("status") != "Active" or client.get("secret_hash") != hash_token(x_api_secret):
            raise HTTPException(401, "Invalid API credentials")
        service.repo.update("api_clients", client["id"], {"last_used_at": __import__("backend.domain", fromlist=["now_iso"]).now_iso()})
        admins = [u for u in service.repo.list("users", organization_id=client["organization_id"]) if service.has_role(u, "Organization Administrator", "Super Administrator")]
        if not admins:
            raise HTTPException(403, "API client organization has no administrator service account")
        return service.public_user(admins[0])
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Authentication required")
    try:
        payload = decode_jwt(authorization.split(" ", 1)[1], settings.jwt_secret)
    except ValueError as exc:
        raise HTTPException(401, str(exc))
    user = service.repo.get("users", payload.get("sub"))
    if not user or user.get("status") != "Active" or user["organization_id"] != payload.get("organization_id"):
        raise HTTPException(401, "Invalid token")
    return service.public_user(user)


def token_response(user):
    return {"access_token": create_jwt({"sub": user["id"], "organization_id": user["organization_id"], "email": user["email"], "roles": user.get("roles", [])}, settings.jwt_secret, settings.jwt_expire_minutes), "refresh_token": service.issue_refresh_token(user), "token_type": "bearer", "expires_in_minutes": settings.jwt_expire_minutes, "user": user}


@app.get("/health", tags=["System"])
def health():
    return {"status": "ok", "app": settings.app_name, "environment": settings.app_env, "email_configured": settings.email_configured}


@app.get("/ready", tags=["System"])
def ready():
    templates = service.repo.count("agreement_templates")
    fields = service.repo.count("field_definitions")
    return {"status": "ready" if templates >= 100 and fields >= 209 else "degraded", "templates": templates, "fields": fields, "production_problems": settings.validate_production()}


@app.post("/api/v1/auth/register", tags=["Auth"], status_code=201)
def register(payload: RegisterRequest):
    result = service.register_organization(payload.organization_name, payload.full_name, payload.email, payload.password)
    response = {"organization": result["organization"], "user": result["user"], "email_simulated": result["email_simulated"]}
    if result["email_simulated"] and settings.app_env != "production":
        response["dev_verification_token"] = result["verification_token"]
    return response


@app.post("/api/v1/auth/login", tags=["Auth"])
def login(payload: LoginRequest, request: Request):
    result = service.authenticate(payload.email, payload.password, request.client.host if request.client else None, request.headers.get("user-agent"))
    return token_response(result["user"])


@app.post("/api/v1/auth/refresh", tags=["Auth"])
def refresh(payload: RefreshRequest):
    user, refresh_token = service.rotate_refresh_token(payload.refresh_token)
    public = service.public_user(user)
    return {"access_token": create_jwt({"sub": public["id"], "organization_id": public["organization_id"], "email": public["email"], "roles": public["roles"]}, settings.jwt_secret, settings.jwt_expire_minutes), "refresh_token": refresh_token, "token_type": "bearer", "user": public}


@app.post("/api/v1/auth/logout", tags=["Auth"])
def logout(payload: RefreshRequest | None = None, user=Depends(current_user)):
    if payload and payload.refresh_token:
        record = service.repo.first("refresh_tokens", token_hash=hash_token(payload.refresh_token))
        if record:
            service.repo.update("refresh_tokens", record["id"], {"revoked_at": __import__("backend.domain", fromlist=["now_iso"]).now_iso()})
    return {"status": "logged_out"}


@app.get("/api/v1/auth/me", tags=["Auth"])
def me(user=Depends(current_user)):
    return user


@app.post("/api/v1/auth/verify-email", tags=["Auth"])
def verify_email(payload: dict):
    return service.verify_email(payload.get("token", ""))


@app.post("/api/v1/auth/forgot-password", tags=["Auth"])
def forgot_password(payload: PasswordResetRequest):
    result = service.request_password_reset(payload.email)
    response = {"message": result["message"], "email_simulated": result["email_simulated"]}
    if result["email_simulated"] and settings.app_env != "production" and result.get("reset_token"):
        response["dev_reset_token"] = result["reset_token"]
    return response


@app.post("/api/v1/auth/reset-password", tags=["Auth"])
def reset_password(payload: PasswordResetConfirm):
    service.reset_password(payload.token, payload.new_password)
    return {"status": "password_reset"}


@app.get("/api/v1/users", tags=["Users"])
def list_users(user=Depends(current_user)):
    return service.list_users(user)


@app.post("/api/v1/users", tags=["Users"], status_code=201)
def create_user(payload: UserCreate, user=Depends(current_user)):
    return service.create_user(user, payload.full_name, payload.email, payload.password, payload.role_name, payload.phone)


@app.patch("/api/v1/users/{user_id}", tags=["Users"])
def update_user(user_id: str, payload: UserUpdate, user=Depends(current_user)):
    return service.update_user(user, user_id, payload.model_dump(exclude_none=True))


@app.delete("/api/v1/users/{user_id}", tags=["Users"])
def delete_user(user_id: str, user=Depends(current_user)):
    service.delete_user(user, user_id)
    return {"status": "deactivated"}


@app.get("/api/v1/roles", tags=["Users"])
def list_roles(user=Depends(current_user)):
    return [r for r in service.repo.list("roles", order_by="name", descending=False) if not r.get("organization_id") or r["organization_id"] == user["organization_id"]]


@app.get("/api/v1/templates", tags=["Templates"])
def list_templates(search: str = "", category: str = "", favorites_only: bool = False, user=Depends(current_user)):
    return service.list_templates(user, search, category, favorites_only)


@app.post("/api/v1/templates", tags=["Templates"], status_code=201)
def create_template(payload: TemplateCreate, user=Depends(current_user)):
    return service.create_template(user, payload.name, payload.category, payload.description, payload.body, payload.relevant_fields)


@app.get("/api/v1/templates/{template_id}", tags=["Templates"])
def get_template(template_id: str, user=Depends(current_user)):
    return service.get_template(user, template_id)


@app.patch("/api/v1/templates/{template_id}", tags=["Templates"])
def update_template(template_id: str, payload: TemplateUpdate, user=Depends(current_user)):
    return service.update_template(user, template_id, payload.model_dump(exclude_none=True))


@app.delete("/api/v1/templates/{template_id}", tags=["Templates"])
def delete_template(template_id: str, user=Depends(current_user)):
    service.delete_template(user, template_id)
    return {"status": "deleted"}


@app.post("/api/v1/templates/{template_id}/favorite", tags=["Templates"])
def favorite_template(template_id: str, user=Depends(current_user)):
    return {"is_favorite": service.toggle_favorite(user, template_id)}


@app.get("/api/v1/templates/{template_id}/preview", tags=["Templates"])
def preview_template(template_id: str, user=Depends(current_user)):
    return service.preview_template(user, template_id)


@app.get("/api/v1/templates/{template_id}/export", tags=["Templates"])
def export_template(template_id: str, user=Depends(current_user)):
    return Response(service.export_template(user, template_id), media_type="application/json", headers={"Content-Disposition": "attachment; filename=template.json"})


@app.post("/api/v1/templates/import", tags=["Templates"], status_code=201)
async def import_template(file: UploadFile = File(...), user=Depends(current_user)):
    return service.import_template(user, await file.read())


@app.get("/api/v1/fields", tags=["Fields"])
def list_fields(section: str = "", user=Depends(current_user)):
    return service.list_fields(user, section or None)


@app.patch("/api/v1/fields/{field_id}", tags=["Fields"])
def update_field(field_id: str, payload: FieldUpdate, user=Depends(current_user)):
    return service.update_field(user, field_id, payload.model_dump(exclude_none=True))


@app.get("/api/v1/agreements", tags=["Agreements"])
def list_agreements(search: str = "", status: str = "", category: str = "", scope: str = "all", page: int = 1, page_size: int = 50, user=Depends(current_user)):
    return service.list_agreements(user, search, status, category, scope, page, min(page_size, 200))


@app.post("/api/v1/agreements", tags=["Agreements"], status_code=201)
def create_agreement(payload: AgreementCreate, user=Depends(current_user)):
    return service.create_agreement(user, payload.template_id, payload.title, payload.values, payload.body_override)


@app.get("/api/v1/agreements/{agreement_id}", tags=["Agreements"])
def get_agreement(agreement_id: str, user=Depends(current_user)):
    return service.get_agreement(user, agreement_id)


@app.patch("/api/v1/agreements/{agreement_id}", tags=["Agreements"])
def update_agreement(agreement_id: str, payload: AgreementUpdate, user=Depends(current_user)):
    return service.update_agreement(user, agreement_id, payload.title, payload.values, payload.body, payload.expected_row_version)


@app.delete("/api/v1/agreements/{agreement_id}", tags=["Agreements"])
def delete_agreement(agreement_id: str, user=Depends(current_user)):
    service.delete_agreement(user, agreement_id)
    return {"status": "deleted"}


@app.post("/api/v1/agreements/{agreement_id}/duplicate", tags=["Agreements"])
def duplicate_agreement(agreement_id: str, user=Depends(current_user)):
    return service.duplicate_agreement(user, agreement_id)


@app.post("/api/v1/agreements/{agreement_id}/archive", tags=["Agreements"])
def archive_agreement(agreement_id: str, user=Depends(current_user)):
    return service.archive_agreement(user, agreement_id)


@app.post("/api/v1/agreements/{agreement_id}/restore", tags=["Agreements"])
def restore_agreement(agreement_id: str, user=Depends(current_user)):
    return service.restore_agreement(user, agreement_id)


@app.get("/api/v1/agreements/{agreement_id}/versions", tags=["Agreements"])
def agreement_versions(agreement_id: str, user=Depends(current_user)):
    return service.get_agreement(user, agreement_id)["versions"]


@app.get("/api/v1/agreements/{agreement_id}/history", tags=["Agreements"])
def agreement_history(agreement_id: str, user=Depends(current_user)):
    return service.agreement_history(user, agreement_id)


@app.post("/api/v1/agreements/{agreement_id}/comments", tags=["Agreements"], status_code=201)
def add_comment(agreement_id: str, payload: CommentCreate, user=Depends(current_user)):
    return service.add_comment(user, agreement_id, payload.comment, payload.visibility)


@app.post("/api/v1/agreements/{agreement_id}/share", tags=["Agreements"])
def share_agreement(agreement_id: str, payload: ShareRequest, user=Depends(current_user)):
    return service.share_agreement(user, agreement_id, payload.email, payload.permission)


@app.post("/api/v1/agreements/{agreement_id}/attachments", tags=["Agreements"], status_code=201)
async def upload_attachment(agreement_id: str, file: UploadFile = File(...), user=Depends(current_user)):
    return service.upload_attachment(user, agreement_id, file.filename, await file.read(), file.content_type or "application/octet-stream")


@app.get("/api/v1/agreements/{agreement_id}/attachments/{attachment_id}/download", tags=["Agreements"])
def download_attachment(agreement_id: str, attachment_id: str, user=Depends(current_user)):
    data, file_name, mime = service.download_attachment(user, agreement_id, attachment_id)
    return Response(data, media_type=mime, headers={"Content-Disposition": f"attachment; filename={file_name}"})


@app.delete("/api/v1/agreements/{agreement_id}/attachments/{attachment_id}", tags=["Agreements"])
def delete_attachment(agreement_id: str, attachment_id: str, user=Depends(current_user)):
    service.delete_attachment(user, agreement_id, attachment_id)
    return {"status": "deleted"}


@app.get("/api/v1/agreements/{agreement_id}/download", tags=["Documents"])
def download_agreement(agreement_id: str, format: str = "pdf", user=Depends(current_user)):
    result = service.generate_document(user, agreement_id, format)
    return Response(result["data"], media_type=result["mime_type"], headers={"Content-Disposition": f"attachment; filename={result['file_name']}", "X-Document-SHA256": result["checksum"]})


@app.get("/api/v1/agreements/{agreement_id}/completion-certificate", tags=["Documents"])
def completion_certificate(agreement_id: str, user=Depends(current_user)):
    result = service.completion_certificate(user, agreement_id)
    return Response(result["data"], media_type=result["mime_type"], headers={"Content-Disposition": f"attachment; filename={result['file_name']}", "X-Document-SHA256": result["checksum"]})


@app.post("/api/v1/agreements/{agreement_id}/submit-review", tags=["Approvals"])
def submit_review(agreement_id: str, payload: ReviewRequest, user=Depends(current_user)):
    return service.submit_for_review(user, agreement_id, payload.reviewer_email, payload.approver_email)


@app.get("/api/v1/approvals/pending", tags=["Approvals"])
def pending_approvals(user=Depends(current_user)):
    return service.pending_approvals(user)


@app.post("/api/v1/agreements/{agreement_id}/approval-action", tags=["Approvals"])
def approval_action(agreement_id: str, payload: ApprovalAction, user=Depends(current_user)):
    return service.approval_action(user, agreement_id, payload.action, payload.comments)


@app.post("/api/v1/agreements/{agreement_id}/send", tags=["Signing"])
def send_agreement(agreement_id: str, payload: SendAgreementRequest, request: Request, user=Depends(current_user)):
    return service.send_agreement(user, agreement_id, [r.model_dump() for r in payload.recipients], payload.workflow_type, payload.expiry_date, payload.reminder_frequency, payload.message, request.headers.get("idempotency-key"))


@app.post("/api/v1/agreements/{agreement_id}/cancel-signing", tags=["Signing"])
def cancel_signing(agreement_id: str, user=Depends(current_user)):
    service.cancel_signing(user, agreement_id)
    return {"status": "cancelled"}


@app.get("/api/v1/signing/requests", tags=["Signing"])
def signing_requests(user=Depends(current_user)):
    return service.list_signing_requests(user)


@app.get("/api/v1/signing/recipients/{recipient_id}", tags=["Signing"])
def signing_context(recipient_id: str, user=Depends(current_user)):
    return service.signing_context(recipient_id=recipient_id, actor=user)


@app.patch("/api/v1/signing/recipients/{recipient_id}/fields", tags=["Signing"])
def signing_fields(recipient_id: str, payload: SigningFieldsUpdate, user=Depends(current_user)):
    return service.recipient_save_fields(recipient_id, payload.values, actor=user)


@app.post("/api/v1/signing/recipients/{recipient_id}/sign", tags=["Signing"])
def sign(recipient_id: str, payload: SignRequest, request: Request, user=Depends(current_user)):
    return service.sign_agreement(recipient_id, payload.method, payload.consent, payload.signature_data_url, None, payload.typed_name, payload.font_name, payload.location, payload.field_values, actor=user, ip_address=request.client.host if request.client else None, user_agent=request.headers.get("user-agent"), idempotency_key=request.headers.get("idempotency-key"))


@app.post("/api/v1/signing/recipients/{recipient_id}/sign-upload", tags=["Signing"])
async def sign_upload(recipient_id: str, file: UploadFile = File(...), consent: bool = True, user=Depends(current_user)):
    return service.sign_agreement(recipient_id, "upload", consent, upload_bytes=await file.read(), actor=user)


@app.post("/api/v1/signing/recipients/{recipient_id}/decline", tags=["Signing"])
def decline(recipient_id: str, payload: DeclineRequest, user=Depends(current_user)):
    service.decline_signing(recipient_id, payload.reason, actor=user)
    return {"status": "declined"}


@app.post("/api/v1/signing/recipients/{recipient_id}/request-changes", tags=["Signing"])
def request_changes(recipient_id: str, payload: ChangesRequest, user=Depends(current_user)):
    service.recipient_request_changes(recipient_id, payload.comment, actor=user)
    return {"status": "changes_requested"}


@app.post("/api/v1/signing/recipients/{recipient_id}/remind", tags=["Signing"])
def remind(recipient_id: str, user=Depends(current_user)):
    return service.remind_recipient(user, recipient_id)


@app.get("/api/v1/signing/recipients/{recipient_id}/evidence", tags=["Signing"])
def evidence(recipient_id: str, user=Depends(current_user)):
    return service.signing_evidence(user, recipient_id)


@app.get("/api/v1/signing/token/{token}", tags=["Signing"])
def signing_by_token(token: str):
    return service.signing_context(token=token)


@app.patch("/api/v1/signing/token/{token}/fields", tags=["Signing"])
def signing_token_fields(token: str, payload: SigningFieldsUpdate):
    context = service.signing_context(token=token, mark_viewed=False)
    return service.recipient_save_fields(context["recipient"]["id"], payload.values, token=token)


@app.post("/api/v1/signing/token/{token}/sign", tags=["Signing"])
def sign_by_token(token: str, payload: SignRequest, request: Request):
    context = service.signing_context(token=token, mark_viewed=False)
    return service.sign_agreement(context["recipient"]["id"], payload.method, payload.consent, payload.signature_data_url, None, payload.typed_name, payload.font_name, payload.location, payload.field_values, token=token, ip_address=request.client.host if request.client else None, user_agent=request.headers.get("user-agent"), idempotency_key=request.headers.get("idempotency-key"))


@app.post("/api/v1/signing/token/{token}/decline", tags=["Signing"])
def decline_by_token(token: str, payload: DeclineRequest):
    context = service.signing_context(token=token, mark_viewed=False)
    service.decline_signing(context["recipient"]["id"], payload.reason, token=token)
    return {"status": "declined"}


@app.get("/api/v1/contacts", tags=["Contacts"])
def list_contacts(search: str = "", user=Depends(current_user)):
    return service.list_contacts(user, search)


@app.post("/api/v1/contacts", tags=["Contacts"], status_code=201)
def create_contact(payload: ContactCreate, user=Depends(current_user)):
    return service.create_contact(user, **payload.model_dump())


@app.patch("/api/v1/contacts/{contact_id}", tags=["Contacts"])
def update_contact(contact_id: str, payload: ContactUpdate, user=Depends(current_user)):
    return service.update_contact(user, contact_id, payload.model_dump(exclude_none=True))


@app.delete("/api/v1/contacts/{contact_id}", tags=["Contacts"])
def delete_contact(contact_id: str, user=Depends(current_user)):
    service.delete_contact(user, contact_id)
    return {"status": "deleted"}


@app.get("/api/v1/notifications", tags=["Notifications"])
def notifications(user=Depends(current_user)):
    return service.list_notifications(user)


@app.post("/api/v1/notifications/{notification_id}/read", tags=["Notifications"])
def read_notification(notification_id: str, user=Depends(current_user)):
    return service.mark_notification_read(user, notification_id)


@app.post("/api/v1/notifications/read-all", tags=["Notifications"])
def read_all_notifications(user=Depends(current_user)):
    service.mark_all_notifications_read(user)
    return {"status": "read"}


@app.get("/api/v1/communications", tags=["Communications"])
def communications(user=Depends(current_user)):
    return service.communication_history(user)


@app.get("/api/v1/dashboard", tags=["Reports"])
def dashboard(user=Depends(current_user)):
    return service.dashboard(user)


@app.get("/api/v1/reports", tags=["Reports"])
def reports(user=Depends(current_user)):
    return service.reports(user)


@app.get("/api/v1/audit-logs", tags=["Admin"])
def audit_logs(search: str = "", user=Depends(current_user)):
    return service.audit_logs(user, search)


@app.get("/api/v1/settings/{key}", tags=["Admin"])
def get_setting(key: str, user=Depends(current_user)):
    return {"key": key, "value": service.get_setting(user["organization_id"], key)}


@app.put("/api/v1/settings/{key}", tags=["Admin"])
def put_setting(key: str, payload: SettingUpdate, user=Depends(current_user)):
    return service.set_setting(user, key, payload.value)


@app.get("/api/v1/api-clients", tags=["Admin"])
def api_clients(user=Depends(current_user)):
    return service.list_api_clients(user)


@app.post("/api/v1/api-clients", tags=["Admin"], status_code=201)
def create_api_client(payload: ApiClientCreate, user=Depends(current_user)):
    return service.create_api_client(user, payload.name, payload.scopes)


@app.post("/api/v1/api-clients/{client_id}/revoke", tags=["Admin"])
def revoke_api_client(client_id: str, user=Depends(current_user)):
    return service.revoke_api_client(user, client_id)


@app.post("/api/v1/backup", tags=["Admin"])
def backup(user=Depends(current_user)):
    result = service.backup_export(user)
    return Response(result["data"], media_type="application/zip", headers={"Content-Disposition": "attachment; filename=agreement-backup.zip", "X-Backup-SHA256": result["checksum"]})


@app.post("/api/v1/jobs/run", tags=["Admin"])
def run_jobs(user=Depends(current_user)):
    service.require_role(user, "Super Administrator", "Organization Administrator")
    return service.process_background_jobs()


@app.post("/api/v1/webhooks/email", tags=["Webhooks"])
def email_webhook(payload: dict, x_webhook_secret: str | None = Header(default=None)):
    expected = os.getenv("EMAIL_WEBHOOK_SECRET")
    if expected and x_webhook_secret != expected:
        raise HTTPException(401, "Invalid webhook secret")
    provider_id = payload.get("provider_message_id")
    status = payload.get("status", "delivered")
    message = service.repo.first("email_messages", provider_message_id=provider_id) if provider_id else None
    service.repo.insert("webhook_events", {"provider": payload.get("provider", "email"), "event_type": status, "provider_event_id": provider_id, "payload": payload, "signature_valid": True, "processed_at": __import__("backend.domain", fromlist=["now_iso"]).now_iso(), "status": "processed"})
    if message:
        service.repo.update("email_messages", message["id"], {"status": status})
    return {"status": "processed", "matched": bool(message)}
