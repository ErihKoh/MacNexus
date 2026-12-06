
"""Фоновий потік пошуку дублікатів."""

from pathlib import Path
from threading import Event

from PySide6.QtCore import QThread, Signal
from src.services.duplicate_service import DuplicateService


class DuplicateScanWorker(QThread):
    """Виконує пошук дублікатів у фоновому потоці."""

    scan_finished = Signal(list, bool)
    scan_error = Signal(str)

    def __init__(self, path: str | Path) -> None:
        super().__init__()

        self._path = Path(path)
        self._service = DuplicateService()
        self._cancel_event = Event()

    def run(self) -> None:
        """Запускає пошук дублікатів."""

        try:
            groups = self._service.scan(
                self._path,
                should_cancel=self._cancel_event.is_set,
            )

            self.scan_finished.emit(groups, self._cancel_event.is_set())

        except (OSError, ValueError) as error:
            self.scan_error.emit(str(error))

    def cancel(self) -> None:
        """Надсилає запит на скасування сканування."""

        self._cancel_event.set()
