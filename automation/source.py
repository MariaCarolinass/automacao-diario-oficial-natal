from urllib.parse import urlsplit, urlunsplit


PORTAL_URL = "https://www.natal.rn.gov.br/dom"
PORTAL_HOSTS = {"www.natal.rn.gov.br", "natal.rn.gov.br"}


def official_url(value):
    try:
        url = urlsplit(value)
    except ValueError:
        return None
    if url.scheme != "https" or url.netloc.lower() not in PORTAL_HOSTS:
        return None
    return urlunsplit(("https", url.netloc.lower(), url.path, url.query, ""))


def official_pdf_url(value):
    url = official_url(value)
    if url and len(url.encode("utf-8")) <= 2048 and urlsplit(url).path.lower().endswith(".pdf"):
        return url
    return None
