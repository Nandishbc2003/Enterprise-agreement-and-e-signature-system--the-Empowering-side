"""PDF, DOCX, and completion certificate generation."""
from __future__ import annotations

import base64
import io
import textwrap

from backend.domain import checksum_bytes, format_local, parse_dt, sanitize_filename


def agreement_text(agreement: dict, version: dict, values: dict, signatures: list | None = None) -> str:
    lines = [
        agreement.get("title") or "Agreement",
        f"Reference: {agreement.get('reference_number') or agreement.get('id')}",
        f"Version: {version.get('version_number') or 1}",
        f"Status: {agreement.get('status') or 'Draft'}",
        "",
        version.get("body") or "",
        "",
        "Agreement details",
    ]
    for key in sorted(values):
        value = values.get(key)
        if value not in (None, ""):
            lines.append(f"{key.replace('_', ' ').title()}: {value}")
    lines += ["", "Signatures"]
    if signatures:
        for sig in signatures:
            lines.append(f"{sig.get('signer_name')} | {sig.get('method')} | {sig.get('signed_at')}")
    else:
        lines.append("First Party signature: ____________________    Date: ____________")
        lines.append("Second Party signature: ____________________    Date: ____________")
    lines += ["", "This template is a drafting aid and requires appropriate legal review before use."]
    return "\n".join(lines)


def build_pdf(title: str, body: str, signatures: list | None = None) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Image as RLImage
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer
    import html

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm, title=title)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("AgreementTitle", parent=styles["Title"], fontSize=20, leading=25, spaceAfter=14)
    heading_style = ParagraphStyle("AgreementHeading", parent=styles["Heading2"], fontSize=13, leading=17, spaceBefore=14, spaceAfter=7)
    body_style = ParagraphStyle("AgreementBody", parent=styles["BodyText"], fontSize=10.5, leading=15.5, spaceAfter=7)
    story = [Paragraph(html.escape(title or "Agreement"), title_style)]
    for block in (body or "").split("\n"):
        text = block.strip()
        if not text:
            story.append(Spacer(1, 5))
        elif len(text) < 90 and (text[:2].rstrip(".").isdigit() or text in ("Agreement details", "Signatures")):
            story.append(Paragraph(html.escape(text), heading_style))
        else:
            story.append(Paragraph(html.escape(text).replace("  ", "&nbsp;&nbsp;"), body_style))
    if signatures:
        story.append(PageBreak())
        story.append(Paragraph("Signature record", heading_style))
        for sig in signatures:
            story.append(Paragraph(html.escape(f"{sig.get('signer_name','Signer')} | {sig.get('method','electronic')} | {sig.get('signed_at','')}"), body_style))
            data = sig.get("signature_bytes")
            if not data and sig.get("signature_data"):
                raw = sig["signature_data"].split(",", 1)[-1]
                try:
                    data = base64.b64decode(raw)
                except Exception:
                    data = None
            if data:
                try:
                    story.append(RLImage(io.BytesIO(data), width=55 * mm, height=22 * mm))
                except Exception:
                    pass
            story.append(Spacer(1, 10))
    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawString(20 * mm, 12 * mm, "Agreement Management System")
        canvas.drawRightString(190 * mm, 12 * mm, f"Page {document.page}")
        canvas.restoreState()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


def build_docx(title: str, body: str, signatures: list | None = None) -> bytes:
    from docx import Document
    from docx.shared import Inches, Pt

    document = Document()
    styles = document.styles
    styles["Normal"].font.name = "Calibri"
    styles["Normal"].font.size = Pt(10.5)
    document.add_heading(title or "Agreement", level=0)
    for block in (body or "").split("\n"):
        text = block.strip()
        if not text:
            continue
        if len(text) < 90 and (text[:2].rstrip(".").isdigit() or text in ("Agreement details", "Signatures")):
            document.add_heading(text, level=2)
        else:
            document.add_paragraph(text)
    if signatures:
        document.add_page_break()
        document.add_heading("Signature record", level=1)
        for sig in signatures:
            document.add_paragraph(f"{sig.get('signer_name','Signer')} | {sig.get('method','electronic')} | {sig.get('signed_at','')}")
            data = sig.get("signature_bytes")
            if not data and sig.get("signature_data"):
                raw = sig["signature_data"].split(",", 1)[-1]
                try:
                    data = base64.b64decode(raw)
                except Exception:
                    data = None
            if data:
                try:
                    document.add_picture(io.BytesIO(data), width=Inches(2.2))
                except Exception:
                    pass
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def completion_certificate(agreement: dict, version: dict, recipients: list, evidence: list, audit_events: list) -> bytes:
    lines = [
        "Electronic Signature Completion Certificate",
        "",
        f"Agreement: {agreement.get('title')}",
        f"Agreement ID: {agreement.get('id')}",
        f"Reference: {agreement.get('reference_number')}",
        f"Version: {version.get('version_number')}",
        f"Document checksum SHA-256: {version.get('checksum')}",
        f"Final status: {agreement.get('status')}",
        "",
        "Signers and recipients",
    ]
    for recipient in recipients:
        lines.append(f"{recipient.get('name')} <{recipient.get('email')}> | {recipient.get('recipient_role')} | {recipient.get('status')} | Signed: {recipient.get('signed_at') or '-'}")
    lines += ["", "Signing evidence"]
    for item in evidence:
        local = format_local(parse_dt(item.get("signed_at_utc")), item.get("timezone") or "Asia/Kolkata") if item.get("signed_at_utc") else {}
        lines.append(f"Signer record: {item.get('signing_recipient_id')}")
        lines.append(f"UTC timestamp: {item.get('signed_at_utc')} | Local: {local.get('local_date','')} {local.get('local_time','')} {local.get('weekday','')} {local.get('timezone','')}")
        lines.append(f"Consent: {item.get('consent')} | Checksum: {item.get('document_checksum')} | Event hash: {item.get('event_hash')}")
    lines += ["", "Audit events"]
    for event in audit_events:
        lines.append(f"{event.get('occurred_at')} | {event.get('action')} | {event.get('actor_email') or ''} | {event.get('event_hash') or ''}")
    lines += ["", "This certificate records electronic signature evidence. It is not, by itself, a certificate-backed digital signature. Legal validity depends on jurisdiction, identity verification, consent, and the signing method used."]
    return build_pdf("Completion Certificate", "\n".join(lines))


def document_filename(agreement: dict, extension: str) -> str:
    base = sanitize_filename(agreement.get("reference_number") or agreement.get("title") or "agreement")
    return f"{base}.{extension.lstrip('.')}"
