"""External provider configuration checks.

SMTP and S3-compatible storage are configured through environment variables.
Certificate-backed digital signatures, Aadhaar eSign, and qualified providers
require a contracted provider account, certificates, and provider-specific
credentials. The application does not fake those integrations.
"""
from __future__ import annotations

import os


def integration_status(settings) -> dict:
    return {
        "smtp": {"configured": settings.email_configured, "host": settings.smtp_host or None, "from": settings.email_from},
        "object_storage": {"configured": bool(settings.storage_bucket), "bucket": settings.storage_bucket or None, "mode": "S3-compatible" if settings.storage_bucket else "database-local"},
        "certificate_digital_signature": {"configured": bool(os.getenv("DSC_PROVIDER_API_KEY")), "provider": os.getenv("DSC_PROVIDER_NAME") or None, "note": "Requires provider contract and signer certificate"},
        "aadhaar_esign": {"configured": bool(os.getenv("AADHAAR_ESIGN_API_KEY")), "provider": os.getenv("AADHAAR_ESIGN_PROVIDER") or None, "note": "Requires authorized ESP integration"},
        "webhooks": {"configured": bool(os.getenv("EMAIL_WEBHOOK_SECRET"))},
    }
