"""Тести політики виключення каталогів Duplicate Finder."""

import tempfile
import unittest
from pathlib import Path

from src.services.duplicate_exclusion_policy import DuplicateExclusionPolicy


class TestDuplicateExclusionPolicy(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(dir=Path.home())
        self.root = Path(self.temp_dir.name)
        self.home = self.root / "home"
        self.home.mkdir()

        self.policy = DuplicateExclusionPolicy(home_path=self.home)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_skips_default_development_directories(self):
        directory_names = (
            ".git",
            ".venv",
            "venv",
            "node_modules",
            "__pycache__",
        )

        for name in directory_names:
            with self.subTest(name=name):
                self.assertTrue(self.policy.should_skip(self.root / name))

    def test_does_not_skip_regular_project_directories(self):
        directory_names = (
            "Library",
            "Caches",
            "System",
            "Documents",
            "Projects",
        )

        for name in directory_names:
            with self.subTest(name=name):
                self.assertFalse(self.policy.should_skip(self.root / name))

    def test_skips_user_cache_directory(self):
        cache_path = self.home / "Library" / "Caches"
        nested_path = cache_path / "com.example.app"

        self.assertTrue(self.policy.should_skip(cache_path))
        self.assertTrue(self.policy.should_skip(nested_path))

    def test_does_not_skip_other_user_library_directories(self):
        paths = (
            self.home / "Library",
            self.home / "Library" / "Application Support",
            self.home / "Library" / "Preferences",
        )

        for path in paths:
            with self.subTest(path=path):
                self.assertFalse(self.policy.should_skip(path))

    def test_skips_system_cache_paths(self):
        policy = DuplicateExclusionPolicy(home_path=self.home)

        paths = (
            Path("/Library/Caches"),
            Path("/Library/Caches/com.example"),
            Path("/System/Library/Caches"),
            Path("/private/var/folders"),
            Path("/private/var/folders/example"),
            Path("/private/var/tmp"),
        )

        for path in paths:
            with self.subTest(path=path):
                self.assertTrue(policy.should_skip(path))

    def test_skips_additional_directory_names(self):
        policy = DuplicateExclusionPolicy(
            home_path=self.home,
            additional_directory_names={"build", "dist"},
        )

        self.assertTrue(policy.should_skip(self.root / "build"))
        self.assertTrue(policy.should_skip(self.root / "dist"))
        self.assertFalse(policy.should_skip(self.root / "output"))

    def test_skips_additional_paths_and_their_children(self):
        excluded_path = self.root / "projects" / "private"
        nested_path = excluded_path / "data"

        policy = DuplicateExclusionPolicy(
            home_path=self.home,
            additional_paths={excluded_path},
        )

        self.assertTrue(policy.should_skip(excluded_path))
        self.assertTrue(policy.should_skip(nested_path))
        self.assertFalse(policy.should_skip(self.root / "projects" / "public"))

    def test_does_not_skip_parent_of_excluded_path(self):
        excluded_path = self.home / "Library" / "Caches"
        parent_path = self.home / "Library"

        self.assertFalse(self.policy.should_skip(parent_path))
        self.assertTrue(self.policy.should_skip(excluded_path))


if __name__ == "__main__":
    unittest.main()