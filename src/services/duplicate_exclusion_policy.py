"""Правила виключення каталогів під час пошуку дублікатів."""

from collections.abc import Iterable
from pathlib import Path


class DuplicateExclusionPolicy:
    """Визначає каталоги, які не потрібно сканувати Duplicate Finder."""

    DEFAULT_EXCLUDED_DIRECTORY_NAMES = frozenset(
        {
            ".git",
            ".venv",
            "venv",
            "node_modules",
            "__pycache__",
            ".Spotlight-V100",
            ".Trashes",
            ".fseventsd",
            ".DocumentRevisions-V100",
        }
    )

    def __init__(
        self,
        home_path: str | Path | None = None,
        additional_directory_names: Iterable[str] | None = None,
        additional_paths: Iterable[str | Path] | None = None,
    ) -> None:
        """
        Ініціалізує політику виключень.

        Args:
            home_path: домашній каталог користувача.
            additional_directory_names: додаткові назви каталогів для виключення.
            additional_paths: додаткові шляхи для виключення.
        """
        self._home_path = self._normalize_path(home_path or Path.home())

        self._excluded_directory_names = set(self.DEFAULT_EXCLUDED_DIRECTORY_NAMES)
        if additional_directory_names is not None:
            self._excluded_directory_names.update(additional_directory_names)

        self._excluded_paths = self._build_default_excluded_paths()

        if additional_paths is not None:
            self._excluded_paths.update(
                self._normalize_path(path) for path in additional_paths
            )

    @staticmethod
    def _normalize_path(path: str | Path) -> Path:
        """Перетворює шлях на абсолютний нормалізований шлях."""
        return Path(path).expanduser().absolute()

    def _build_default_excluded_paths(self) -> set[Path]:
        """Формує список відомих системних і кешових каталогів."""
        return {
            self._home_path / "Library" / "Caches",
            Path("/Library/Caches"),
            Path("/System/Library/Caches"),
            Path("/private/var/folders"),
            Path("/private/var/tmp"),
            Path("/private/tmp"),
            Path("/var/folders"),
            Path("/var/tmp"),
        }

    def should_skip(self, path: str | Path) -> bool:
        """
        Перевіряє, чи потрібно пропустити каталог.

        Перевіряється назва каталогу та його розташування
        відносно відомих системних і кешових шляхів.
        """
        candidate = self._normalize_path(path)

        if candidate.name in self._excluded_directory_names:
            return True

        return any(
            candidate == excluded_path or candidate.is_relative_to(excluded_path)
            for excluded_path in self._excluded_paths
        )