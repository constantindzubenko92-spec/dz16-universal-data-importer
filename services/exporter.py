"""Експорт одного звіту в CSV, JSON та XML."""

import csv
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from models.product import Product
from .analyzer import AnalysisReport

REPORT_FILES = ("report.csv", "report.json", "report.xml")
INVALID_XML_TEXT = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _summary(report: AnalysisReport) -> dict[str, int | str]:
    return {
        "product_count": report.product_count,
        "total_value": str(report.total_value),
        "average_price": str(report.average_price),
    }


def _product_fields(product: Product) -> dict[str, int | str]:
    return {
        "product_id": product.product_id,
        "name": product.name,
        "price": str(product.price),
        "category": product.category,
    }


class DataExporter:
    """Записати підсумки, найдорожчий товар і розподіл за категоріями."""

    def export_all(self, report: AnalysisReport, directory: Path) -> tuple[Path, ...]:
        """Підготувати три звіти перед публікацією у вихідній директорії."""
        directory.mkdir(parents=True, exist_ok=True)
        targets = tuple(directory / name for name in REPORT_FILES)
        for target in targets:
            if target.is_dir():
                raise IsADirectoryError(f"Ціль звіту є директорією: {target}")

        with TemporaryDirectory(prefix=".report-", dir=directory) as staging:
            staged = tuple(Path(staging) / name for name in REPORT_FILES)
            self.export_csv(report, staged[0])
            self.export_json(report, staged[1])
            self.export_xml(report, staged[2])
            for source, target in zip(staged, targets, strict=True):
                source.replace(target)
        return targets

    def export_csv(self, report: AnalysisReport, path: Path) -> None:
        columns = ("section", "metric", "value", "product_id", "name", "price", "category")
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            for key, value in _summary(report).items():
                writer.writerow({"section": "summary", "metric": key, "value": value})
            if report.most_expensive is not None:
                writer.writerow({"section": "most_expensive", **_product_fields(report.most_expensive)})
            for products in report.categories.values():
                for product in products:
                    writer.writerow({"section": "category", **_product_fields(product)})

    def export_json(self, report: AnalysisReport, path: Path) -> None:
        most_expensive = report.most_expensive
        document = {
            **_summary(report),
            "most_expensive": _product_fields(most_expensive) if most_expensive is not None else None,
            "categories": {
                category: [_product_fields(product) for product in products]
                for category, products in report.categories.items()
            },
        }
        with path.open("w", encoding="utf-8") as stream:
            json.dump(document, stream, ensure_ascii=False, indent=2)
            stream.write("\n")

    def export_xml(self, report: AnalysisReport, path: Path) -> None:
        root = ElementTree.Element("report")
        self._xml_fields(ElementTree.SubElement(root, "summary"), _summary(report))
        expensive = ElementTree.SubElement(root, "most_expensive")
        if report.most_expensive is not None:
            self._xml_fields(expensive, _product_fields(report.most_expensive))
        categories = ElementTree.SubElement(root, "categories")
        for name, products in report.categories.items():
            category = ElementTree.SubElement(categories, "category")
            self._xml_fields(category, {"name": name})
            for product in products:
                self._xml_fields(ElementTree.SubElement(category, "product"), _product_fields(product))
        tree = ElementTree.ElementTree(root)
        ElementTree.indent(tree)
        with path.open("wb") as stream:
            tree.write(stream, encoding="utf-8", xml_declaration=True)

    @staticmethod
    def _xml_fields(parent: ElementTree.Element, fields: dict[str, int | str]) -> None:
        for name, value in fields.items():
            text = str(value)
            if INVALID_XML_TEXT.search(text):
                raise ValueError(f"Поле {name} містить символ, заборонений у XML.")
            ElementTree.SubElement(parent, name).text = text
