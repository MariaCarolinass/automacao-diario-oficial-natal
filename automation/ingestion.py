from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select

from api.crud import register_dom_files, reset_extraction
from api.models import DomFile, IngestionRun
from automation.pdf_handler import DownloadError, PortalUnavailable


@dataclass
class IngestionResult:
    run_id: int
    discovered: int = 0
    downloaded: int = 0
    skipped: int = 0
    failed: int = 0
    error: str | None = None


class Ingestion:
    def __init__(self, sessions, handler):
        self.sessions = sessions
        self.handler = handler

    def execute(self, discover, month, year, refresh=False):
        with self.sessions.begin() as db:
            run = IngestionRun(publication_month=month, publication_year=year, status="running")
            db.add(run)
            db.flush()
            result = IngestionResult(run.id)

        failure_phase = "coleta"
        try:
            documents = discover(month, year)
            result.discovered = len(documents)
            failure_phase = "persistência"
            with self.sessions.begin() as db:
                document_ids = register_dom_files(db, documents, month, year)
                db.get(IngestionRun, result.run_id).discovered_count = result.discovered

            for document_id in document_ids:
                with self.sessions.begin() as db:
                    outcome, interruption = self._store_document(db, document_id, refresh)
                    run = db.get(IngestionRun, result.run_id)
                    counter = f"{outcome}_count"
                    setattr(run, counter, getattr(run, counter) + 1)
                setattr(result, outcome, getattr(result, outcome) + 1)
                if interruption:
                    result.error = interruption
                    break
        except Exception as error:
            result.error = f"Falha na {failure_phase} ({type(error).__name__})"
            if failure_phase == "coleta":
                result.error = f"{result.error}: {str(error)[:150]}"

        with self.sessions.begin() as db:
            run = db.get(IngestionRun, result.run_id)
            run.finished_at = datetime.now(timezone.utc)
            if result.error or (result.failed and not (result.downloaded or result.skipped)):
                run.status = "failed"
            elif result.failed:
                run.status = "partial"
            else:
                run.status = "completed"
            run.last_error = result.error or ("Um ou mais downloads falharam" if result.failed else None)
        return result

    def _store_document(self, db, document_id, refresh):
        document = db.scalars(
            select(DomFile).where(DomFile.id == document_id).with_for_update()
        ).one()
        try:
            cached = self.handler.matches(
                document.id, document.storage_key, document.sha256, document.file_size_bytes
            )
            if cached and document.status == "downloaded" and not refresh:
                return "skipped", None

            validators = {}
            if cached and document.etag:
                validators["If-None-Match"] = document.etag
            if cached and document.last_modified:
                validators["If-Modified-Since"] = document.last_modified
            stored = self.handler.download(document.source_url, document.id, validators)
        except (DownloadError, OSError) as error:
            document.status = "failed"
            document.last_error = str(error)[:240] if isinstance(error, DownloadError) else "Falha no armazenamento local"
            return "failed", document.last_error if isinstance(error, PortalUnavailable) else None

        document.status = "downloaded"
        document.last_error = None
        if stored is None:
            return "skipped", None
        if document.sha256 is not None and document.sha256 != stored.sha256:
            reset_extraction(db, document)
        document.storage_key = stored.key
        document.sha256 = stored.sha256
        document.file_size_bytes = stored.size
        document.etag = stored.etag
        document.last_modified = stored.last_modified
        document.fetched_at = datetime.now(timezone.utc)
        return "downloaded", None
