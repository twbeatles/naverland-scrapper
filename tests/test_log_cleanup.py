"""PERF-002: 로그 디렉터리 프로브 파일 정리 회귀 테스트."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from src.utils.logger import cleanup_old_logs


class TestLogCleanup(unittest.TestCase):
    def _touch(self, path: Path, age_days: float):
        path.write_text("{}", encoding="utf-8")
        aged = time.time() - age_days * 86400
        os.utime(path, (aged, aged))

    def test_cleanup_removes_stale_probe_files_but_keeps_others(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("src.utils.paths.LOG_DIR", root):
                old_smoke = root / "live-smoke-2020-01-01.json"
                self._touch(old_smoke, 31)
                old_perf = root / "perf_20200101_000000.json"
                self._touch(old_perf, 31)
                fresh_smoke = root / "live-smoke-fresh.json"
                self._touch(fresh_smoke, 0)
                keeper = root / "keepme.json"
                self._touch(keeper, 31)
                old_log = root / "crawler_20200101.log"
                self._touch(old_log, 31)

                cleanup_old_logs(days=30)

                self.assertFalse(old_smoke.exists())
                self.assertFalse(old_perf.exists())
                self.assertFalse(old_log.exists())
                self.assertTrue(fresh_smoke.exists())
                self.assertTrue(keeper.exists())


if __name__ == "__main__":
    unittest.main()
