import hashlib
import os
import re
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic, sleep
from urllib.parse import urljoin

import requests

from .source import official_url


MAX_PDF_BYTES = 50 * 1024 * 1024


class InvalidStoredPDF(Exception):
    pass


@contextmanager
def open_verified_pdf(download_dir, document_id, key, sha256, size):
    if not sha256 or not re.fullmatch("[0-9a-f]{64}", sha256) or key != f"{document_id}-{sha256}.pdf":
        raise InvalidStoredPDF("invalid_storage_key")
    with (Path(download_dir) / key).open("rb") as file:
        if os.fstat(file.fileno()).st_size != size:
            raise InvalidStoredPDF("size_mismatch")
        if hashlib.file_digest(file, "sha256").hexdigest() != sha256:
            raise InvalidStoredPDF("checksum_mismatch")
        file.seek(0)
        yield file


class DownloadError(RuntimeError):
    pass


class PortalUnavailable(DownloadError):
    pass


@dataclass(frozen=True)
class StoredPDF:
    key: str
    sha256: str
    size: int
    etag: str | None
    last_modified: str | None


class PDFHandler:
    def __init__(self, session, download_dir, max_bytes=MAX_PDF_BYTES, request_interval=1):
        self.session = session
        self.download_dir = Path(download_dir)
        self.max_bytes = max_bytes
        self.request_interval = request_interval
        self.next_request_at = 0

    def matches(self, document_id, key, sha256, size):
        try:
            with open_verified_pdf(self.download_dir, document_id, key, sha256, size):
                return True
        except (FileNotFoundError, InvalidStoredPDF):
            return False

    def download(self, url, document_id, validators):
        deadline = monotonic() + 60
        for redirects in range(4):
            if not official_url(url):
                raise DownloadError("Origem do download fora do portal oficial")
            headers = {"Accept-Encoding": "identity"}
            if not redirects:
                headers.update(validators)
            sleep(max(0, self.next_request_at - monotonic()))
            self.next_request_at = monotonic() + self.request_interval
            try:
                with self.session.get(
                    url, headers=headers, stream=True, allow_redirects=False, timeout=(5, 10)
                ) as response:
                    if response.is_redirect:
                        url = urljoin(url, response.headers["Location"])
                        continue
                    if response.status_code == 304 and validators and not redirects:
                        return None
                    if response.status_code in {403, 429, 503}:
                        raise PortalUnavailable(f"Downloads interrompidos após HTTP {response.status_code}")
                    if response.status_code != 200:
                        raise DownloadError(f"O portal respondeu HTTP {response.status_code}")
                    return self._store(response, document_id, deadline, keep_validators=not redirects)
            except requests.RequestException as error:
                raise DownloadError("Falha de rede ao baixar PDF") from error
        raise DownloadError("Limite de redirecionamentos excedido")

    def _store(self, response, document_id, deadline, keep_validators):
        media_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if media_type not in {"application/pdf", "application/x-pdf", "application/octet-stream"}:
            raise DownloadError("Tipo de conteúdo incompatível com PDF")
        if response.headers.get("Content-Encoding", "identity").lower() != "identity":
            raise DownloadError("Codificação de conteúdo inesperada")
        length = response.headers.get("Content-Length")
        try:
            declared_size = int(length) if length is not None else None
        except ValueError as error:
            raise DownloadError("Tamanho HTTP inválido") from error
        if declared_size is not None and not 0 < declared_size <= self.max_bytes:
            raise DownloadError("Tamanho HTTP fora do limite")

        self.download_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        size = 0
        prefix = suffix = b""
        temporary = None
        try:
            with NamedTemporaryFile(dir=self.download_dir, prefix=".dom-", suffix=".part", delete=False) as file:
                temporary = Path(file.name)
                for chunk in response.iter_content(chunk_size=16384):
                    size += len(chunk)
                    if monotonic() > deadline or size > self.max_bytes:
                        raise DownloadError("Download excedeu o tempo ou tamanho limite")
                    prefix += chunk[: 5 - len(prefix)]
                    if len(prefix) == 5 and prefix != b"%PDF-":
                        raise DownloadError("Assinatura PDF inválida")
                    suffix = (suffix + chunk)[-1024:]
                    digest.update(chunk)
                    file.write(chunk)
                if prefix != b"%PDF-" or not suffix.rstrip().endswith(b"%%EOF"):
                    raise DownloadError("PDF incompleto ou inválido")
                if declared_size is not None and size != declared_size:
                    raise DownloadError("Tamanho recebido difere do declarado")
                file.flush()
                os.fsync(file.fileno())
            sha256 = digest.hexdigest()
            key = f"{document_id}-{sha256}.pdf"
            temporary.replace(self.download_dir / key)
            etag = response.headers.get("ETag", "") if keep_validators else ""
            last_modified = response.headers.get("Last-Modified", "") if keep_validators else ""
            return StoredPDF(key, sha256, size, etag[:512] or None, last_modified[:128] or None)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
