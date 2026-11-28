"""Адаптер документа XML зі списком товарів."""

from collections.abc import Generator
from xml.etree import ElementTree

from .base import DataAdapter


class XMLAdapter(DataAdapter):
    """Прочитати елементи product у кореневому елементі products."""

    format_errors = (ElementTree.ParseError,)

    def _rows(self) -> Generator[object, None, None]:
        with self.path.open("rb") as stream:
            root = ElementTree.parse(stream).getroot()
        if root.tag != "products" or root.attrib or (root.text or "").strip():
            raise ValueError("Очікується кореневий елемент <products> зі списком товарів.")
        for number, item in enumerate(root, start=1):
            if item.tag != "product" or item.attrib or (item.text or "").strip() or (item.tail or "").strip():
                raise ValueError(f"Запис №{number}: очікується елемент <product> з полями товару.")
            fields = tuple(field.tag for field in item)
            self.validate_columns(fields)
            if any(len(field) or field.attrib or (field.tail or "").strip() for field in item):
                raise ValueError(f"Запис №{number}: значення поля має бути текстом.")
            yield {field.tag: field.text for field in item}
