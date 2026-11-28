"""Тести всіх п’яти адаптерів, валідації та пакетного імпорту."""

import json
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import Workbook

from adapters import CSVAdapter, DataAdapter, ExcelAdapter, JSONAdapter, XMLAdapter, YAMLAdapter
from adapters.base import DataImportError, FIELDS
from models.product import Product
from services.importer import DataImporter

DATA = Path(__file__).resolve().parents[1] / "data"
EXPECTED = Product(1, "Клавіатура", Decimal("1200.50"), "Електроніка")


class AdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.importer = DataImporter()

    def text_file(self, name: str, text: str) -> Path:
        path = self.work / name
        path.write_text(text, encoding="utf-8")
        return path

    def workbook(self, header: tuple[str, ...], row: tuple[object, ...]) -> Path:
        target = self.work / "test.xlsx"
        book = Workbook()
        try:
            sheet = book.worksheets[0]
            sheet.append(header)
            sheet.append(row)
            book.save(target)
        finally:
            book.close()
        return target

    def check_example(self, adapter: type[DataAdapter], filename: str) -> None:
        products = self.importer.import_data(adapter(DATA / filename))
        self.assertEqual(len(products), 4)
        self.assertEqual(products[0], EXPECTED)
        self.assertIsInstance(products[0].price, Decimal)

    def test_csv(self) -> None:
        self.check_example(CSVAdapter, "products.csv")

    def test_json(self) -> None:
        self.check_example(JSONAdapter, "products.json")

    def test_xml(self) -> None:
        self.check_example(XMLAdapter, "products.xml")

    def test_yaml(self) -> None:
        self.check_example(YAMLAdapter, "products.yaml")

    def test_excel(self) -> None:
        self.check_example(ExcelAdapter, "products.xlsx")

    def test_csv_missing_field_and_extra_column(self) -> None:
        inputs = [
            ("product_id,name,price\n1,Чашка,12\n", "category"),
            ("product_id,name,price,category\n1,Чашка,12,Дім,зайве\n", "Запис №1"),
        ]
        for contents, expected in inputs:
            with self.subTest(contents=contents):
                path = self.text_file("test.csv", contents)
                with self.assertRaisesRegex(DataImportError, expected):
                    self.importer.import_data(CSVAdapter(path))

    def test_json_invalid_documents(self) -> None:
        for contents in ('{"products":[]}', '[{"name":1,"name":2}]', '[{"name":'):
            with self.subTest(contents=contents):
                path = self.text_file("test.json", contents)
                with self.assertRaisesRegex(DataImportError, "test.json"):
                    self.importer.import_data(JSONAdapter(path))

    def test_xml_invalid_documents(self) -> None:
        for contents in (
            "<items/>",
            "<products><product></products>",
            "<products><product><product_id>1</product_id><name>Чашка</name>"
            "<price>12</price><category>Дім</category><price>20</price></product></products>",
        ):
            with self.subTest(contents=contents):
                path = self.text_file("test.xml", contents)
                with self.assertRaisesRegex(DataImportError, "test.xml"):
                    self.importer.import_data(XMLAdapter(path))

    def test_yaml_invalid_documents(self) -> None:
        for contents in ("products: []", "- name: A\n  name: B\n", "- [", "!!python/object:builtins.object {}"):
            with self.subTest(contents=contents):
                path = self.text_file("test.yaml", contents)
                with self.assertRaisesRegex(DataImportError, "test.yaml"):
                    self.importer.import_data(YAMLAdapter(path))

    def test_excel_missing_column_and_corrupt_archive(self) -> None:
        path = self.workbook(FIELDS[:-1], (1, "Чашка", 12))
        with self.assertRaisesRegex(DataImportError, "category"):
            self.importer.import_data(ExcelAdapter(path))
        path.write_bytes(b"not an Excel workbook")
        with self.assertRaisesRegex(DataImportError, "test.xlsx"):
            self.importer.import_data(ExcelAdapter(path))

    def test_invalid_values_across_formats(self) -> None:
        fixtures = [
            self.text_file("bad.csv", "product_id,name,price,category\n1,Чашка,-1,Дім\n"),
            self.text_file("bad.json", '[{"product_id":1,"name":"Чашка","price":true,"category":"Дім"}]'),
            self.text_file(
                "bad.xml",
                "<products><product><product_id>1</product_id><name>Чашка</name>"
                "<price>NaN</price><category>Дім</category></product></products>",
            ),
            self.text_file("bad.yml", "- {product_id: 1, name: Чашка, price: 'Infinity', category: Дім}"),
            self.workbook(FIELDS, (1, "Чашка", "невідомо", "Дім")),
        ]
        for path in fixtures:
            with self.subTest(path=path):
                with self.assertRaisesRegex(DataImportError, "запис №1.*price"):
                    self.importer.import_files([path])

    def test_missing_file_for_every_adapter(self) -> None:
        for extension in ("csv", "json", "xml", "yaml", "xlsx"):
            with self.subTest(extension=extension):
                with self.assertRaisesRegex(DataImportError, "missing"):
                    self.importer.import_files([self.work / f"missing.{extension}"])

    def test_batch_order_and_uppercase_extension(self) -> None:
        path = self.text_file(
            "FIRST.JSON",
            json.dumps([{"product_id": 99, "name": "Чашка", "price": "12.10", "category": "Дім"}]),
        )
        products = self.importer.import_files([path, DATA / "products.csv", DATA / "products.xlsx"])
        self.assertEqual([product.product_id for product in products], [99, 1, 2, 3, 4, 1, 2, 3, 4])

    def test_unsupported_extension(self) -> None:
        with self.assertRaisesRegex(DataImportError, "непідтримуваний формат"):
            self.importer.import_files([self.work / "products.txt"])

    def test_json_preserves_decimal_digits(self) -> None:
        path = self.text_file(
            "precision.json",
            '[{"product_id":1,"name":"Чашка","price":0.1234567890123456789,"category":"Дім"}]',
        )
        self.assertEqual(self.importer.import_files([path])[0].price, Decimal("0.1234567890123456789"))

    def test_empty_input_and_required_values(self) -> None:
        self.assertEqual(self.importer.import_files([self.text_file("empty.json", "[]")]), [])
        row = {"product_id": 1, "name": "Чашка", "price": "12.10", "category": "Дім"}
        for field, value in (("product_id", True), ("product_id", 1.5), ("name", " "), ("category", None)):
            with self.subTest(field=field, value=value):
                path = self.text_file("bad.json", json.dumps([{**row, field: value}]))
                with self.assertRaisesRegex(DataImportError, field):
                    self.importer.import_files([path])
