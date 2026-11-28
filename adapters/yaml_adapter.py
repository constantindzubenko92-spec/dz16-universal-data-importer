"""Адаптер списку товарів у YAML."""

from collections.abc import Generator

from .base import DataAdapter


class YAMLAdapter(DataAdapter):
    """Прочитати YAML без створення довільних об’єктів Python."""

    def _rows(self) -> Generator[object, None, None]:
        try:
            import yaml
        except ImportError as error:
            raise ValueError("Для YAML встановіть PyYAML із requirements.txt.") from error
        class UniqueLoader(yaml.SafeLoader):
            """Відхиляти повторювані ключі у YAML-об’єктах."""

            def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[object, object]:
                result = super().construct_mapping(node, deep)
                if len(result) != len(node.value):
                    raise ValueError("YAML-об’єкт містить повторюване поле.")
                return result

        with self.path.open(encoding="utf-8-sig") as stream:
            try:
                document = yaml.load(stream, Loader=UniqueLoader)
            except yaml.YAMLError as error:
                raise ValueError(f"Некоректний YAML: {error}") from error
        yield from self.require_list(document)
