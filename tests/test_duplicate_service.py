
"""Тести сервісу пошуку дублікатів."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src.services.duplicate_service import DuplicateService


class TestDuplicateService(unittest.TestCase):
    """Перевіряє DuplicateService."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.service = DuplicateService()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_scan_finds_two_identical_files(self) -> None:
        content = b"identical content"

        (self.root / "first.txt").write_bytes(content)
        (self.root / "second.txt").write_bytes(content)

        results = self.service.scan(self.root)

        self.assertEqual(len(results), 1)
        self.assertEqual(len(results[0].files), 2)
        self.assertEqual(results[0].size, len(content))
        self.assertEqual(results[0].sha256, hashlib.sha256(content).hexdigest())

    def test_scan_groups_more_than_two_identical_files(self) -> None:
        content = b"same content"

        for name in ("first.txt", "second.txt", "third.txt"):
            (self.root / name).write_bytes(content)

        results = self.service.scan(self.root)

        self.assertEqual(len(results), 1)
        self.assertEqual(len(results[0].files), 3)

    def test_scan_ignores_files_with_same_size_but_different_content(self) -> None:
        (self.root / "first.txt").write_bytes(b"AAAA")
        (self.root / "second.txt").write_bytes(b"BBBB")

        results = self.service.scan(self.root)

        self.assertEqual(results, [])

    def test_scan_ignores_files_with_different_sizes(self) -> None:
        (self.root / "first.txt").write_bytes(b"AAAA")
        (self.root / "second.txt").write_bytes(b"AAAAAA")

        results = self.service.scan(self.root)

        self.assertEqual(results, [])

    def test_scan_finds_multiple_groups_sorted_by_size(self) -> None:
        small_content = b"small"
        large_content = b"large content"

        (self.root / "small_first.txt").write_bytes(small_content)
        (self.root / "small_second.txt").write_bytes(small_content)

        (self.root / "large_first.txt").write_bytes(large_content)
        (self.root / "large_second.txt").write_bytes(large_content)

        results = self.service.scan(self.root)

        self.assertEqual(len(results), 2)
        self.assertEqual(
            [group.size for group in results],
            [len(large_content), len(small_content)],
        )

    def test_scan_returns_empty_list_when_no_duplicates_exist(self) -> None:
        (self.root / "first.txt").write_bytes(b"first")
        (self.root / "second.txt").write_bytes(b"second")

        results = self.service.scan(self.root)

        self.assertEqual(results, [])

    def test_scan_returns_empty_list_for_empty_directory(self) -> None:
        results = self.service.scan(self.root)

        self.assertEqual(results, [])

    def test_scan_supports_cancellation(self) -> None:
        content = b"duplicate"
        (self.root / "first.txt").write_bytes(content)
        (self.root / "second.txt").write_bytes(content)

        results = self.service.scan(
            self.root,
            should_cancel=lambda: True,
        )

        self.assertEqual(results, [])

    def test_scan_skips_file_when_reading_fails(self) -> None:
        content = b"duplicate"
        (self.root / "first.txt").write_bytes(content)
        (self.root / "second.txt").write_bytes(content)

        with patch.object(Path, "open", side_effect=PermissionError):
            results = self.service.scan(self.root)

        self.assertEqual(results, [])

    def test_calculate_hash_rejects_file_when_size_changes(self) -> None:
        """Перевіряє відхилення файла зі зміненим розміром."""

        content = b"original content"
        file_path = self.root / "file.txt"
        file_path.write_bytes(content)

        entry = self.service._scanner.scan(file_path.parent)[0]
        partial_result = self.service._calculate_partial_hash(entry)

        self.assertIsNotNone(partial_result)
        _, hash_state, initial_mtime_ns = partial_result

        changed_stat = SimpleNamespace(
            st_size=len(content) + 10,
            st_mtime_ns=initial_mtime_ns,
        )

        with patch.object(Path, "stat", return_value=changed_stat):
            result = self.service._calculate_hash(
                entry,
                hash_state,
                initial_mtime_ns,
            )

        self.assertIsNone(result)

    def test_calculate_hash_rejects_file_when_modified_time_changes(self) -> None:
        """Перевіряє відхилення файла зі зміненим часом модифікації."""

        content = b"original content"
        file_path = self.root / "file.txt"
        file_path.write_bytes(content)

        entry = self.service._scanner.scan(file_path.parent)[0]
        partial_result = self.service._calculate_partial_hash(entry)

        self.assertIsNotNone(partial_result)
        _, hash_state, initial_mtime_ns = partial_result

        initial_stat = SimpleNamespace(
            st_size=len(content),
            st_mtime_ns=initial_mtime_ns,
        )
        changed_stat = SimpleNamespace(
            st_size=len(content),
            st_mtime_ns=initial_mtime_ns + 1_000_000,
        )

        with patch.object(
            Path,
            "stat",
            side_effect=[initial_stat, changed_stat],
        ):
            result = self.service._calculate_hash(
                entry,
                hash_state,
                initial_mtime_ns,
            )

        self.assertIsNone(result)

    def test_calculate_hash_supports_cancellation_between_chunks(self) -> None:
        """Перевіряє скасування хешування між блоками файла."""

        file_path = self.root / "large.bin"
        file_path.write_bytes(b"A" * (self.service.CHUNK_SIZE * 2))

        entry = self.service._scanner.scan(file_path.parent)[0]
        partial_result = self.service._calculate_partial_hash(entry)

        self.assertIsNotNone(partial_result)
        _, hash_state, initial_mtime_ns = partial_result

        should_cancel = Mock(side_effect=[False, True])

        result = self.service._calculate_hash(
            entry,
            hash_state,
            initial_mtime_ns,
            should_cancel=should_cancel,
        )

        self.assertIsNone(result)
        self.assertEqual(should_cancel.call_count, 2)

    def test_calculate_partial_hash_returns_hash_state(self) -> None:
        """Перевіряє повернення часткового хешу та проміжного стану."""

        content = b"identical content"
        file_path = self.root / "file.txt"
        file_path.write_bytes(content)

        entry = self.service._scanner.scan(file_path.parent)[0]

        result = self.service._calculate_partial_hash(entry)

        self.assertIsNotNone(result)

        partial_hash, hash_state, initial_mtime_ns = result

        expected_hash = hashlib.sha256(content).hexdigest()

        self.assertEqual(len(partial_hash), 64)
        self.assertEqual(partial_hash, expected_hash)
        self.assertEqual(hash_state.hexdigest(), expected_hash)
        self.assertIsInstance(initial_mtime_ns, int)

    def test_calculate_partial_hash_differs_for_different_content(self) -> None:
        """Перевіряє різні часткові хеші файлів з різним вмістом."""

        first_path = self.root / "first.bin"
        second_path = self.root / "second.bin"

        first_path.write_bytes(b"A" * 200_000)
        second_path.write_bytes(b"B" * 200_000)

        entries = self.service._scanner.scan(first_path.parent)

        first_entry = next(entry for entry in entries if entry.path == first_path)
        second_entry = next(entry for entry in entries if entry.path == second_path)

        first_result = self.service._calculate_partial_hash(first_entry)
        second_result = self.service._calculate_partial_hash(second_entry)

        self.assertIsNotNone(first_result)
        self.assertIsNotNone(second_result)
        self.assertNotEqual(first_result[0], second_result[0])

    def test_calculate_partial_hash_rejects_file_when_modified(self) -> None:
        """Перевіряє відхилення файла зі зміненим часом модифікації."""

        content = b"A" * 200_000
        file_path = self.root / "file.bin"
        file_path.write_bytes(content)

        entry = self.service._scanner.scan(file_path.parent)[0]

        initial_stat = SimpleNamespace(
            st_size=len(content),
            st_mtime_ns=1000,
        )
        changed_stat = SimpleNamespace(
            st_size=len(content),
            st_mtime_ns=2000,
        )

        with patch.object(
            Path,
            "stat",
            side_effect=[initial_stat, changed_stat],
        ):
            result = self.service._calculate_partial_hash(entry)

        self.assertIsNone(result)

    def test_calculate_partial_hash_supports_cancellation(self) -> None:
        """Перевіряє скасування часткового хешування."""

        file_path = self.root / "large.bin"
        file_path.write_bytes(b"A" * 200_000)

        entry = self.service._scanner.scan(file_path.parent)[0]

        result = self.service._calculate_partial_hash(
            entry,
            should_cancel=lambda: True,
        )

        self.assertIsNone(result)

    def test_calculate_hash_continues_from_partial_state(self) -> None:
        """Перевіряє правильність продовження SHA-256 після перших 64 КБ."""

        content = (
            b"A" * self.service.SAMPLE_SIZE
            + b"B" * (self.service.CHUNK_SIZE * 2)
        )

        file_path = self.root / "large.bin"
        file_path.write_bytes(content)

        entry = self.service._scanner.scan(file_path.parent)[0]
        partial_result = self.service._calculate_partial_hash(entry)

        self.assertIsNotNone(partial_result)

        _, hash_state, initial_mtime_ns = partial_result

        result = self.service._calculate_hash(
            entry,
            hash_state,
            initial_mtime_ns,
        )

        expected_hash = hashlib.sha256(content).hexdigest()

        self.assertEqual(result, expected_hash)

    def test_calculate_hash_handles_file_smaller_than_sample(self) -> None:
        """Перевіряє повне хешування файла меншого за розмір зразка."""

        content = b"small file content"
        file_path = self.root / "small.txt"
        file_path.write_bytes(content)

        entry = self.service._scanner.scan(file_path.parent)[0]
        partial_result = self.service._calculate_partial_hash(entry)

        self.assertIsNotNone(partial_result)

        _, hash_state, initial_mtime_ns = partial_result

        result = self.service._calculate_hash(
            entry,
            hash_state,
            initial_mtime_ns,
        )

        self.assertEqual(result, hashlib.sha256(content).hexdigest())

    def test_scan_skips_excluded_directories(self) -> None:
        excluded_dir = self.root / ".venv"
        excluded_dir.mkdir()

        included_file = self.root / "document.txt"
        excluded_file = excluded_dir / "document.txt"

        content = b"identical content"
        included_file.write_bytes(content)
        excluded_file.write_bytes(content)

        groups = self.service.scan(self.root)

        self.assertEqual(groups, [])


if __name__ == "__main__":
    unittest.main()
