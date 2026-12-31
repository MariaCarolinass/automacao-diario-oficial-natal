from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from pdf_fixtures import make_pdf
from processing.chunks import split_page
from processing.extractor import ExtractionError, extract_pages


class ExtractionTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)

    def store(self, content):
        digest = sha256(content).hexdigest()
        key = f"1-{digest}.pdf"
        (self.path / key).write_bytes(content)
        return key, digest, len(content)

    def test_reads_unicode_in_page_order_and_keeps_blank_page(self):
        arguments = self.store(make_pdf("Ação e licitação", None, "Última página"))
        result = list(extract_pages(self.path, 1, *arguments))
        self.assertEqual(result, ["Ação e licitação", "", "Última página"])

    def test_invalid_pdf_differs_from_checksum_mismatch(self):
        invalid = self.store(b"%PDF-1.7\nMalformed data\n%%EOF\n")
        with self.assertRaisesRegex(ExtractionError, "^invalid_pdf$"):
            list(extract_pages(self.path, 1, *invalid))
        valid = self.store(make_pdf("Licitação"))
        path = self.path / valid[0]
        path.write_bytes(b"#" + path.read_bytes()[1:])
        with self.assertRaisesRegex(ExtractionError, "^checksum_mismatch$"):
            list(extract_pages(self.path, 1, *valid))

    def test_missing_storage_is_a_distinct_failure(self):
        arguments = self.store(make_pdf("Licitação"))
        (self.path / arguments[0]).unlink()
        with self.assertRaisesRegex(ExtractionError, "^storage_unavailable$"):
            list(extract_pages(self.path, 1, *arguments))

    def test_page_and_text_limits(self):
        arguments = self.store(make_pdf("Licitação", "Ação"))
        with mock.patch("processing.extractor.MAX_PAGES", 1):
            with self.assertRaisesRegex(ExtractionError, "^page_count_limit$"):
                list(extract_pages(self.path, 1, *arguments))
        with mock.patch("processing.extractor.MAX_PAGE_CHARACTERS", 2):
            with self.assertRaisesRegex(ExtractionError, "^extracted_text_limit$"):
                list(extract_pages(self.path, 1, *arguments))


class ChunkTests(TestCase):
    def test_windows_preserve_overlap_whitespace_and_order(self):
        text = "\n".join(f"palavra-{n}" for n in range(1, 701))
        chunks = list(split_page(text))
        words = [chunk.split() for chunk in chunks]
        self.assertEqual([len(chunk) for chunk in words], [350, 350, 80])
        self.assertEqual(words[0][-40:], words[1][:40])
        self.assertEqual(words[1][-40:], words[2][:40])
        self.assertEqual(words[2][-1], "palavra-700")
        self.assertIn("palavra-1\npalavra-2", chunks[0])

    def test_empty_and_short_pages(self):
        self.assertEqual(list(split_page("   ")), [])
        self.assertEqual(list(split_page("Ação\nLicitação")), ["Ação\nLicitação"])
