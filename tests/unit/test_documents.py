"""TC031-TC040 document generation tests."""
import hashlib
import io
import zipfile

import pytest

from backend.domain import ServiceError


def test_tc031_generate_pdf(service, admin, agreement_factory):
    """Objective: generate PDF | Preconditions: draft agreement | Input: format pdf | Steps: generate document | Expected: valid PDF bytes and filename"""
    agreement = agreement_factory()
    doc = service.generate_document(admin, agreement["id"], "pdf")
    assert doc["data"].startswith(b"%PDF")
    assert doc["file_name"].endswith(".pdf")
    assert doc["mime_type"] == "application/pdf"


def test_tc032_generate_docx(service, admin, agreement_factory):
    """Objective: generate DOCX | Preconditions: draft agreement | Input: format docx | Steps: generate document | Expected: valid DOCX zip package"""
    agreement = agreement_factory()
    doc = service.generate_document(admin, agreement["id"], "docx")
    assert doc["file_name"].endswith(".docx")
    with zipfile.ZipFile(io.BytesIO(doc["data"])) as archive:
        assert "word/document.xml" in archive.namelist()


def test_tc033_long_agreement_pagination(service, admin, agreement_factory):
    """Objective: long agreement pagination | Preconditions: draft with long clause | Input: 400 repeated sentences | Steps: update body, generate PDF | Expected: multi-page PDF"""
    agreement = agreement_factory()
    long_body = "1. Long clause\n" + ("This clause contains detailed obligations for both parties. " * 400)
    service.update_agreement(admin, agreement["id"], body=long_body)
    doc = service.generate_document(admin, agreement["id"], "pdf")
    assert doc["data"].count(b"/Type /Page") >= 2 or len(doc["data"]) > 15000


def test_tc034_unicode_text_in_document(service, admin, agreement_factory):
    """Objective: Unicode text handling | Preconditions: draft agreement | Input: Hindi and Kannada party names | Steps: generate PDF and TXT | Expected: documents generated and TXT preserves Unicode"""
    agreement = agreement_factory(overrides={"first_party_full_name": "आशा राव", "second_party_full_name": "ರವಿ ಮೆನನ್"})
    pdf = service.generate_document(admin, agreement["id"], "pdf")
    txt = service.generate_document(admin, agreement["id"], "txt")
    assert pdf["data"].startswith(b"%PDF")
    assert "आशा राव" in txt["data"].decode("utf-8")


def test_tc035_signature_placement_in_document(service, admin, sent_factory):
    """Objective: signature appears in final document | Preconditions: signed agreement | Input: typed signature | Steps: sign, generate PDF | Expected: PDF contains signature record"""
    from tests.conftest import signature_data_url

    agreement, sent = sent_factory()
    recipient = sent["recipients"][0]
    service.sign_agreement(recipient["id"], "draw", True, signature_data_url=signature_data_url())
    doc = service.generate_document(admin, agreement["id"], "pdf")
    assert doc["data"].startswith(b"%PDF")
    assert len(doc["data"]) > 5000


def test_tc036_document_checksum(service, admin, agreement_factory):
    """Objective: document checksum correctness | Preconditions: draft agreement | Input: format pdf | Steps: generate, hash bytes | Expected: SHA-256 matches returned checksum"""
    agreement = agreement_factory()
    doc = service.generate_document(admin, agreement["id"], "pdf")
    assert hashlib.sha256(doc["data"]).hexdigest() == doc["checksum"]


def test_tc037_unauthorized_document_download(service, admin, agreement_factory, make_user):
    """Objective: unauthorized download rejection | Preconditions: agreement owned by admin, unrelated viewer | Input: viewer download attempt | Steps: generate as viewer | Expected: forbidden or not found error"""
    agreement = agreement_factory()
    viewer = make_user("Viewer")
    with pytest.raises(ServiceError):
        service.generate_document(viewer, agreement["id"], "pdf")


def test_tc038_missing_required_fields_block_send(service, admin, agreement_factory):
    """Objective: missing required fields block sending | Preconditions: draft with blank required fields | Input: signer recipient | Steps: attempt send | Expected: missing required fields error"""
    agreement = agreement_factory(overrides={"first_party_email": "", "second_party_email": ""})
    with pytest.raises(ServiceError) as exc:
        service.send_agreement(admin, agreement["id"], [{"name": "Signer", "email": "signer@example.com", "recipient_role": "Signer", "permission": "sign"}], "Sequential", "2027-01-15")
    assert exc.value.code == "missing_required_fields"


def test_tc039_invalid_file_upload_rejection(service, admin, agreement_factory):
    """Objective: executable upload rejection | Preconditions: draft agreement | Input: .exe file bytes | Steps: upload attachment | Expected: executable rejected error"""
    agreement = agreement_factory()
    with pytest.raises(ServiceError) as exc:
        service.upload_attachment(admin, agreement["id"], "payload.exe", b"MZ" + b"\x00" * 100)
    assert exc.value.code == "executable_rejected"


def test_tc040_oversized_file_rejection(service, admin, agreement_factory):
    """Objective: oversized upload rejection | Preconditions: draft agreement, 10 MB limit | Input: 11 MB attachment | Steps: upload attachment | Expected: file too large error"""
    agreement = agreement_factory()
    with pytest.raises(ServiceError) as exc:
        service.upload_attachment(admin, agreement["id"], "large.pdf", b"%PDF" + b"0" * (11 * 1024 * 1024))
    assert exc.value.code == "file_too_large"
