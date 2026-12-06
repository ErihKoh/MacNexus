
"""Модель таблиці результатів пошуку дублікатів."""

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from src.models.duplicate_file_group import DuplicateFileGroup
from src.models.file_entry import FileEntry

_INVALID_INDEX = QModelIndex()


class DuplicateTableModel(QAbstractTableModel):
    """Відображає файли, згруповані за однаковим вмістом."""

    HEADERS = ("Назва", "Розмір", "SHA-256", "Шлях")

    def __init__(self) -> None:
        super().__init__()
        self._rows: list[tuple[FileEntry, int, str]] = []

    def rowCount(self, parent: QModelIndex = _INVALID_INDEX) -> int:
        """Повертає кількість рядків."""

        if parent.isValid():
            return 0

        return len(self._rows)

    def columnCount(self, parent: QModelIndex = _INVALID_INDEX) -> int:
        """Повертає кількість стовпців."""

        if parent.isValid():
            return 0

        return len(self.HEADERS)

    def data(
        self,
        index: QModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> str | int | None:
        """Повертає значення комірки."""

        if not index.isValid():
            return None

        if not (0 <= index.row() < len(self._rows)):
            return None

        if not (0 <= index.column() < len(self.HEADERS)):
            return None

        entry, size, file_hash = self._rows[index.row()]

        if role == Qt.ItemDataRole.DisplayRole:
            if index.column() == 0:
                return entry.name
            if index.column() == 1:
                return self._format_size(size)
            if index.column() == 2:
                return file_hash
            if index.column() == 3:
                return str(entry.path)

        if role == Qt.ItemDataRole.TextAlignmentRole and index.column() == 1:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> str | None:
        """Повертає назви стовпців."""

        if (
            orientation == Qt.Orientation.Horizontal
            and role == Qt.ItemDataRole.DisplayRole
            and 0 <= section < len(self.HEADERS)
        ):
            return self.HEADERS[section]

        return None

    def set_groups(self, groups: list[DuplicateFileGroup]) -> None:
        """Замінює результати таблиці групами дублікатів."""

        rows = [
            (entry, group.size, group.sha256)
            for group in groups
            for entry in group.files
        ]

        self.beginResetModel()
        self._rows = rows
        self.endResetModel()

    def file_at(self, row: int) -> FileEntry | None:
        """Повертає файл за індексом рядка."""

        if 0 <= row < len(self._rows):
            return self._rows[row][0]

        return None

    def clear(self) -> None:
        """Очищає результати таблиці."""

        if not self._rows:
            return

        self.beginResetModel()
        self._rows.clear()
        self.endResetModel()

    @staticmethod
    def _format_size(size: int) -> str:
        """Форматує розмір файла."""

        value = float(size)

        for unit in ("B", "KB", "MB", "GB", "TB"):
            if value < 1024 or unit == "TB":
                return f"{value:.1f} {unit}"

            value /= 1024

        return f"{value:.1f} TB"
