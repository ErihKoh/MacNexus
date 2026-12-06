
"""Сторінка пошуку однакових файлів."""

from pathlib import Path

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)
from src.models.duplicate_file_group import DuplicateFileGroup
from src.ui.models.duplicate_table_model import DuplicateTableModel
from src.ui.workers.duplicate_scan_worker import DuplicateScanWorker


class DuplicateFinderPage(QWidget):
    """Інтерфейс пошуку файлів з однаковим вмістом."""

    def __init__(self) -> None:
        super().__init__()

        self._selected_path = Path.home()
        self._table_model = DuplicateTableModel()
        self._worker: DuplicateScanWorker | None = None

        self._setup_ui()
        self._path_input.setText(str(self._selected_path))
        self._scan_button.setEnabled(True)

    def _setup_ui(self) -> None:
        """Створює елементи інтерфейсу."""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 12, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Duplicate Finder")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        description = QLabel(
            "Знаходить файли з однаковим вмістом за допомогою SHA-256."
        )
        description.setObjectName("pageDescription")
        layout.addWidget(description)

        path_layout = QHBoxLayout()

        self._path_input = QLineEdit()
        self._path_input.setPlaceholderText("Виберіть каталог для сканування")
        self._path_input.setReadOnly(True)

        self._browse_button = QPushButton("Вибрати каталог")
        self._browse_button.clicked.connect(self._select_directory)

        path_layout.addWidget(self._path_input, 1)
        path_layout.addWidget(self._browse_button)

        layout.addLayout(path_layout)

        controls_layout = QHBoxLayout()

        self._scan_button = QPushButton("Знайти дублікати")
        self._scan_button.clicked.connect(self._start_scan)
        self._scan_button.setEnabled(False)

        self._cancel_button = QPushButton("Скасувати")
        self._cancel_button.clicked.connect(self._cancel_scan)
        self._cancel_button.setEnabled(False)

        controls_layout.addWidget(self._scan_button)
        controls_layout.addWidget(self._cancel_button)
        controls_layout.addStretch()

        layout.addLayout(controls_layout)

        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 0)
        self._progress_bar.setVisible(False)

        layout.addWidget(self._progress_bar)

        self._summary_label = QLabel("Виберіть каталог для початку пошуку.")
        self._summary_label.setObjectName("pageDescription")
        self._summary_label.setWordWrap(True)

        layout.addWidget(self._summary_label)

        self._table = QTableView()
        self._table.setModel(self._table_model)
        self._table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.horizontalHeader().setStretchLastSection(True)

        layout.addWidget(self._table, 1)

    def _select_directory(self) -> None:
        """Відкриває діалог вибору каталогу."""

        selected_path = QFileDialog.getExistingDirectory(
            self,
            "Виберіть каталог для пошуку дублікатів",
            str(Path.home()),
        )

        if not selected_path:
            return

        self._selected_path = Path(selected_path)
        self._path_input.setText(str(self._selected_path))
        self._scan_button.setEnabled(True)
        self._summary_label.setText("Каталог вибрано. Можна починати пошук.")

    def _start_scan(self) -> None:
        """Запускає пошук дублікатів у фоновому потоці."""

        if self._worker is not None and self._worker.isRunning():
            return

        if self._selected_path is None:
            return

        self._table_model.clear()
        self._summary_label.setText("Пошук однакових файлів...")
        self._progress_bar.setVisible(True)

        self._browse_button.setEnabled(False)
        self._scan_button.setEnabled(False)
        self._cancel_button.setEnabled(True)

        self._worker = DuplicateScanWorker(self._selected_path)

        self._worker.scan_finished.connect(self._scan_finished)
        self._worker.scan_error.connect(self._scan_error)
        self._worker.finished.connect(self._finish_worker)

        self._worker.start()

    def _scan_finished(
        self,
        groups: list[DuplicateFileGroup],
        cancelled: bool,
    ) -> None:
        """Відображає результати пошуку дублікатів."""

        self._table_model.set_groups(groups)

        group_count = len(groups)
        file_count = sum(len(group.files) for group in groups)
        duplicate_size = sum(
            (len(group.files) - 1) * group.size
            for group in groups
        )
        duplicate_count = sum(len(group.files) - 1 for group in groups)

        summary = (
            f"Груп дублікатів: {group_count} | "
            f"Знайдено файлів: {file_count} | "
            f"Зайвих копій: {duplicate_count} | "
            f"Потенційно зайнятий простір: {self._format_size(duplicate_size)}"
        )

        if cancelled:
            self._summary_label.setText(f"Пошук скасовано. {summary}")
        else:
            self._summary_label.setText(f"Пошук завершено. {summary}")

    def _scan_error(self, message: str) -> None:
        """Відображає помилку пошуку."""

        self._summary_label.setText(f"Помилка сканування: {message}")

    def _cancel_scan(self) -> None:
        """Надсилає запит на скасування пошуку."""

        if self._worker is not None:
            self._worker.cancel()
            self._cancel_button.setEnabled(False)
            self._summary_label.setText("Скасування пошуку...")

    def _finish_worker(self) -> None:
        """Відновлює інтерфейс після завершення потоку."""

        self._progress_bar.setVisible(False)

        self._browse_button.setEnabled(True)
        self._scan_button.setEnabled(self._selected_path is not None)
        self._cancel_button.setEnabled(False)

        self._worker = None

    @staticmethod
    def _format_size(size: int) -> str:
        """Форматує розмір у зручні одиниці."""

        value = float(size)

        for unit in ("B", "KB", "MB", "GB", "TB"):
            if value < 1024 or unit == "TB":
                return f"{value:.1f} {unit}"

            value /= 1024

        return f"{value:.1f} TB"

    def stop_scan(self) -> None:
        """Зупиняє сканування та очікує завершення потоку."""

        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Завершує фоновий потік перед закриттям сторінки."""

        self.stop_scan()
        super().closeEvent(event)
