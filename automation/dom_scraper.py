from time import sleep
from urllib.parse import urlsplit, urlunsplit

from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select, WebDriverWait


PORTAL_URL = "https://www.natal.rn.gov.br/dom"
PORTAL_HOSTS = {"www.natal.rn.gov.br", "natal.rn.gov.br"}
SEARCH_BUTTON = (By.CSS_SELECTOR, "button.btn.btn-primary.m-2[data-attach-loading]")
ROWS = (By.CSS_SELECTOR, ".lista-documento li")
EMPTY = (By.CSS_SELECTOR, ".lista-documento .empty, #example .dataTables_empty, #example .dt-empty")
NEXT = (By.CSS_SELECTOR, "#example_next, #example_wrapper .dt-paging-button.next")
PAGINATION = (By.CSS_SELECTOR, "#example_paginate, #example_wrapper .dt-paging")


class CollectionError(RuntimeError):
    pass


def official_url(value):
    try:
        url = urlsplit(value)
    except ValueError:
        return None
    if url.scheme != "https" or url.netloc.lower() not in PORTAL_HOSTS:
        return None
    return urlunsplit(("https", url.netloc.lower(), url.path, url.query, ""))


class DomScraper:
    def __init__(self, driver, timeout=15, page_delay=1):
        self.driver = driver
        self.wait = WebDriverWait(
            driver, timeout, ignored_exceptions=(StaleElementReferenceException,)
        )
        self.page_delay = page_delay

    def _page(self, driver):
        if not official_url(driver.current_url):
            raise CollectionError("A página de resultados está fora do portal oficial")
        markers = []
        documents = []
        for row in driver.find_elements(*ROWS):
            if not row.is_displayed():
                continue
            for anchor in row.find_elements(By.CSS_SELECTOR, "a[href]"):
                url = official_url(anchor.get_property("href") or "")
                if url and urlsplit(url).path.lower().endswith(".pdf"):
                    filename = urlsplit(url).path.rsplit("/", 1)[-1]
                    title = anchor.text.strip() or row.text.strip() or filename
                    documents.append({"title": title, "url": url})
                    markers.append(row.id)
        if not documents:
            markers = [
                element.id for element in driver.find_elements(*EMPTY) if element.is_displayed()
            ]
        return tuple(markers), tuple(documents)

    def _wait_for_page(self, previous, message):
        def refreshed(driver):
            page = self._page(driver)
            return page if page[0] and page != previous else False

        try:
            return self.wait.until(refreshed)
        except TimeoutException as error:
            raise CollectionError(message) from error

    def _check_period(self, month, year):
        selected = tuple(
            Select(self.driver.find_element(By.NAME, field)).first_selected_option.get_property("value")
            for field in ("mes", "ano")
        )
        if selected != (f"{month:02d}", str(year)):
            raise CollectionError("O portal não confirmou o período solicitado")

    def _next_button(self):
        controls = [element for element in self.driver.find_elements(*NEXT) if element.is_displayed()]
        if controls:
            return controls[0]
        if any(element.is_displayed() for element in self.driver.find_elements(*PAGINATION)):
            raise CollectionError("Controle de próxima página não identificado")
        return None

    def collect(self, month, year):
        self.driver.get(PORTAL_URL)
        if not official_url(self.driver.current_url):
            raise CollectionError("A página inicial está fora do portal oficial")
        Select(self.driver.find_element(By.NAME, "mes")).select_by_value(f"{month:02d}")
        Select(self.driver.find_element(By.NAME, "ano")).select_by_value(str(year))
        previous = self._page(self.driver)
        self.driver.find_element(*SEARCH_BUTTON).click()
        page = self._wait_for_page(previous, "O portal não atualizou os resultados da pesquisa")
        by_url = {}
        seen_pages = set()

        for page_number in range(1, 101):
            self._check_period(month, year)
            _, documents = page
            if not documents and page_number > 1:
                raise CollectionError("O portal apresentou página vazia durante a paginação")
            page_urls = tuple(sorted({document["url"] for document in documents}))
            if page_urls in seen_pages:
                raise CollectionError("O portal repetiu uma página de resultados")
            seen_pages.add(page_urls)
            for document in documents:
                by_url.setdefault(document["url"], document)

            button = self._next_button()
            if button is None or not button.is_enabled():
                return list(by_url.values())
            disabled = button.get_dom_attribute("aria-disabled") == "true"
            classes = (button.get_dom_attribute("class") or "").split()
            if disabled or "disabled" in classes:
                return list(by_url.values())
            if not documents:
                raise CollectionError("O portal apresentou paginação em uma página vazia")
            if page_number == 100:
                break
            sleep(self.page_delay)
            button.click()
            page = self._wait_for_page(page, "O portal não avançou para a próxima página")

        raise CollectionError("A paginação excedeu o limite de 100 páginas")
