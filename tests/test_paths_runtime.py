import importlib
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class TestRuntimePaths(unittest.TestCase):
    def _reload_paths(self):
        import src.utils.paths as paths

        return importlib.reload(paths)

    def test_frozen_runtime_uses_local_appdata_base_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe_dir = Path(tmp) / "dist"
            exe_dir.mkdir(parents=True, exist_ok=True)
            exe_path = exe_dir / "naverland.exe"
            exe_path.write_text("", encoding="utf-8")
            appdata_root = Path(tmp) / "LocalAppData"
            appdata_root.mkdir(parents=True, exist_ok=True)

            with (
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "executable", str(exe_path)),
                patch.dict(
                    os.environ, {"LOCALAPPDATA": str(appdata_root)}, clear=False
                ),
            ):
                paths = self._reload_paths()
                self.assertEqual(
                    paths.BASE_DIR,
                    appdata_root / "NaverlandScrapperProPlus",
                )
                self.assertEqual(paths.DATA_DIR, paths.BASE_DIR / "data")
                self.assertEqual(paths.LOG_DIR, paths.BASE_DIR / "logs")

            self._reload_paths()

    def test_ensure_directories_migrates_valid_legacy_frozen_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe_dir = Path(tmp) / "dist"
            legacy_data_dir = exe_dir / "data"
            legacy_data_dir.mkdir(parents=True, exist_ok=True)
            exe_path = exe_dir / "naverland.exe"
            exe_path.write_text("", encoding="utf-8")
            appdata_root = Path(tmp) / "LocalAppData"
            appdata_root.mkdir(parents=True, exist_ok=True)

            legacy_db = legacy_data_dir / "complexes.db"
            conn = sqlite3.connect(str(legacy_db))
            try:
                conn.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, name TEXT)")
                conn.execute("INSERT INTO sample (name) VALUES ('legacy')")
                conn.commit()
            finally:
                conn.close()

            with (
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "executable", str(exe_path)),
                patch.dict(
                    os.environ, {"LOCALAPPDATA": str(appdata_root)}, clear=False
                ),
            ):
                paths = self._reload_paths()
                paths.ensure_directories()

                migrated_db = paths.DATA_DIR / "complexes.db"
                self.assertTrue(migrated_db.exists())
                check_conn = sqlite3.connect(str(migrated_db))
                try:
                    row = check_conn.execute("SELECT name FROM sample").fetchone()
                finally:
                    check_conn.close()
                self.assertEqual(row[0], "legacy")

            self._reload_paths()

    def test_frozen_runtime_uses_xdg_data_home_on_linux(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe_dir = Path(tmp) / "dist"
            exe_dir.mkdir(parents=True, exist_ok=True)
            exe_path = exe_dir / "naverland"
            exe_path.write_text("", encoding="utf-8")
            xdg_root = Path(tmp) / "xdg-data"
            xdg_root.mkdir(parents=True, exist_ok=True)

            with (
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "executable", str(exe_path)),
                patch.object(sys, "platform", "linux"),
                patch.dict(os.environ, {"XDG_DATA_HOME": str(xdg_root)}, clear=False),
            ):
                paths = self._reload_paths()
                self.assertEqual(
                    paths.BASE_DIR,
                    xdg_root / "NaverlandScrapperProPlus",
                )

            self._reload_paths()

    def test_configure_paths_overrides_base_dir_for_sandbox(self):
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = Path(tmp) / "sandbox-root"
            sandbox.mkdir(parents=True, exist_ok=True)
            paths = self._reload_paths()
            try:
                configured = paths.configure_paths(sandbox)
                self.assertEqual(configured, sandbox)
                self.assertEqual(paths.BASE_DIR, sandbox)
                self.assertEqual(paths.DATA_DIR, sandbox / "data")
                self.assertEqual(
                    paths.SETTINGS_PATH, sandbox / "data" / "settings.json"
                )
            finally:
                paths.reset_configured_paths()
            self._reload_paths()

    def test_apply_runtime_path_overrides_from_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = Path(tmp) / "env-root"
            paths = self._reload_paths()
            try:
                with patch.dict(
                    os.environ, {"NAVERLAND_DATA_DIR": str(sandbox)}, clear=False
                ):
                    configured = paths.apply_runtime_path_overrides_from_env()
                    self.assertEqual(configured, sandbox)
                    self.assertEqual(paths.BASE_DIR, sandbox)
                    self.assertEqual(paths.get_data_dir(), sandbox / "data")
            finally:
                os.environ.pop("NAVERLAND_DATA_DIR", None)
                paths.reset_configured_paths()
            self._reload_paths()

    def test_bootstrap_runtime_paths_uses_env_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = Path(tmp) / "bootstrap-env"
            paths = self._reload_paths()
            try:
                with patch.dict(
                    os.environ, {"NAVERLAND_DATA_DIR": str(sandbox)}, clear=False
                ):
                    base = paths.bootstrap_runtime_paths()
                    self.assertEqual(base, sandbox)
                    self.assertTrue(paths.get_settings_path().parent.exists())
            finally:
                os.environ.pop("NAVERLAND_DATA_DIR", None)
                paths.reset_configured_paths()
            self._reload_paths()

    def test_path_getters_refresh_after_configure_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = Path(tmp) / "getter-refresh"
            sandbox.mkdir(parents=True, exist_ok=True)
            paths = self._reload_paths()
            try:
                paths.configure_paths(sandbox)
                self.assertEqual(paths.get_db_path(), sandbox / "data" / "complexes.db")
                self.assertEqual(paths.SETTINGS_PATH, paths.get_settings_path())
            finally:
                paths.reset_configured_paths()
            self._reload_paths()

    def test_configure_paths_creates_missing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = Path(tmp) / "brand-new-root"
            self.assertFalse(sandbox.exists())
            paths = self._reload_paths()
            try:
                configured = paths.configure_paths(sandbox)
                self.assertTrue(sandbox.is_dir())
                self.assertTrue(configured.is_absolute())
            finally:
                paths.reset_configured_paths()
            self._reload_paths()

    def test_configure_paths_rejects_file_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "not-a-dir"
            marker.write_text("x", encoding="utf-8")
            paths = self._reload_paths()
            try:
                with self.assertRaises(ValueError):
                    paths.configure_paths(marker)
            finally:
                paths.reset_configured_paths()
            self._reload_paths()

    def test_check_directory_writable(self):
        from src.utils.preflight import check_directory_writable

        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(check_directory_writable(Path(tmp)))
            marker = Path(tmp) / "not-a-dir"
            marker.write_text("x", encoding="utf-8")
            self.assertIsNotNone(check_directory_writable(marker))

    def test_cleanup_stale_temp_files(self):
        import time as time_module

        paths = self._reload_paths()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                sandbox = Path(tmp) / "cleanup-root"
                paths.configure_paths(sandbox)
                data_dir = paths.get_data_dir()
                data_dir.mkdir(parents=True, exist_ok=True)
                old_tmp = data_dir / ".export-abc123.tmp"
                old_tmp.write_text("x", encoding="utf-8")
                fresh_tmp = data_dir / ".export-fresh.tmp"
                fresh_tmp.write_text("x", encoding="utf-8")
                keeper = data_dir / "settings.json"
                keeper.write_text("{}", encoding="utf-8")
                old_normal = data_dir / "notes.txt"
                old_normal.write_text("x", encoding="utf-8")
                ancient = time_module.time() - 7200
                os.utime(old_tmp, (ancient, ancient))
                os.utime(old_normal, (ancient, ancient))
                cleaned = paths.cleanup_stale_temp_files(max_age_seconds=3600)
                self.assertEqual(cleaned, 1)
                self.assertFalse(old_tmp.exists())
                self.assertTrue(fresh_tmp.exists())
                self.assertTrue(keeper.exists())
                self.assertTrue(old_normal.exists())
        finally:
            paths.reset_configured_paths()
        self._reload_paths()
