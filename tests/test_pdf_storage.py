from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from requests import Response

from automation.pdf_handler import DownloadError, PDFHandler, PortalUnavailable


URL = "https://natal.rn.gov.br/dom/edicao.pdf"
PDF = b"%PDF-1.7\nfixture\n%%EOF\n"


def response(body=b"", status=200, **headers):
    reply = Response()
    reply.status_code = status
    reply.headers.update(headers)
    reply._content = body
    reply._content_consumed = True
    return reply


class PDFStorageTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.session = Mock()
        self.handler = PDFHandler(self.session, self.path, max_bytes=64, request_interval=0)

    def test_verified_pdf_has_checksum_and_no_temporary_file(self):
        self.session.get.return_value = response(PDF, **{"Content-Type": "application/pdf"})
        stored = self.handler.download(URL, 5, {})
        self.assertEqual(list(self.path.iterdir()), [self.path / stored.key])
        self.assertEqual((self.path / stored.key).read_bytes(), PDF)
        self.assertTrue(self.handler.matches(5, stored.key, stored.sha256, stored.size))
        (self.path / stored.key).write_bytes(b"X" * stored.size)
        self.assertFalse(self.handler.matches(5, stored.key, stored.sha256, stored.size))

    def test_rejects_html_truncation_excess_and_length_mismatch(self):
        cases = (
            (PDF, {"Content-Type": "text/html"}),
            (b"<html>erro</html>", {"Content-Type": "application/pdf"}),
            (b"%PDF-1.7\nsem final", {"Content-Type": "application/pdf"}),
            (PDF * 10, {"Content-Type": "application/pdf"}),
            (PDF, {"Content-Type": "application/pdf", "Content-Length": str(len(PDF) + 1)}),
        )
        for content, headers in cases:
            with self.subTest(headers=headers, size=len(content)):
                self.session.get.return_value = response(content, **headers)
                with self.assertRaises(DownloadError):
                    self.handler.download(URL, 1, {})
                self.assertEqual(list(self.path.iterdir()), [])

    def test_never_follows_redirect_outside_official_hosts(self):
        self.session.get.return_value = response(status=302, Location="https://example.test/edicao.pdf")
        with self.assertRaisesRegex(DownloadError, "fora do portal"):
            self.handler.download(URL, 1, {})
        self.assertEqual(self.session.get.call_count, 1)

    def test_conditional_refresh_can_skip_transfer(self):
        self.session.get.return_value = response(status=304)
        self.assertIsNone(self.handler.download(URL, 1, {"If-None-Match": '"abc"'}))
        self.assertEqual(self.session.get.call_args.kwargs["headers"]["If-None-Match"], '"abc"')

    def test_rate_limit_is_reported_as_an_interruption(self):
        self.session.get.return_value = response(status=429)
        with self.assertRaisesRegex(PortalUnavailable, "HTTP 429"):
            self.handler.download(URL, 1, {})
        self.assertEqual(self.session.get.call_count, 1)
