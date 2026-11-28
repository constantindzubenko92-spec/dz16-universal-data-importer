"""Адаптери джерел і таблиця підтримуваних розширень."""

from .base import DataAdapter
from .csv_adapter import CSVAdapter
from .excel_adapter import ExcelAdapter
from .json_adapter import JSONAdapter
from .xml_adapter import XMLAdapter
from .yaml_adapter import YAMLAdapter

DEFAULT_ADAPTERS: dict[str, type[DataAdapter]] = {
    ".csv": CSVAdapter,
    ".json": JSONAdapter,
    ".xml": XMLAdapter,
    ".yaml": YAMLAdapter,
    ".yml": YAMLAdapter,
    ".xlsx": ExcelAdapter,
}
