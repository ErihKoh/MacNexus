"""Тести моделі групи дублікатів."""

import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from src.models.duplicate_file_group import DuplicateFileGroup
from src.models.file_entry import FileEntry


class TestDuplicateFileGroup(unittest.TestCase):
    """Перевіряє DuplicateFileGroup."""

    def setUp(self) -> None:
        self.first_file = FileEntry(
            path=Path("/tmp/first.txt"),
            name="first.txt",
            size=100,
            modified_at=1000.0,
        )

        self.second_file = FileEntry(
            path=Path("/tmp/second.txt"),
            name="second.txt",
            size=100,
            modified_at=2000.0,
        )

        self.sha256 = "a" * 64

        self.group = DuplicateFileGroup(
            files=(self.first_file, self.second_file),
            size=100,
            sha256=self.sha256,
        )

    def test_group_stores_files_and_metadata(self) -> None:
        self.assertEqual(
            self.group.files,
            (self.first_file, self.second_file),
        )
        self.assertEqual(self.group.size, 100)
        self.assertEqual(self.group.sha256, self.sha256)

    def test_files_are_stored_as_tuple(self) -> None:
        self.assertIsInstance(self.group.files, tuple)

    def test_group_is_immutable(self) -> None:
        with self.assertRaises(FrozenInstanceError):
            self.group.__setattr__("size", 200)


if __name__ == "__main__":
    unittest.main()