"""Адаптер першого аркуша книги Excel (.xlsx)."""

from collections.abc import Generator
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from .base import DataAdapter


class ExcelAdapter(DataAdapter):
    """Прочитати заголовки та рядки першого аркуша Excel."""

    format_errors = (BadZipFile, KeyError, ParseError)

    def _rows(self) -> Generator[object, None, None]:
        try:
            from openpyxl import load_workbook
            from openpyxl.utils.exceptions import InvalidFileException
        except ImportError as error:
            raise ValueError("Для Excel встановіть openpyxl із requirements.txt.") from error
        with self.path.open("rb") as stream:
            try:
                workbook = load_workbook(stream, read_only=True, data_only=True)
            except InvalidFileException as error:
                raise ValueError(f"Некоректна книга Excel: {error}") from error
            try:
                if not workbook.worksheets:
                    raise ValueError("Книга Excel не містить аркушів.")
                rows = workbook.worksheets[0].iter_rows(values_only=True)
                header = next(rows, ())
                self.validate_columns(header)
                for row in rows:
                    if any(value is not None for value in row):
                        yield dict(zip(header, row, strict=True))
            finally:
                workbook.close()
