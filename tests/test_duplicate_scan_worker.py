
"""Тести фонового потоку пошуку дублікатів."""

import tempfile
import time
import unittest
from pathlib import Path

from PySide6.QtCore import QCoreApplication
from PySide6.QtTest import QSignalSpy
from src.ui.workers.duplicate_scan_worker import DuplicateScanWorker


class TestDuplicateScanWorker(unittest.TestCase):
    """Перевіряє роботу DuplicateScanWorker."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _run_worker(self, worker: DuplicateScanWorker) -> None:
        """Запускає потік і очікує його завершення."""

        finished_spy = QSignalSpy(worker.finished)

        worker.start()

        deadline = time.monotonic() + 5

        while finished_spy.count() == 0 and time.monotonic() < deadline:
            finished_spy.wait(100)

        if not worker.wait(1000):
            worker.cancel()
            worker.wait(5000)

        self.assertEqual(finished_spy.count(), 1)
        self.assertFalse(worker.isRunning())

    def test_worker_finds_duplicates(self) -> None:
        """Перевіряє пошук однакових файлів."""

        content = b"duplicate content"

        (self.root / "first.txt").write_bytes(content)
        (self.root / "second.txt").write_bytes(content)

        worker = DuplicateScanWorker(self.root)

        finished_spy = QSignalSpy(worker.scan_finished)
        error_spy = QSignalSpy(worker.scan_error)

        self._run_worker(worker)

        self.assertEqual(error_spy.count(), 0)
        self.assertEqual(finished_spy.count(), 1)

        groups, cancelled = finished_spy.at(0)

        self.assertFalse(cancelled)
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0].files), 2)

    def test_worker_reports_invalid_path(self) -> None:
        """Перевіряє передавання помилки."""

        worker = DuplicateScanWorker(self.root / "missing")

        error_spy = QSignalSpy(worker.scan_error)

        self._run_worker(worker)

        self.assertEqual(error_spy.count(), 1)
        self.assertIn("Каталог не знайдено", error_spy.at(0)[0])

    def test_worker_reports_cancellation(self) -> None:
        """Перевіряє скасування до початку сканування."""

        content = b"duplicate content"

        (self.root / "first.txt").write_bytes(content)
        (self.root / "second.txt").write_bytes(content)

        worker = DuplicateScanWorker(self.root)

        finished_spy = QSignalSpy(worker.scan_finished)

        worker.cancel()
        self._run_worker(worker)

        self.assertEqual(finished_spy.count(), 1)

        groups, cancelled = finished_spy.at(0)

        self.assertTrue(cancelled)
        self.assertEqual(groups, [])

    @classmethod
    def tearDownClass(cls) -> None:
        cls.app = None


if __name__ == "__main__":
    unittest.main()
