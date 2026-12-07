"""Тести сервісу сканування файлової системи."""

import tempfile
import unittest
from pathlib import Path

from src.services.file_scanner import FileScanner


class TestFileScanner(unittest.TestCase):
    """Перевіряє роботу FileScanner."""

    def setUp(self) -> None:
        self.scanner = FileScanner()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_scan_returns_files(self) -> None:
        """Перевіряє пошук файлів у каталозі."""

        file_path = self.root / "document.txt"
        file_path.write_text("Hello MacNexus", encoding="utf-8")

        result = self.scanner.scan(self.root)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].name, "document.txt")
        self.assertEqual(result[0].size, 14)
        self.assertEqual(result[0].path, file_path)

    def test_scan_finds_files_in_subdirectories(self) -> None:
        """Перевіряє рекурсивне сканування."""

        nested_dir = self.root / "documents"
        nested_dir.mkdir()

        (nested_dir / "report.pdf").write_bytes(b"PDF")
        (self.root / "image.png").write_bytes(b"PNG")

        result = self.scanner.scan(self.root)

        self.assertEqual(len(result), 2)

        names = {entry.name for entry in result}

        self.assertEqual(names, {"report.pdf", "image.png"})

    def test_scan_returns_empty_list_for_empty_directory(self) -> None:
        """Перевіряє порожній каталог."""

        result = self.scanner.scan(self.root)

        self.assertEqual(result, [])

    def test_scan_raises_error_for_missing_directory(self) -> None:
        """Перевіряє обробку неіснуючого каталогу."""

        missing_path = self.root / "missing"

        with self.assertRaises(FileNotFoundError):
            self.scanner.scan(missing_path)

    def test_scan_raises_error_for_file_path(self) -> None:
        """Перевіряє передачу шляху до файлу замість каталогу."""

        file_path = self.root / "document.txt"
        file_path.write_text("Test", encoding="utf-8")

        with self.assertRaises(NotADirectoryError):
            self.scanner.scan(file_path)

    def test_scan_does_not_follow_symlinks(self) -> None:
        """Перевіряє пропуск символічних посилань."""

        target = self.root / "target.txt"
        target.write_text("Target", encoding="utf-8")

        link = self.root / "link.txt"

        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest("Створення символічних посилань недоступне.")

        result = self.scanner.scan(self.root)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].name, "target.txt")

    def test_scan_stream_calculates_directory_statistics(self) -> None:
        """Перевіряє сумарний розмір і кількість файлів у директоріях."""

        nested_dir = self.root / "documents"
        deep_dir = nested_dir / "reports"
        deep_dir.mkdir(parents=True)

        (self.root / "root.txt").write_bytes(b"12")
        (nested_dir / "document.txt").write_bytes(b"123")
        (deep_dir / "report.txt").write_bytes(b"12345")

        directories = []

        self.scanner.scan_stream(
            self.root,
            on_directory=directories.append,
        )

        stats = {entry.path: entry for entry in directories}

        self.assertEqual(stats[self.root].size, 10)
        self.assertEqual(stats[self.root].file_count, 3)

        self.assertEqual(stats[nested_dir].size, 8)
        self.assertEqual(stats[nested_dir].file_count, 2)

        self.assertEqual(stats[deep_dir].size, 5)
        self.assertEqual(stats[deep_dir].file_count, 1)

    def test_scan_stream_skips_excluded_directories(self) -> None:
        """Перевіряє пропуск каталогів за заданою умовою."""

        excluded_dir = self.root / ".venv"
        nested_dir = excluded_dir / "lib"
        nested_dir.mkdir(parents=True)

        (excluded_dir / "config.txt").write_text("config", encoding="utf-8")
        (nested_dir / "module.py").write_text("module", encoding="utf-8")
        (self.root / "document.txt").write_text("document", encoding="utf-8")

        files = []
        directories = []

        self.scanner.scan_stream(
            self.root,
            on_file=files.append,
            on_directory=directories.append,
            should_skip_directory=lambda path: path.name == ".venv",
        )

        self.assertEqual([entry.name for entry in files], ["document.txt"])
        self.assertEqual(
            {entry.path for entry in directories},
            {self.root},
        )

    def test_scan_stream_does_not_skip_root_directory(self) -> None:
        """Перевіряє, що правило виключення не застосовується до кореня."""

        (self.root / "document.txt").write_text("document", encoding="utf-8")

        checked_paths = []
        files = []

        self.scanner.scan_stream(
            self.root,
            on_file=files.append,
            should_skip_directory=lambda path: (
                    checked_paths.append(path) or True
            ),
        )

        self.assertEqual(len(files), 1)
        self.assertEqual(checked_paths, [])


if __name__ == "__main__":
    unittest.main()
