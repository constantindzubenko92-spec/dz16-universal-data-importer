"""Тести аналізу, розширення імпорту та трьох форматів звіту."""

import csv
import json
import os
import subprocess
import sys
import unittest
from collections.abc import Generator
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from adapters.base import DataAdapter
from models.product import Product
from services.analyzer import DataAnalyzer
from services.exporter import REPORT_FILES, DataExporter
from services.importer import DataImporter

ROOT = Path(__file__).resolve().parents[1]


class NewAdapter(DataAdapter):
    """Приклад підключення нового адаптера через словник форматів."""

    def _rows(self) -> Generator[object, None, None]:
        yield {"product_id": 1, "name": "Чашка", "price": "0.10", "category": "Дім"}


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.products = [
            Product(1, "Чашка", Decimal("0.10"), "Дім"),
            Product(2, "Ваза & декор", Decimal("0.20"), "Дім"),
            Product(3, "Ручка", Decimal("0.20"), "Канцелярія"),
        ]

    def test_analyzer_only_needs_products(self) -> None:
        analyzer = DataAnalyzer()
        self.assertEqual(analyzer.calculate_total_value(self.products), Decimal("0.50"))
        self.assertEqual(analyzer.calculate_average_price(self.products), Decimal("0.50") / 3)
        self.assertEqual(analyzer.get_most_expensive(self.products), self.products[1])
        self.assertEqual(analyzer.group_by_category(self.products)["Дім"], self.products[:2])

    def test_empty_input_and_empty_report(self) -> None:
        report = DataAnalyzer().analyze([])
        self.assertEqual((report.product_count, report.total_value, report.average_price), (0, 0, 0))
        self.assertIsNone(report.most_expensive)
        self.assertEqual(report.categories, {})
        DataExporter().export_all(report, self.work)
        with (self.work / "report.json").open(encoding="utf-8") as stream:
            self.assertIsNone(json.load(stream)["most_expensive"])

    def test_new_adapter_needs_no_analyzer_change(self) -> None:
        importer = DataImporter({".demo": NewAdapter})
        report = DataAnalyzer().analyze(importer.import_files([Path("sample.demo")]))
        self.assertEqual(report.total_value, Decimal("0.10"))

    def test_equivalent_analysis_for_all_input_formats(self) -> None:
        importer = DataImporter()
        analyzer = DataAnalyzer()
        reports = [
            analyzer.analyze(importer.import_files([ROOT / "data" / f"products.{suffix}"]))
            for suffix in ("csv", "json", "xml", "yaml", "xlsx")
        ]
        self.assertTrue(all(report == reports[0] for report in reports))
        self.assertEqual(reports[0].total_value, Decimal("2796.00"))
        self.assertEqual(reports[0].average_price, Decimal("699.00"))

    def test_reports_include_same_metrics_and_products(self) -> None:
        report = DataAnalyzer().analyze(self.products)
        targets = DataExporter().export_all(report, self.work)
        self.assertEqual(tuple(path.name for path in targets), REPORT_FILES)
        with targets[0].open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual({row["metric"]: row["value"] for row in rows[:3]}, {
            "product_count": "3", "total_value": "0.50", "average_price": str(report.average_price),
        })
        self.assertEqual(rows[3]["name"], "Ваза & декор")
        self.assertEqual(len([row for row in rows if row["section"] == "category"]), 3)

        with targets[1].open(encoding="utf-8") as stream:
            document = json.load(stream)
        self.assertEqual(document["total_value"], "0.50")
        self.assertEqual(document["most_expensive"]["name"], "Ваза & декор")
        self.assertEqual(len(document["categories"]["Дім"]), 2)

        root = ElementTree.parse(targets[2]).getroot()
        self.assertEqual(root.findtext("summary/total_value"), "0.50")
        self.assertEqual(root.findtext("most_expensive/name"), "Ваза & декор")
        self.assertEqual(len(root.findall("categories/category/product")), 3)

    def test_invalid_xml_does_not_publish_any_report(self) -> None:
        products = [Product(1, "Чашка\x00", Decimal("1"), "Дім")]
        report = DataAnalyzer().analyze(products)
        with self.assertRaisesRegex(ValueError, "XML"):
            DataExporter().export_all(report, self.work)
        self.assertEqual(list(self.work.iterdir()), [])

    def cli(self, *arguments: Path | str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ROOT / "main.py"), *map(str, arguments)],
            cwd=self.work, text=True, capture_output=True,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            timeout=15,
        )

    def test_cli_batch_and_all_reports(self) -> None:
        paths = [ROOT / "data" / f"products.{suffix}" for suffix in ("csv", "json", "xml", "yaml", "xlsx")]
        result = self.cli(*paths, "--output", "reports")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Товарів: 20", result.stdout)
        self.assertIn("Імпортовано", result.stderr)
        self.assertEqual({path.name for path in (self.work / "reports").iterdir()}, set(REPORT_FILES))

    def test_cli_invalid_input_does_not_publish_partial_batch(self) -> None:
        result = self.cli(ROOT / "data/products.csv", "missing.json", "--output", "reports")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("missing.json", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse((self.work / "reports").exists())

    def test_cli_protects_input_from_report_overwrite(self) -> None:
        input_path = self.work / "report.json"
        input_path.write_text("[]", encoding="utf-8")
        result = self.cli(input_path, "--output", self.work)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(input_path.read_text(encoding="utf-8"), "[]")
