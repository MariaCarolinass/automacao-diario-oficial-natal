from sqlalchemy import BigInteger, Column, Date, DateTime, Integer, String, UniqueConstraint, func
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
