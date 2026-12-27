"""Domain rules shared by Streamlit, FastAPI, workers, and tests."""
from __future__ import annotations

import base64
import hashlib
import io
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

STATUSES = ["Draft", "Pending Review", "Changes Requested", "Approved", "Ready to Send", "Sent", "Viewed", "Partially Signed", "Completed", "Declined", "Expired", "Cancelled", "Archived"]
TRANSITIONS = {
    "Draft": {"Pending Review", "Approved", "Ready to Send", "Sent", "Cancelled", "Archived"},
    "Pending Review": {"Changes Requested", "Approved", "Cancelled", "Archived"},
    "Changes Requested": {"Draft", "Pending Review", "Cancelled", "Archived"},
    "Approved": {"Ready to Send", "Sent", "Draft", "Cancelled", "Archived"},
    "Ready to Send": {"Sent", "Draft", "Cancelled", "Archived"},
    "Sent": {"Viewed", "Partially Signed", "Completed", "Declined", "Expired", "Cancelled"},
    "Viewed": {"Partially Signed", "Completed", "Declined", "Expired", "Cancelled"},
    "Partially Signed": {"Completed", "Declined", "Expired", "Cancelled"},
    "Completed": {"Archived"},
    "Declined": {"Draft", "Archived"},
    "Expired": {"Draft", "Archived"},
    "Cancelled": {"Draft", "Archived"},
    "Archived": {"Draft"},
}
ROLES = ["Super Administrator", "Organization Administrator", "Agreement Creator", "Reviewer", "Approver", "Signatory", "Viewer"]
PERMISSIONS = ["system.configure", "organization.manage", "users.manage", "templates.manage", "fields.manage", "agreements.create", "agreements.edit_own", "agreements.review", "agreements.sign", "agreements.view", "agreements.download", "audit.view", "backup.manage", "reports.view", "integrations.configure"]
ROLE_PERMISSIONS = {
    "Super Administrator": PERMISSIONS,
    "Organization Administrator": ["organization.manage", "users.manage", "templates.manage", "fields.manage", "agreements.create", "agreements.edit_own", "agreements.review", "agreements.view", "agreements.download", "audit.view", "reports.view"],
    "Agreement Creator": ["agreements.create", "agreements.edit_own", "agreements.view", "agreements.download"],
    "Reviewer": ["agreements.review", "agreements.view", "agreements.download"],
    "Approver": ["agreements.review", "agreements.view", "agreements.download", "reports.view"],
    "Signatory": ["agreements.sign", "agreements.view", "agreements.download"],
    "Viewer": ["agreements.view"],
}


class ServiceError(Exception):
    def __init__(self, message: str, status_code: int = 400, code: str = "bad_request"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def now_iso() -> str:
    return now_utc().isoformat()


def parse_dt(value):
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    text = str(value).replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        parsed = datetime.strptime(str(value)[:10], "%Y-%m-%d")
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (value or "").lower()).strip("_") or "item"


def validate_email(email: str) -> str:
    email = (email or "").strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise ServiceError("Enter a valid email address", 422, "invalid_email")
    return email


def validate_phone(phone: str) -> str:
    phone = (phone or "").strip()
    if phone and not re.match(r"^[+0-9][0-9\s\-()]{6,20}$", phone):
        raise ServiceError("Enter a valid phone number", 422, "invalid_phone")
    return phone


