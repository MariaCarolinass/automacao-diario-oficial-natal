import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateSchema, DropSchema

from api.models import DocumentChunk, DocumentPage, DomFile, IngestionRun
from automation.ingestion import Ingestion
from automation.pdf_handler import PDFHandler
from pdf_fixtures import make_pdf
from processing.pipeline import process_period
from scripts.process import main as process_cli
from test_pdf_storage import PDF, URL, response


DATABASE_URL = os.getenv("DOM_TEST_DATABASE_URL")


@skipUnless(DATABASE_URL, "DOM_TEST_DATABASE_URL requer PostgreSQL descartável")
class PostgresIngestionTests(TestCase):
    def setUp(self):
        self.admin = create_engine(DATABASE_URL)
        self.schema = f"dom_test_{uuid4().hex}"
        with self.admin.begin() as connection:
            connection.execute(CreateSchema(self.schema))
        self.addCleanup(self.remove_schema)
        self.engine = create_engine(DATABASE_URL, connect_args={"options": f"-csearch_path={self.schema}"})
        self.addCleanup(self.engine.dispose)
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.storage = Path(directory.name)
        self.session = Mock()
        self.handler = PDFHandler(self.session, self.storage, request_interval=0)
        self.ingestion = Ingestion(self.sessions, self.handler)

    def remove_schema(self):
        with self.admin.begin() as connection:
            connection.execute(DropSchema(self.schema, cascade=True))
        self.admin.dispose()

    def migrate(self, revision="head"):
        with self.engine.connect() as connection:
            config = Config("alembic.ini")
            config.attributes["connection"] = connection
            command.upgrade(config, revision)

    def discover(self, month, year):
        return [{"title": "Edição de teste", "url": URL}]

    def test_adopts_legacy_without_changing_ids_or_urls(self):
        with self.engine.begin() as connection:
            connection.execute(text("""
                CREATE TABLE dom_files (
                    id SERIAL PRIMARY KEY, title VARCHAR NOT NULL, url VARCHAR NOT NULL,
                    publication_month INTEGER NOT NULL, publication_year INTEGER NOT NULL,
                    uploaded_at DATE DEFAULT CURRENT_DATE
                )
            """))
            connection.execute(text("""
                INSERT INTO dom_files (title, url, publication_month, publication_year)
                VALUES ('oficial', :url, 7, 2025), ('repetida', :url, 7, 2025),
                       ('legada', 'https://tmpfiles.org/old', 7, 2025)
            """), {"url": URL})
        self.migrate()
        self.migrate()
        with self.sessions() as db:
            rows = db.scalars(select(DomFile).order_by(DomFile.id)).all()
        self.assertEqual(
            [(row.id, row.url, row.source_url, row.status) for row in rows],
            [(1, URL, URL, "discovered"), (2, URL, None, "legacy"),
             (3, "https://tmpfiles.org/old", None, "legacy")],
        )

    def test_concurrent_ingestion_downloads_once_and_retains_both_run_records(self):
        self.migrate()
        self.session.get.return_value = response(PDF, **{"Content-Type": "application/pdf"})
        barrier = Barrier(2, timeout=10)

        def discover(month, year):
            barrier.wait()
            return self.discover(month, year)

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(self.ingestion.execute, discover, 7, 2025) for _ in range(2)]
            results = [future.result(timeout=20) for future in futures]
        self.assertEqual(sorted((item.downloaded, item.skipped) for item in results), [(0, 1), (1, 0)])
        self.assertEqual(self.session.get.call_count, 1)
        with self.sessions() as db:
            row = db.scalars(select(DomFile)).one()
            self.assertEqual((row.source_url, row.status), (URL, "downloaded"))
            self.assertEqual(len(db.scalars(select(IngestionRun)).all()), 2)
        self.assertEqual((self.storage / row.storage_key).read_bytes(), PDF)

    def test_failed_document_recovers_and_refresh_preserves_it_on_304(self):
        self.migrate()
        self.session.get.side_effect = [
            response(b"bad", **{"Content-Type": "application/pdf"}),
            response(PDF, **{"Content-Type": "application/pdf", "ETag": '"v1"'}),
            response(status=304),
        ]
        failed = self.ingestion.execute(self.discover, 7, 2025)
        with self.sessions() as db:
            row = db.scalars(select(DomFile)).one()
            self.assertEqual(row.status, "failed")
            self.assertIsNone(row.storage_key)
            self.assertTrue(row.last_error)
            self.assertEqual(db.get(IngestionRun, failed.run_id).status, "failed")
        self.assertEqual(list(self.storage.iterdir()), [])
        recovered = self.ingestion.execute(self.discover, 7, 2025)
        refreshed = self.ingestion.execute(self.discover, 7, 2025, refresh=True)
        self.assertEqual((recovered.downloaded, refreshed.skipped), (1, 1))
        with self.sessions() as db:
            row = db.scalars(select(DomFile)).one()
            self.assertEqual(row.status, "downloaded")
            self.assertIsNone(row.last_error)
        self.assertEqual((self.storage / row.storage_key).read_bytes(), PDF)
        self.assertEqual(self.session.get.call_args.kwargs["headers"]["If-None-Match"], '"v1"')

    def test_identical_content_does_not_merge_editions(self):
        self.migrate()
        second_url = URL + "?edicao=2"
        self.session.get.side_effect = [
            response(PDF, **{"Content-Type": "application/pdf"}),
            response(PDF, **{"Content-Type": "application/pdf"}),
        ]

        def discover(month, year):
            return self.discover(month, year) + [{"title": "Outra edição", "url": second_url}]

        result = self.ingestion.execute(discover, 7, 2025)
        self.assertEqual(result.downloaded, 2)
        with self.sessions() as db:
            rows = db.scalars(select(DomFile)).all()
        self.assertEqual({row.source_url for row in rows}, {URL, second_url})
        self.assertEqual(len({row.sha256 for row in rows}), 1)
        self.assertEqual(len({row.storage_key for row in rows}), 2)

    def test_rate_limit_retains_pending_documents_for_the_next_run(self):
        self.migrate()
        self.session.get.return_value = response(status=429)

        def discover(month, year):
            return self.discover(month, year) + [{"title": "Outra edição", "url": URL + "?edicao=2"}]

        result = self.ingestion.execute(discover, 7, 2025)
        self.assertEqual((result.discovered, result.failed), (2, 1))
        self.assertIn("HTTP 429", result.error)
        self.assertEqual(self.session.get.call_count, 1)
        with self.sessions() as db:
            self.assertEqual(sorted(db.scalars(select(DomFile.status))), ["discovered", "failed"])

    def test_processing_cli_adopts_stored_pdf_and_preserves_chunk_identity(self):
        self.migrate("0001_document_storage")
        with self.engine.begin() as connection:
            connection.execute(
                text("""INSERT INTO dom_files
                    (title, url, publication_month, publication_year, source_url, status)
                    VALUES ('antes da migração', :url, 7, 2025, :url, 'discovered')"""),
                {"url": URL},
            )
        self.migrate()
        self.session.get.return_value = response(
            make_pdf("Ação e licitação", None, "Página três"),
            **{"Content-Type": "application/pdf"},
        )
        self.ingestion.execute(self.discover, 7, 2025)
        with (
            patch("api.database.SessionLocal", self.sessions),
            patch("config.settings.DOWNLOAD_DIR", self.storage),
            redirect_stdout(StringIO()),
        ):
            self.assertEqual(process_cli(["--month", "7", "--year", "2025"]), 0)
        with self.sessions.begin() as db:
            document = db.scalars(select(DomFile)).one()
            pages = db.scalars(select(DocumentPage).order_by(DocumentPage.page_number)).all()
            chunks = db.scalars(select(DocumentChunk).order_by(DocumentChunk.page_number)).all()
            ids = [chunk.id for chunk in chunks]
            self.assertEqual((document.id, document.title, document.page_count, document.extraction_status),
                             (1, "antes da migração", 3, "extracted"))
            self.assertEqual([(page.page_number, page.extraction_status) for page in pages],
                             [(1, "extracted"), (2, "needs_ocr"), (3, "extracted")])
            self.assertEqual([(chunk.page_number, chunk.text) for chunk in chunks],
                             [(1, "Ação e licitação"), (3, "Página três")])
        self.assertEqual(process_period(self.sessions, self.storage, 7, 2025).selected, 0)
        with self.sessions.begin() as db:
            db.get(DomFile, 1).extraction_version = "previous"
        self.assertEqual(process_period(self.sessions, self.storage, 7, 2025).extracted, 1)
        with self.sessions() as db:
            self.assertEqual(db.scalars(select(DocumentChunk.id).order_by(DocumentChunk.page_number)).all(), ids)

    def test_refresh_invalidates_old_chunks_and_distinguishes_ocr_from_failure(self):
        self.migrate()
        self.session.get.side_effect = [
            response(content, **{"Content-Type": "application/pdf"})
            for content in (
                make_pdf("Versão original"),
                b"%PDF-1.7\nMalformed data\n%%EOF\n",
                make_pdf(None),
            )
        ]
        self.ingestion.execute(self.discover, 7, 2025)
        self.assertEqual(process_period(self.sessions, self.storage, 7, 2025).extracted, 1)

        self.ingestion.execute(self.discover, 7, 2025, refresh=True)
        with self.sessions() as db:
            document = db.scalars(select(DomFile)).one()
            self.assertEqual((document.extraction_status, document.page_count), ("pending", None))
            self.assertEqual(db.scalars(select(DocumentChunk)).all(), [])
        self.assertEqual(process_period(self.sessions, self.storage, 7, 2025).failed, 1)
        with self.sessions() as db:
            document = db.scalars(select(DomFile)).one()
            self.assertEqual((document.extraction_status, document.extraction_error), ("failed", "invalid_pdf"))
            self.assertEqual(db.scalars(select(DocumentPage)).all(), [])

        self.ingestion.execute(self.discover, 7, 2025, refresh=True)
        self.assertEqual(process_period(self.sessions, self.storage, 7, 2025).needs_ocr, 1)
        with self.sessions() as db:
            document = db.scalars(select(DomFile)).one()
            page = db.scalars(select(DocumentPage)).one()
            self.assertEqual((document.extraction_status, document.extraction_error), ("needs_ocr", None))
            self.assertEqual((page.page_number, page.text, page.extraction_status), (1, "", "needs_ocr"))
            self.assertEqual(db.scalars(select(DocumentChunk)).all(), [])
