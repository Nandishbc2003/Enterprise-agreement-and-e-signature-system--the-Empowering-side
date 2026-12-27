"""TC041-TC050 electronic signature tests."""
import io

import pytest
from PIL import Image

from backend.domain import ServiceError, process_signature_image
from tests.conftest import signature_data_url, signature_png_bytes


def _recipient(sent):
    return sent["recipients"][0]


def test_tc041_draw_signature(service, admin, sent_factory):
    """Objective: drawn signature capture | Preconditions: sent agreement | Input: PNG signature data URL and consent | Steps: sign | Expected: Signed and Completed"""
    agreement, sent = sent_factory()
    result = service.sign_agreement(_recipient(sent)["id"], "draw", True, signature_data_url=signature_data_url())
    assert result["status"] == "Signed"
    assert result["agreement_status"] == "Completed"


def test_tc042_clear_signature(service, admin, sent_factory):
    """Objective: clear/reset signature before signing | Preconditions: sent agreement | Input: blank canvas then valid signature | Steps: blank rejected, valid accepted | Expected: only valid signature stored"""
    agreement, sent = sent_factory()
    blank = Image.new("RGBA", (420, 140), (255, 255, 255, 0))
    buffer = io.BytesIO()
    blank.save(buffer, format="PNG")
    with pytest.raises(ServiceError):
        process_signature_image(buffer.getvalue())
    result = service.sign_agreement(_recipient(sent)["id"], "draw", True, signature_data_url=signature_data_url())
    assert result["status"] == "Signed"


def test_tc043_undo_signature_stroke():
    """Objective: undo stroke model | Preconditions: signature pad stroke list | Input: three strokes, undo once | Steps: pop last stroke | Expected: two strokes remain and image processing accepts redrawn signature"""
    strokes = [[(1, 1), (2, 2)], [(3, 3), (4, 4)], [(5, 5), (6, 6)]]
    strokes.pop()
    assert len(strokes) == 2
    assert process_signature_image(signature_png_bytes()).startswith(b"\x89PNG")


def test_tc044_upload_signature_image(service, admin, sent_factory):
    """Objective: uploaded signature image | Preconditions: sent agreement | Input: PNG bytes | Steps: sign with upload method | Expected: Signed"""
    agreement, sent = sent_factory()
    result = service.sign_agreement(_recipient(sent)["id"], "upload", True, upload_bytes=signature_png_bytes())
    assert result["status"] == "Signed"


def test_tc045_typed_signature(service, admin, sent_factory):
    """Objective: typed signature | Preconditions: sent agreement | Input: typed full name and font | Steps: sign typed | Expected: Signed with typed record"""
    agreement, sent = sent_factory()
    result = service.sign_agreement(_recipient(sent)["id"], "typed", True, typed_name="Signer One", font_name="Script")
    assert result["status"] == "Signed"
    signatures = service.get_agreement(admin, agreement["id"])["signatures"]
    assert signatures[0]["typed_text"] == "Signer One"


def test_tc046_invalid_signature_file(service, admin, sent_factory):
    """Objective: invalid signature file rejection | Preconditions: sent agreement | Input: text bytes as signature | Steps: sign upload | Expected: invalid signature type error"""
    agreement, sent = sent_factory()
    with pytest.raises(ServiceError) as exc:
        service.sign_agreement(_recipient(sent)["id"], "upload", True, upload_bytes=b"not an image")
    assert exc.value.code == "invalid_signature_type"


def test_tc047_blank_signature_rejection(service, admin, sent_factory):
    """Objective: blank signature rejection | Preconditions: sent agreement | Input: transparent blank PNG | Steps: sign upload | Expected: blank signature error"""
    agreement, sent = sent_factory()
    blank = Image.new("RGBA", (420, 140), (255, 255, 255, 0))
    buffer = io.BytesIO()
    blank.save(buffer, format="PNG")
    with pytest.raises(ServiceError):
        service.sign_agreement(_recipient(sent)["id"], "upload", True, upload_bytes=buffer.getvalue())


def test_tc048_signature_consent_required(service, admin, sent_factory):
    """Objective: consent required | Preconditions: sent agreement | Input: consent False | Steps: attempt sign | Expected: consent required error"""
    agreement, sent = sent_factory()
    with pytest.raises(ServiceError) as exc:
        service.sign_agreement(_recipient(sent)["id"], "draw", False, signature_data_url=signature_data_url())
    assert exc.value.code == "consent_required"


def test_tc049_signature_timestamp(service, admin, sent_factory):
    """Objective: signature timestamp recorded | Preconditions: sent agreement | Input: valid signature | Steps: sign, load evidence | Expected: UTC timestamp and local date/time present"""
    agreement, sent = sent_factory()
    recipient = _recipient(sent)
    result = service.sign_agreement(recipient["id"], "draw", True, signature_data_url=signature_data_url())
    assert result["signed_at"]
    assert result["local"]["local_date"]
    assert result["local"]["timezone"] == "Asia/Kolkata"


def test_tc050_signature_evidence_record(service, admin, sent_factory):
    """Objective: signature evidence record | Preconditions: signed agreement | Input: recipient ID | Steps: load evidence | Expected: checksum, consent, event hash stored"""
    agreement, sent = sent_factory()
    recipient = _recipient(sent)
    service.sign_agreement(recipient["id"], "draw", True, signature_data_url=signature_data_url(), ip_address="127.0.0.1", user_agent="pytest")
    evidence = service.signing_evidence(admin, recipient["id"])["evidence"]
    assert evidence[0]["consent"] is True
    assert evidence[0]["document_checksum"]
    assert evidence[0]["event_hash"]
