import argparse
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


def parse_arguments(argv):
    parser = argparse.ArgumentParser(description="Registrar e baixar publicações do Diário Oficial de Natal.")
    add_period_arguments(parser)
    parser.add_argument("--refresh", action="store_true", help="Revalidar PDFs já armazenados.")
    return parse_period(parser, argv)


def add_period_arguments(parser):
    parser.add_argument("--month", type=int, choices=range(1, 13), metavar="MÊS")
    parser.add_argument("--year", type=int, metavar="ANO")


def parse_period(parser, argv):
    args = parser.parse_args(argv)
    if (args.month is None) != (args.year is None):
        parser.error("--month e --year devem ser informados juntos")
    if args.year is None:
        today = datetime.now(ZoneInfo("America/Fortaleza")).date()
        previous_month = today.replace(day=1) - timedelta(days=1)
        args.month, args.year = previous_month.month, previous_month.year
    try:
        date(args.year, args.month, 1)
    except ValueError:
        parser.error("--year deve estar entre 1 e 9999")
    return args


def discover(month, year):
    from automation.dom_scraper import DomScraper
    from automation.driver_manager import DriverManager

    driver = DriverManager(download_dir=None).setup_driver()
    try:
        driver.set_page_load_timeout(30)
        return DomScraper(driver).collect(month, year)
    finally:
        driver.quit()


def ingest(month, year, refresh):
    import requests

    from api.database import SessionLocal
    from automation.ingestion import Ingestion
    from automation.pdf_handler import PDFHandler
    from config.settings import DOWNLOAD_DIR

    with requests.Session() as session:
        return Ingestion(SessionLocal, PDFHandler(session, DOWNLOAD_DIR)).execute(
            discover, month, year, refresh
        )


def main(argv=None):
    args = parse_arguments(argv)
    print(f"Período solicitado: {args.month:02d}/{args.year}")
    try:
        result = ingest(args.month, args.year, args.refresh)
    except Exception as error:
        print(f"Falha ao registrar a execução ({type(error).__name__}).", file=sys.stderr)
        return 1

    print(
        f"Execução {result.run_id} | descobertos: {result.discovered} | "
        f"baixados: {result.downloaded} | ignorados: {result.skipped} | falhas: {result.failed}"
    )
    if result.error:
        print(result.error, file=sys.stderr)
    return int(bool(result.error or result.failed))


if __name__ == "__main__":
    raise SystemExit(main())
