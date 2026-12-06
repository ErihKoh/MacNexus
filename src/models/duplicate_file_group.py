"""Модель групи однакових файлів."""

from dataclasses import dataclass

from src.models.file_entry import FileEntry


@dataclass(frozen=True)
class DuplicateFileGroup:
    """Містить файли з однаковим вмістом."""

    files: tuple[FileEntry, ...]
    size: int
    sha256: str