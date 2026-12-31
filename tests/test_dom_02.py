from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.parse import quote
from zoneinfo import ZoneInfo

from automation.dom_scraper import CollectionError, DomScraper, PORTAL_URL
from automation.driver_manager import DriverManager
from automation.ingestion import IngestionResult
from scripts import run


FIXTURE = Path(__file__).parent / "fixtures" / "portal.html"


class FixtureBrowser:
    def __init__(self, driver, scenario):
        self.driver = driver
        self.scenario = scenario

    def get(self, url):
        if url != PORTAL_URL:
            raise AssertionError(url)
        self.driver.get("data:text/html;charset=utf-8," + quote(FIXTURE.read_text(encoding="utf-8")))
        self.driver.execute_script("document.body.dataset.scenario = arguments[0]", self.scenario)

    @property
    def current_url(self):
        return PORTAL_URL

    def __getattr__(self, name):
        return getattr(self.driver, name)


class ScraperTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.driver = DriverManager(download_dir=None).setup_driver()
        cls.addClassCleanup(cls.driver.quit)

    def collect(self, scenario):
        scraper = DomScraper(FixtureBrowser(self.driver, scenario), timeout=1, page_delay=0)
        return scraper.collect(7, 2025)

    def test_period_pagination_and_official_links(self):
        self.assertEqual(
            self.collect("documents"),
            [
                {"title": "Primeira edição", "url": "https://natal.rn.gov.br/dom/edicao.PDF?id=7"},
                {"title": "Segunda edição", "url": "https://www.natal.rn.gov.br/dom/edicao-2.pdf"},
            ],
        )

    def test_explicit_empty_result(self):
        self.assertEqual(self.collect("empty"), [])

    def test_stalled_search_is_a_failure(self):
        with self.assertRaisesRegex(CollectionError, "não atualizou"):
            self.collect("stalled")

    def test_wrong_period_is_a_failure(self):
        with self.assertRaisesRegex(CollectionError, "não confirmou"):
            self.collect("wrong-period")

    def test_repeated_page_is_a_failure(self):
        with self.assertRaisesRegex(CollectionError, "repetiu"):
            self.collect("loop")


class CliTests(TestCase):
    def test_default_period_handles_new_year(self):
        with patch.object(run, "datetime") as clock:
            clock.now.return_value = datetime(2026, 1, 1, tzinfo=ZoneInfo("America/Fortaleza"))
            args = run.parse_arguments([])
            self.assertEqual((args.month, args.year), (12, 2025))
            clock.now.assert_called_once_with(ZoneInfo("America/Fortaleza"))

    def test_invalid_period_is_rejected_before_collecting(self):
        invalid_arguments = (
            ["--month", "7"],
            ["--year", "2025"],
            ["--month", "13", "--year", "2025"],
            ["--month", "7", "--year", "0"],
        )
        for arguments in invalid_arguments:
            with self.subTest(arguments=arguments), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as error:
                    run.main(arguments)
                self.assertEqual(error.exception.code, 2)

    def test_cli_passes_period_and_refresh_and_reports_success(self):
        result = IngestionResult(1, discovered=1, downloaded=1)
        with patch.object(run, "ingest", return_value=result) as ingest, redirect_stdout(StringIO()):
            self.assertEqual(run.main(["--month", "7", "--year", "2025", "--refresh"]), 0)
            ingest.assert_called_once_with(7, 2025, True)

    def test_discovery_error_closes_browser(self):
        driver = Mock()
        with (
            patch.object(DriverManager, "setup_driver", return_value=driver),
            patch.object(DomScraper, "collect", side_effect=CollectionError("fixture")),
        ):
            with self.assertRaises(CollectionError):
                run.discover(7, 2025)
            driver.quit.assert_called_once_with()

    def test_download_failure_returns_one(self):
        result = IngestionResult(1, discovered=1, failed=1)
        with patch.object(run, "ingest", return_value=result), redirect_stdout(StringIO()):
            self.assertEqual(run.main(["--month", "7", "--year", "2025"]), 1)

    def test_failed_persistence_returns_one(self):
        with (
            patch.object(run, "ingest", side_effect=RuntimeError("banco")),
            redirect_stdout(StringIO()),
            redirect_stderr(StringIO()),
        ):
            self.assertEqual(run.main(["--month", "7", "--year", "2025"]), 1)
