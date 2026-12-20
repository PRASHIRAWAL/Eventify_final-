"""Build immutable Word proposals and validate supplementary files."""

import base64
import hashlib
import io
import re
from datetime import datetime, timedelta, timezone
from zipfile import ZipFile
from docx import Document
from docx.shared import Pt, RGBColor
from fastapi import HTTPException
from pypdf import PdfReader
from sqlmodel import select
from .models import ProposalRevision, EventDocument, Committee, Venue, User
from .deps import add
from .auth import require

OUTCOMES = {
    "PO1": "Engineering Knowledge",
    "PO2": "Problem Analysis",
    "PO3": "Design / Development of Solutions",
    "PO4": "Conduct Investigations of Complex Problems",
    "PO5": "Modern Tool Usage",
    "PO6": "The Engineer and Society",
    "PO7": "Environment & Sustainability",
    "PO8": "Ethics",
    "PO9": "Individual & Teamwork",
    "PO10": "Communication",
    "PO11": "Project Management & Finance",
    "PO12": "Life-long Learning",
}
OUTCOMES.update({f"PSO{i}": f"Programme Specific Outcome {i}" for i in range(1, 4)})
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MEDIA = {"generated": WORD, "docx": WORD, "pdf": "application/pdf"}


def latest(db, e):
    return db.exec(
        select(ProposalRevision)
        .where(ProposalRevision.event_id == e.id)
        .order_by(ProposalRevision.id.desc())
    ).first()


def validate_file(file):
    ext = file.filename.rsplit(".", 1)[-1].lower()
    require(
        ext in ("pdf", "docx") and "." in file.filename,
        "Choose a PDF or DOCX file",
        422,
    )
    try:
        raw = base64.b64decode(file.content, validate=True)
        require(0 < len(raw) <= 4000000, "File must be between 1 byte and 4 MB", 422)
        stream = io.BytesIO(raw)
        if ext == "pdf":
            require(raw.startswith(b"%PDF-"), "Invalid PDF", 422)
            pdf = PdfReader(stream, strict=True)
            require(
                not pdf.is_encrypted and 0 < len(pdf.pages) <= 250,
                "Choose an unencrypted PDF with 1 to 250 pages",
                422,
            )
        else:
            with ZipFile(stream) as z:
                names=z.namelist()
                require(len(set(names))==len(names) and all(
                    not name.startswith("/") and chr(92) not in name and ".." not in name.split("/")
                    for name in names),"Invalid Word archive paths",422)
                require(
                    len(z.infolist()) < 1000
                    and sum(x.file_size for x in z.infolist()) < 30000000,
                    "Word document expands beyond the upload limit",
                    422,
                )
                require(
                    not any(n.lower().endswith(".bin") for n in z.namelist()),
                    "Embedded programs are unsupported",
                    422,
                )
                require(
                    "word/document.xml" in z.namelist(), "Invalid Word document", 422
                )
                for entry in z.infolist():
                    require(not entry.flag_bits & 1, "Encrypted Word content is unsupported",422)
                    if entry.filename.endswith((".xml",".rels")):
                        xml=z.read(entry).lower()
                        require(b"<!doctype" not in xml and b"<!entity" not in xml and
                                b"vbaproject" not in xml, "Unsupported active Word content",422)
            Document(stream)
        return ext, raw
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            422, "Cannot read this document. Upload a valid PDF or DOCX."
        ) from exc


def store_file(db, e, user, kind, filename, content):
    version = (
        len(
            db.exec(
                select(EventDocument.id).where(
                    EventDocument.event_id == e.id, EventDocument.kind == kind
                )
            ).all()
        )
        + 1
    )
    return add(
        db,
        EventDocument,
        event_id=e.id,
        kind=kind,
        filename=filename,
        version=version,
        uploaded_by=user.id,
        status="pending",
        content=content,
        digest=hashlib.sha256(content).hexdigest(),
    )


def generate(db, e, user, form):
    previous = latest(db, e)
    attachment_id = (
        previous.attachment_id if previous and not form.remove_attachment else None
    )
    if form.attachment:
        ext, raw = validate_file(form.attachment)
        filename = re.split(r"[/\\]", form.attachment.filename)[-1]
        attachment_id = store_file(db, e, user, ext, filename, raw).id
    group = db.get(Committee, e.committee_id)
    venue = db.get(Venue, e.venue_id)
    doc = Document()
    doc.core_properties.author = "Eventify++"
    doc.core_properties.title = "Event proposal"
    doc.styles["Normal"].font.size = Pt(10)
    doc.styles["Heading 1"].font.color.rgb = RGBColor.from_string("6B21A8")
    doc.add_heading("Event proposal", 0)
    doc.add_heading(e.title, 1)
    doc.add_paragraph(e.description)

    def local(t):
        return datetime.fromtimestamp(
            t, timezone(timedelta(hours=5, minutes=30))
        ).strftime("%d %b %Y, %H:%M IST")

    table = doc.add_table(rows=0, cols=2)
    table.style = "Light Shading Accent 1"
    for key, value in [
        ("Institute / Committee", f"{group.institute_id} / {group.code}"),
        ("Proposed by", db.get(User, e.created_by).email),
        ("Prepared by", user.email),
        ("Event type", e.event_type),
        ("Required facilities", ", ".join(e.required_facilities) or "None"),
        ("Venue", f"{venue.name}, {venue.location}"),
        ("Registration", e.registration_mode + (f" (up to {e.team_max_size})" if e.registration_mode != "individual" else "")),
        *([("Event date", e.event_date + " (whole day, IST)") ] if e.event_date else [
        ("Setup starts", local(e.setup_start_at)),
        ("Event starts", local(e.start_at)),
        ("Event ends", local(e.end_at)),
        ("Teardown ends", local(e.teardown_end_at))]),
        ("Expected / Capacity", f"{e.expected_attendance} / {e.capacity}"),
        ("Accessible venue required", "Yes" if e.accessible else "No"),
        ("Complexity", f"{e.complexity} / 5"),
        ("Requested budget", f"INR {e.budget_limit:,}"),
        (
            "Attachment",
            db.get(EventDocument, attachment_id).filename if attachment_id else "None",
        ),
    ]:
        cells = table.add_row().cells
        cells[0].text = key
        cells[1].text = value
    doc.add_heading("Programme Outcomes (POs) mapped", 1)
    for po in form.outcomes:
        doc.add_paragraph(f"{po} — {OUTCOMES[po]}", style="List Bullet")
    doc.sections[0].footer.paragraphs[
        0
    ].text = f"Eventify++  |  {e.public_id}  |  Revision {e.version}"
    buf = io.BytesIO()
    doc.save(buf)
    generated = store_file(
        db, e, user, "generated", f"Proposal-{e.id}-r{e.version}.docx", buf.getvalue()
    )
    return add(
        db,
        ProposalRevision,
        event_id=e.id,
        document_id=generated.id,
        attachment_id=attachment_id,
        outcomes=",".join(form.outcomes),
    )
