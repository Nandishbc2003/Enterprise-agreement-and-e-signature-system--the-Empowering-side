"""Pydantic request schemas for the REST API."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    organization_name: str
    full_name: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class PasswordResetRequest(BaseModel):
    email: str


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str


class UserCreate(BaseModel):
    full_name: str
    email: str
    password: str
    role_name: str = "Agreement Creator"
    phone: str = ""


class UserUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    status: str | None = None
    role_name: str | None = None
    profile: dict[str, Any] | None = None


class TemplateCreate(BaseModel):
    name: str
    category: str = "Custom"
    description: str = ""
    body: str
    relevant_fields: list[str] = Field(default_factory=list)


class TemplateUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    description: str | None = None
    usage_instructions: str | None = None
    body: str | None = None
    relevant_fields: list[str] | None = None
    jurisdiction: str | None = None
    language: str | None = None
    is_active: bool | None = None
    status: str | None = None
    change_note: str = "Updated"


class FieldUpdate(BaseModel):
    label: str | None = None
    required: bool | None = None
    default_value: str | None = None
    options: list[str] | None = None
    validation: dict[str, Any] | None = None
    visibility: dict[str, Any] | None = None
    sort_order: int | None = None
    is_active: bool | None = None
    field_type: str | None = None


class AgreementCreate(BaseModel):
    template_id: str
    title: str
    values: dict[str, Any] = Field(default_factory=dict)
    body_override: str | None = None


class AgreementUpdate(BaseModel):
    title: str | None = None
    values: dict[str, Any] = Field(default_factory=dict)
    body: str | None = None
    expected_row_version: int | None = None


class CommentCreate(BaseModel):
    comment: str
    visibility: str = "internal"


class ShareRequest(BaseModel):
    email: str
    permission: str = "view"


class ReviewRequest(BaseModel):
    reviewer_email: str = ""
    approver_email: str = ""


class ApprovalAction(BaseModel):
    action: str
    comments: str = ""


class RecipientInput(BaseModel):
    name: str
    email: str
    recipient_role: str = "Signer"
    permission: str = "sign"
    sequence_order: int | None = None
    assigned_fields: list[str] = Field(default_factory=list)


class SendAgreementRequest(BaseModel):
    recipients: list[RecipientInput]
    workflow_type: str = "Sequential"
    expiry_date: str | None = None
    reminder_frequency: str = "Weekly"
    message: str = ""


class SigningFieldsUpdate(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)


class DeclineRequest(BaseModel):
    reason: str = ""


class ChangesRequest(BaseModel):
    comment: str


class SignRequest(BaseModel):
    method: str = "draw"
    consent: bool
    signature_data_url: str | None = None
    typed_name: str | None = None
    font_name: str = "Script"
    location: dict[str, Any] | None = None
    field_values: dict[str, Any] = Field(default_factory=dict)


class ContactCreate(BaseModel):
    name: str
    email: str
    phone: str = ""
    company: str = ""
    designation: str = ""
    address: str = ""
    contact_type: str = "Signatory"
    notes: str = ""


class ContactUpdate(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    company: str | None = None
    designation: str | None = None
    address: str | None = None
    contact_type: str | None = None
    notes: str | None = None


class SettingUpdate(BaseModel):
    value: Any


class ApiClientCreate(BaseModel):
    name: str
    scopes: list[str] = Field(default_factory=lambda: ["agreements:read"])
