from unicodedata import normalize

from pypdf import PdfReader, __version__
from pypdf.errors import PdfReadError

from automation.pdf_handler import MAX_PDF_BYTES, InvalidStoredPDF, open_verified_pdf


EXTRACTION_VERSION = f"pypdf-{__version__}-v1"
MAX_PAGES = 1000
MAX_PAGE_CHARACTERS = 200_000
MAX_DOCUMENT_CHARACTERS = 5_000_000


class ExtractionError(Exception):
    pass


def extract_pages(download_dir, document_id, key, sha256, size):
    if size is None or not 0 < size <= MAX_PDF_BYTES:
        raise ExtractionError("storage_size_limit")
    try:
        with open_verified_pdf(download_dir, document_id, key, sha256, size) as file:
            reader = PdfReader(file)
            if reader.is_encrypted:
                raise ExtractionError("encrypted_pdf")
            page_count = len(reader.pages)
            if page_count == 0:
                raise ExtractionError("pdf_without_pages")
            if page_count > MAX_PAGES:
                raise ExtractionError("page_count_limit")

            total_characters = 0
            for page in reader.pages:
                text = page.extract_text() or ""
                total_characters += len(text)
                if len(text) > MAX_PAGE_CHARACTERS or total_characters > MAX_DOCUMENT_CHARACTERS:
                    raise ExtractionError("extracted_text_limit")
                yield normalize("NFC", text.replace("\x00", "\ufffd")).strip()
    except InvalidStoredPDF as error:
        raise ExtractionError(str(error)) from error
    except OSError as error:
        raise ExtractionError("storage_unavailable") from error
    except PdfReadError as error:
        raise ExtractionError("invalid_pdf") from error
