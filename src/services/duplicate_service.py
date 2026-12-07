
"""Сервіс пошуку однакових файлів."""

import hashlib
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from time import perf_counter
from typing import Protocol

from src.models.duplicate_file_group import DuplicateFileGroup
from src.models.file_entry import FileEntry
from src.services.duplicate_exclusion_policy import DuplicateExclusionPolicy
from src.services.file_scanner import FileScanner


class HashState(Protocol):
    """Описує операції, необхідні для продовження SHA-256."""

    def update(self, data: bytes) -> None:
        ...

    def copy(self) -> "HashState":
        ...

    def hexdigest(self) -> str:
        ...


class DuplicateService:
    """Знаходить файли з однаковим вмістом."""

    CHUNK_SIZE = 1024 * 1024
    SAMPLE_SIZE = 64 * 1024

    def __init__(self) -> None:
        self._scanner = FileScanner()
        self._exclusion_policy = DuplicateExclusionPolicy()

    def _calculate_partial_hash(
        self,
        entry: FileEntry,
        should_cancel: Callable[[], bool] | None = None,
    ) -> tuple[str, HashState, int] | None:
        """Обчислює хеш початку файла та зберігає стан SHA-256."""
        hasher = hashlib.sha256()

        try:
            initial_stat = entry.path.stat()

            if initial_stat.st_size != entry.size:
                return None

            with entry.path.open("rb") as file:
                if should_cancel is not None and should_cancel():
                    return None

                first_chunk = file.read(self.SAMPLE_SIZE)
                hasher.update(first_chunk)

            final_stat = entry.path.stat()

            if (
                final_stat.st_size != initial_stat.st_size
                or final_stat.st_mtime_ns != initial_stat.st_mtime_ns
            ):
                return None

        except OSError:
            return None

        return (
            hasher.hexdigest(),
            hasher.copy(),
            initial_stat.st_mtime_ns,
        )

    def scan(
        self,
        path: str | Path,
        should_cancel: Callable[[], bool] | None = None,
    ) -> list[DuplicateFileGroup]:
        """Сканує каталог і повертає групи однакових файлів."""
        files_by_size: dict[int, list[FileEntry]] = defaultdict(list)

        scan_started = perf_counter()

        file_count, total_size = self._scanner.scan_stream(
            path,
            should_cancel=should_cancel,
            on_file=lambda entry: files_by_size[entry.size].append(entry),
            should_skip_directory=self._exclusion_policy.should_skip,
        )

        scan_duration = perf_counter() - scan_started

        if should_cancel is not None and should_cancel():
            return []

        candidate_count = sum(
            len(entries)
            for entries in files_by_size.values()
            if len(entries) >= 2
        )

        groups: list[DuplicateFileGroup] = []

        partial_started = perf_counter()

        partial_candidate_count = 0
        partial_filtered_count = 0
        full_hash_count = 0

        for size, entries in files_by_size.items():
            if len(entries) < 2:
                continue

            files_by_partial_hash: dict[
                str,
                list[tuple[FileEntry, HashState, int]],
            ] = defaultdict(list)

            for entry in entries:
                if should_cancel is not None and should_cancel():
                    return []

                partial_result = self._calculate_partial_hash(
                    entry,
                    should_cancel,
                )

                if partial_result is None:
                    if should_cancel is not None and should_cancel():
                        return []

                    continue

                partial_hash, hash_state, initial_mtime_ns = partial_result

                files_by_partial_hash[partial_hash].append(
                    (entry, hash_state, initial_mtime_ns)
                )

                partial_candidate_count += 1

            for partial_entries in files_by_partial_hash.values():
                if len(partial_entries) < 2:
                    partial_filtered_count += len(partial_entries)
                    continue

                files_by_hash: dict[str, list[FileEntry]] = defaultdict(list)

                for entry, hash_state, initial_mtime_ns in partial_entries:
                    if should_cancel is not None and should_cancel():
                        return []

                    file_hash = self._calculate_hash(
                        entry,
                        hash_state,
                        initial_mtime_ns,
                        should_cancel,
                    )

                    if file_hash is None:
                        if should_cancel is not None and should_cancel():
                            return []

                        continue

                    full_hash_count += 1
                    files_by_hash[file_hash].append(entry)

                for file_hash, duplicates in files_by_hash.items():
                    if len(duplicates) >= 2:
                        groups.append(
                            DuplicateFileGroup(
                                files=tuple(duplicates),
                                size=size,
                                sha256=file_hash,
                            )
                        )

        partial_duration = perf_counter() - partial_started
        total_duration = perf_counter() - scan_started

        print(
            f"Duplicate Finder: "
            f"файлів {file_count} | "
            f"обсяг {total_size / (1024 ** 3):.2f} GB | "
            f"кандидатів {candidate_count} | "
            f"після часткової перевірки {partial_candidate_count} | "
            f"відсіяно {partial_filtered_count} | "
            f"повний SHA-256 {full_hash_count} | "
            f"індексація {scan_duration:.2f} с | "
            f"перевірка та хешування {partial_duration:.2f} с | "
            f"загалом {total_duration:.2f} с"
        )

        return sorted(groups, key=lambda group: group.size, reverse=True)

    def _calculate_hash(
        self,
        entry: FileEntry,
        hash_state: HashState,
        initial_mtime_ns: int,
        should_cancel: Callable[[], bool] | None = None,
    ) -> str | None:
        """Продовжує SHA-256 файла зі збереженого стану."""
        hasher = hash_state.copy()

        try:
            initial_stat = entry.path.stat()

            if (
                initial_stat.st_size != entry.size
                or initial_stat.st_mtime_ns != initial_mtime_ns
            ):
                return None

            with entry.path.open("rb") as file:
                file.seek(self.SAMPLE_SIZE)

                while True:
                    if should_cancel is not None and should_cancel():
                        return None

                    chunk = file.read(self.CHUNK_SIZE)

                    if not chunk:
                        break

                    hasher.update(chunk)

            final_stat = entry.path.stat()

            if (
                final_stat.st_size != initial_stat.st_size
                or final_stat.st_mtime_ns != initial_stat.st_mtime_ns
            ):
                return None

        except OSError:
            return None

        return hasher.hexdigest()
