from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import insert, or_, select

from api.crud import reset_extraction
from api.models import DocumentChunk, DocumentPage, DomFile

from .chunks import split_page
from .extractor import EXTRACTION_VERSION, ExtractionError, extract_pages


FINISHED_STATES = ("extracted", "needs_ocr")


@dataclass
class ProcessingResult:
    selected: int = 0
    extracted: int = 0
    needs_ocr: int = 0
    failed: int = 0
    skipped: int = 0


def process_period(sessions, download_dir, month, year):
    with sessions() as db:
        document_ids = db.scalars(
            select(DomFile.id)
            .where(
                DomFile.publication_month == month,
                DomFile.publication_year == year,
                DomFile.status == "downloaded",
                or_(
                    DomFile.extraction_status.not_in(FINISHED_STATES),
                    DomFile.extraction_version.is_distinct_from(EXTRACTION_VERSION),
                ),
            )
            .order_by(DomFile.id)
        ).all()

    result = ProcessingResult(selected=len(document_ids))
    for document_id in document_ids:
        with sessions.begin() as db:
            outcome = process_document(db, download_dir, document_id)
        setattr(result, outcome, getattr(result, outcome) + 1)
    return result


def process_document(db, download_dir, document_id):
    document = db.scalars(
        select(DomFile).where(DomFile.id == document_id).with_for_update()
    ).one_or_none()
    if document is None or document.status != "downloaded":
        return "skipped"
    if document.extraction_status in FINISHED_STATES and document.extraction_version == EXTRACTION_VERSION:
        return "skipped"

    try:
        texts = list(
            extract_pages(
                download_dir, document.id, document.storage_key, document.sha256, document.file_size_bytes
            )
        )
    except ExtractionError as error:
        reset_extraction(db, document)
        document.extraction_status = "failed"
        document.extraction_error = str(error)
        return "failed"
    except Exception:
        reset_extraction(db, document)
        document.extraction_status = "failed"
        document.extraction_error = "extraction_error"
        return "failed"

    reset_extraction(db, document)
    pages = []
    chunks = []
    for page_number, text in enumerate(texts, start=1):
        pages.append({
            "document_id": document.id,
            "page_number": page_number,
            "text": text,
            "extraction_status": "extracted" if text else "needs_ocr",
        })
        for position, chunk in enumerate(split_page(text), start=1):
            chunks.append({
                "id": f"{document.id}:{document.sha256}:{EXTRACTION_VERSION}:{page_number}:{position}",
                "document_id": document.id,
                "page_number": page_number,
                "position": position,
                "text": chunk,
            })

    db.execute(insert(DocumentPage), pages)
    if chunks:
        db.execute(insert(DocumentChunk), chunks)
    document.page_count = len(pages)
    document.extraction_status = "extracted" if chunks else "needs_ocr"
    document.extraction_version = EXTRACTION_VERSION
    document.extracted_at = datetime.now(timezone.utc)
    return document.extraction_status
