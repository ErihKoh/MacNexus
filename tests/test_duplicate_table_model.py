
"""Тести моделі таблиці результатів пошуку дублікатів."""

import unittest
from pathlib import Path

from PySide6.QtCore import Qt
from src.models.duplicate_file_group import DuplicateFileGroup
from src.models.file_entry import FileEntry
from src.ui.models.duplicate_table_model import DuplicateTableModel


class TestDuplicateTableModel(unittest.TestCase):
    """Перевіряє відображення груп дублікатів у таблиці."""

    def setUp(self) -> None:
        self.model = DuplicateTableModel()

        self.first_file = FileEntry(
            path=Path("/tmp/first.txt"),
            name="first.txt",
            size=1024,
            modified_at=1000.0,
        )
        self.second_file = FileEntry(
            path=Path("/tmp/second.txt"),
            name="second.txt",
            size=1024,
            modified_at=1000.0,
        )

        self.file_hash = "a" * 64

        self.group = DuplicateFileGroup(
            files=(self.first_file, self.second_file),
            size=1024,
            sha256=self.file_hash,
        )

    def test_initial_model_is_empty(self) -> None:
        self.assertEqual(self.model.rowCount(), 0)
        self.assertEqual(self.model.columnCount(), 4)

    def test_headers(self) -> None:
        expected = ("Назва", "Розмір", "SHA-256", "Шлях")

        actual = tuple(
            self.model.headerData(
                column,
                Qt.Orientation.Horizontal,
                Qt.ItemDataRole.DisplayRole,
            )
            for column in range(self.model.columnCount())
        )

        self.assertEqual(actual, expected)

    def test_set_groups_creates_row_for_each_file(self) -> None:
        self.model.set_groups([self.group])

        self.assertEqual(self.model.rowCount(), 2)

    def test_data_returns_file_information(self) -> None:
        self.model.set_groups([self.group])

        expected_rows = [
            ("first.txt", "1.0 KB", self.file_hash, "/tmp/first.txt"),
            ("second.txt", "1.0 KB", self.file_hash, "/tmp/second.txt"),
        ]

        for row, expected_values in enumerate(expected_rows):
            for column, expected in enumerate(expected_values):
                index = self.model.index(row, column)

                self.assertEqual(
                    self.model.data(index, Qt.ItemDataRole.DisplayRole),
                    expected,
                )

    def test_size_column_is_right_aligned(self) -> None:
        self.model.set_groups([self.group])

        index = self.model.index(0, 1)
        alignment = self.model.data(index, Qt.ItemDataRole.TextAlignmentRole)

        expected = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.assertEqual(alignment, expected)

    def test_file_at_returns_correct_file(self) -> None:
        self.model.set_groups([self.group])

        self.assertEqual(self.model.file_at(0), self.first_file)
        self.assertEqual(self.model.file_at(1), self.second_file)
        self.assertIsNone(self.model.file_at(2))
        self.assertIsNone(self.model.file_at(-1))

    def test_set_groups_replaces_previous_data(self) -> None:
        self.model.set_groups([self.group])
        self.model.set_groups([])

        self.assertEqual(self.model.rowCount(), 0)

    def test_clear_removes_all_rows(self) -> None:
        self.model.set_groups([self.group])
        self.model.clear()

        self.assertEqual(self.model.rowCount(), 0)

    def test_clear_on_empty_model(self) -> None:
        self.model.clear()

        self.assertEqual(self.model.rowCount(), 0)

    def test_data_returns_none_for_invalid_index(self) -> None:
        self.assertIsNone(self.model.data(self.model.index(-1, 0)))
        self.assertIsNone(self.model.data(self.model.index(0, 0)))


if __name__ == "__main__":
    unittest.main()
