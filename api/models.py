from sqlalchemy import (
    BigInteger, Column, Date, DateTime, ForeignKey, ForeignKeyConstraint,
    Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class DomFile(Base):
    __tablename__ = "dom_files"
    __table_args__ = (UniqueConstraint("source_url", name="uq_dom_files_source_url"),)

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    url = Column(String, nullable=False)
    publication_month = Column(Integer, nullable=False)
    publication_year = Column(Integer, nullable=False)
    uploaded_at = Column(Date, server_default=func.current_date())
    source_url = Column(String(2048))
    status = Column(String(16), server_default="legacy", nullable=False)
    storage_key = Column(String(128))
    sha256 = Column(String(64))
    file_size_bytes = Column(BigInteger)
    fetched_at = Column(DateTime(timezone=True))
    last_error = Column(String(240))
    etag = Column(String(512))
    last_modified = Column(String(128))
    extraction_status = Column(String(16), server_default="pending", nullable=False)
    extraction_error = Column(String(64))
    extraction_version = Column(String(40))
    extracted_at = Column(DateTime(timezone=True))
    page_count = Column(Integer)


class DocumentPage(Base):
    __tablename__ = "document_pages"

    document_id = Column(Integer, ForeignKey("dom_files.id", ondelete="CASCADE"), primary_key=True)
    page_number = Column(Integer, primary_key=True)
    text = Column(Text, nullable=False)
    extraction_status = Column(String(16), nullable=False)


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "page_number"],
            ["document_pages.document_id", "document_pages.page_number"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("document_id", "page_number", "position", name="uq_document_chunk_position"),
    )

    id = Column(String(160), primary_key=True)
    document_id = Column(Integer, nullable=False)
    page_number = Column(Integer, nullable=False)
    position = Column(Integer, nullable=False)
    text = Column(Text, nullable=False)


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"

    id = Column(Integer, primary_key=True)
    publication_month = Column(Integer, nullable=False)
    publication_year = Column(Integer, nullable=False)
    started_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    finished_at = Column(DateTime(timezone=True))
    status = Column(String(16), nullable=False)
    discovered_count = Column(Integer, default=0, nullable=False)
    downloaded_count = Column(Integer, default=0, nullable=False)
    skipped_count = Column(Integer, default=0, nullable=False)
    failed_count = Column(Integer, default=0, nullable=False)
    last_error = Column(String(240))
