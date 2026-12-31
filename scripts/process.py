import argparse
import sys

from scripts.run import add_period_arguments, parse_period


def main(argv=None):
    parser = argparse.ArgumentParser(description="Extrair e segmentar PDFs já armazenados.")
    add_period_arguments(parser)
    args = parse_period(parser, argv)

    from api.database import SessionLocal
    from config.settings import DOWNLOAD_DIR
    from processing.pipeline import process_period

    try:
        result = process_period(SessionLocal, DOWNLOAD_DIR, args.month, args.year)
    except Exception as error:
        print(f"Falha ao processar o período ({type(error).__name__}).", file=sys.stderr)
        return 1

    print(
        f"Período {args.month:02d}/{args.year} | selecionados: {result.selected} | "
        f"extraídos: {result.extracted} | precisam de OCR: {result.needs_ocr} | "
        f"ignorados: {result.skipped} | falhas: {result.failed}"
    )
    return int(result.failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
