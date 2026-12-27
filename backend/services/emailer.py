"""Transactional email rendering and delivery.

When SMTP is not configured, messages are stored as simulated and are never
reported as delivered.
"""
from __future__ import annotations

import json
import smtplib
from email.message import EmailMessage
from pathlib import Path

from backend.domain import render_placeholders

ROOT = Path(__file__).resolve().parents[2]
EMAIL_DIR = ROOT / "templates" / "emails"


def email_subject(template_key: str, values: dict) -> str:
    manifest_path = EMAIL_DIR / "manifest.json"
    subject = template_key.replace("_", " ").title()
    if manifest_path.exists():
        for item in json.loads(manifest_path.read_text(encoding="utf-8")):
            if item["key"] == template_key:
                subject = item["subject"]
                break
    return render_placeholders(subject, values)


def render_email(template_key: str, values: dict) -> tuple[str, str, str]:
    defaults = {
        "app_name": "Agreement Management System",
        "recipient_name": "there",
        "sender_name": "Agreement Management System",
        "agreement_title": "Agreement",
        "message": "",
        "action_url": "",
        "expiry": "",
        "support_contact": "support@example.com",
    }
    merged = {**defaults, **{k: "" if v is None else str(v) for k, v in values.items()}}
    subject = email_subject(template_key, merged)
    text_path = EMAIL_DIR / f"{template_key}.txt"
    html_path = EMAIL_DIR / f"{template_key}.html"
    text = render_placeholders(text_path.read_text(encoding="utf-8"), merged) if text_path.exists() else merged["message"]
    html = render_placeholders(html_path.read_text(encoding="utf-8"), merged) if html_path.exists() else f"<p>{merged['message']}</p>"
    return subject, text, html


def send_smtp(settings, recipient_email: str, subject: str, text: str, html: str) -> str:
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = recipient_email
    message["Subject"] = subject
    message.set_content(text)
    message.add_alternative(html, subtype="html")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
        if settings.smtp_use_tls:
            server.starttls()
        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)
        result = server.send_message(message)
    if result:
        raise RuntimeError(f"SMTP rejected recipients: {result}")
    return "smtp-accepted"