def validate_location(location: dict | None, policy: str = "optional") -> dict:
    policy = (policy or "optional").lower()
    if policy == "disabled":
        return {"consent_status": "not_requested", "permission_status": "disabled"}
    if not location:
        if policy == "required":
            raise ServiceError("Location permission is required for this agreement", 422, "location_required")
        return {"consent_status": "declined", "permission_status": "denied"}
    permission = str(location.get("permission_status") or location.get("status") or "").lower()
    if permission in ("denied", "unavailable", "timeout", "error"):
        if policy == "required":
            raise ServiceError("Location could not be captured. Check browser permission and retry", 422, "location_required")
        return {"consent_status": "declined", "permission_status": permission, "timezone": location.get("timezone")}
    try:
        lat = float(location["latitude"])
        lng = float(location["longitude"])
        accuracy = float(location.get("accuracy") or 0)
    except Exception:
        raise ServiceError("Invalid location coordinates", 422, "invalid_location")
    if not -90 <= lat <= 90:
        raise ServiceError("Latitude must be between -90 and 90", 422, "invalid_latitude")
    if not -180 <= lng <= 180:
        raise ServiceError("Longitude must be between -180 and 180", 422, "invalid_longitude")
    if accuracy < 0:
        raise ServiceError("Location accuracy cannot be negative", 422, "invalid_accuracy")
    tz_name = location.get("timezone") or "Asia/Kolkata"
    local = format_local(now_utc(), tz_name)
    return {"consent_status": "granted", "permission_status": "granted", "latitude": lat, "longitude": lng, "accuracy": accuracy, "captured_at": location.get("captured_at") or now_iso(), "timezone": tz_name, **local}


def format_local(moment: datetime, timezone_name: str = "Asia/Kolkata") -> dict:
    try:
        tz = ZoneInfo(timezone_name)
    except Exception:
        tz = ZoneInfo("Asia/Kolkata")
        timezone_name = "Asia/Kolkata"
    local = parse_dt(moment).astimezone(tz)
    return {"local_date": local.strftime("%d %B %Y"), "local_time": local.strftime("%I:%M %p").lstrip("0"), "weekday": local.strftime("%A"), "timezone": timezone_name}


def checksum_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def checksum_text(text: str) -> str:
    return checksum_bytes((text or "").encode("utf-8"))


def render_placeholders(text: str, values: dict) -> str:
    def replace(match):
        key = match.group(1).strip()
        value = values.get(key, "")
        return "" if value is None else str(value)
    return re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", replace, text or "")


def process_signature_image(data: bytes, max_mb: int = 2) -> bytes:
    if not data:
        raise ServiceError("Signature image is empty", 422, "empty_signature")
    if len(data) > max_mb * 1024 * 1024:
        raise ServiceError(f"Signature image must be {max_mb} MB or smaller", 422, "signature_too_large")
    if not (data.startswith(b"\x89PNG") or data.startswith(b"\xff\xd8\xff")):
        raise ServiceError("Only PNG or JPEG signature images are accepted", 422, "invalid_signature_type")
    try:
        from PIL import Image
        image = Image.open(io.BytesIO(data))
        image.verify()
        image = Image.open(io.BytesIO(data)).convert("RGBA")
    except ServiceError:
        raise
    except Exception:
        raise ServiceError("Signature image could not be read", 422, "invalid_signature_image")
    if image.width < 20 or image.height < 10:
        raise ServiceError("Signature image is too small", 422, "signature_too_small")
    alpha = image.getchannel("A")
    bbox = alpha.getbbox()
    if bbox:
        image = image.crop(bbox)
    # Reject a fully blank transparent or white image.
    pixels = image.resize((1, 1)).getpixel((0, 0))
    if pixels[3] == 0:
        raise ServiceError("Signature appears blank", 422, "blank_signature")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def data_url_to_bytes(data_url: str) -> bytes:
    if not data_url:
        raise ServiceError("Signature is required", 422, "signature_required")
    if "," in data_url and data_url.startswith("data:"):
        data_url = data_url.split(",", 1)[1]
    try:
        return base64.b64decode(data_url, validate=True)
    except Exception:
        raise ServiceError("Signature data is invalid", 422, "invalid_signature_data")


def bytes_to_data_url(data: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64," + base64.b64encode(data).decode()


def typed_signature_image(name: str, font_name: str = "Script") -> bytes:
    name = (name or "").strip()
    if len(name) < 2:
        raise ServiceError("Type your full name for a typed signature", 422, "typed_signature_required")
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGBA", (720, 220), (255, 255, 255, 0))
    draw = ImageDraw.Draw(image)
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    font = None
    for path in candidates:
        try:
            font = ImageFont.truetype(path, 64)
            break
        except Exception:
            continue
    if font is None:
        font = ImageFont.load_default()
    draw.text((30, 70), name, fill=(20, 32, 64, 255), font=font)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return process_signature_image(output.getvalue())


def sanitize_filename(name: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name or "document").strip("-.")
    return name or "document"
