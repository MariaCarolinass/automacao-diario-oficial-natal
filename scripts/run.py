import argparse
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


def parse_period(argv):
    parser = argparse.ArgumentParser(description="Registrar publicações do Diário Oficial de Natal.")
    parser.add_argument("--month", type=int, choices=range(1, 13), metavar="MÊS")
    parser.add_argument("--year", type=int, metavar="ANO")
    args = parser.parse_args(argv)
    if (args.month is None) != (args.year is None):
        parser.error("--month e --year devem ser informados juntos")
    if args.year is None:
        today = datetime.now(ZoneInfo("America/Fortaleza")).date()
        previous_month = today.replace(day=1) - timedelta(days=1)
        return previous_month.month, previous_month.year
    try:
        date(args.year, args.month, 1)
    except ValueError:
        parser.error("--year deve estar entre 1 e 9999")
    return args.month, args.year


def discover(month, year):
    from automation.dom_scraper import DomScraper
    from automation.driver_manager import DriverManager

    driver = DriverManager(download_dir=None).setup_driver()
    try:
        driver.set_page_load_timeout(30)
        return DomScraper(driver).collect(month, year)
    finally:
        driver.quit()


def persist(documents, month, year):
    from api.crud import add_dom_files
    from api.database import SessionLocal

    with SessionLocal.begin() as db:
        add_dom_files(db, documents, month, year)


def main(argv=None):
    month, year = parse_period(argv)
    print(f"Período solicitado: {month:02d}/{year}")
    try:
        documents = discover(month, year)
    except Exception as error:
        print(f"Falha na coleta: {error}", file=sys.stderr)
        return 1

    if documents:
        try:
            persist(documents, month, year)
        except Exception as error:
            print(f"Falha ao registrar publicações ({type(error).__name__}).", file=sys.stderr)
            return 1

    print(f"Publicações descobertas e registradas: {len(documents)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
