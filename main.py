"""CLI Universal Data Importer."""

import argparse
import logging
from collections.abc import Sequence
from decimal import DecimalException
from pathlib import Path

from services.analyzer import DataAnalyzer
from services.exporter import REPORT_FILES, DataExporter
from services.importer import DataImporter

ROOT = Path(__file__).resolve().parent
LOGGER = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Імпорт товарів та аналіз даних з різних форматів")
    parser.add_argument(
        "files", type=Path, nargs="*", metavar="FILE",
        help="Вхідні файли CSV, JSON, XML, YAML або XLSX. Типово: data/products.json.",
    )
    parser.add_argument(
        "-o", "--output", type=Path, default=ROOT / "output", metavar="DIR",
        help="Директорія для звітів. Типово: output/ у проєкті.",
    )
    args = parser.parse_args(argv)
    paths: list[Path] = args.files or [ROOT / "data/products.json"]
    directory: Path = args.output
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    try:
        targets = {(directory / name).resolve() for name in REPORT_FILES}
        if any(path.resolve() in targets for path in paths):
            raise ValueError("Вхідні файли й цілі звітів мають бути різними.")
        products = DataImporter().import_files(paths)
        report = DataAnalyzer().analyze(products)
        written = DataExporter().export_all(report, directory)
    except (OSError, ValueError, DecimalException) as error:
        LOGGER.error("%s", error)
        return 1

    print(f"Товарів: {report.product_count}")
    print(f"Загальна вартість: {report.total_value}")
    print(f"Середня ціна: {report.average_price}")
    if report.most_expensive is not None:
        product = report.most_expensive
        print(f"Найдорожчий товар: {product.name} ({product.price})")
    for path in written:
        LOGGER.info("Збережено звіт: %s", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
