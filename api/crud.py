from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from . import models

def create_dom_file(db: Session, title: str, url: str, month: int, year: int):
    dom_file = models.DomFile(
        title=title,
        url=url,
        publication_month=month,
        publication_year=year
    )
    db.add(dom_file)
    db.commit()
    db.refresh(dom_file)
    return dom_file

def register_dom_files(db: Session, documents, month: int, year: int):
    if not documents:
        return []
    entries = [
        {
            "title": document["title"],
            "url": document["url"],
            "source_url": document["url"],
            "publication_month": month,
            "publication_year": year,
            "status": "discovered",
        }
        for document in sorted(documents, key=lambda document: document["url"])
    ]
    statement = insert(models.DomFile).on_conflict_do_nothing(index_elements=["source_url"])
    db.execute(statement, entries)
    urls = [entry["source_url"] for entry in entries]
    return db.scalars(select(models.DomFile.id).where(models.DomFile.source_url.in_(urls))).all()


def reset_extraction(db: Session, document: models.DomFile):
    db.execute(delete(models.DocumentPage).where(models.DocumentPage.document_id == document.id))
    document.extraction_status = "pending"
    document.extraction_error = None
    document.extraction_version = None
    document.extracted_at = None
    document.page_count = None


def get_dom_files(db: Session, month: int = None, year: int = None):
    query = db.query(models.DomFile)
    if month:
        query = query.filter(models.DomFile.publication_month == month)
    if year:
        query = query.filter(models.DomFile.publication_year == year)
    return query.order_by(models.DomFile.uploaded_at.desc()).all()

def delete_files(db: Session, month: int = None, year: int = None):
    query = db.query(models.DomFile)
    if month:
        query = query.filter(models.DomFile.publication_month == month)
    if year:
        query = query.filter(models.DomFile.publication_year == year)
    query.delete(synchronize_session=False)
    db.commit()
