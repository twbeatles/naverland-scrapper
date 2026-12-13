"""E6: 백그라운드 내보내기 워커와 대량 저장 경로 검증."""

import importlib.util
import os
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _items(count):
    return [
        {
            "단지명": f"테스트단지{i % 97}",
            "자산유형": "APT",
            "거래유형": "매매",
            "매매가": "10억 2,000",
            "면적(평)": 25.7,
            "층/방향": "10층 남향",
            "타입/특징": "역세권",
            "수집시각": "2026-12-12 10:00:00",
            "매물ID": f"M{i}",
            "단지ID": "11111",
        }
        for i in range(count)
    ]


class TestExportWorker(unittest.TestCase):
    def test_csv_run_reports_progress_and_writes_file(self):
        from src.ui.widgets.crawler_tab_parts.export_worker import ExportWorker

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.csv")
            seen = []
            worker = ExportWorker(_items(600), "csv", path)
            worker.progress.connect(lambda done, total: seen.append((done, total)))
            worker.run()
            self.assertEqual(worker.result, "ok")
            self.assertTrue(os.path.exists(path))
            self.assertTrue(seen)
            self.assertEqual(seen[-1][1], 600)

    def test_cancel_before_start_writes_no_file(self):
        from src.ui.widgets.crawler_tab_parts.export_worker import ExportWorker

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.csv")
            worker = ExportWorker(_items(600), "csv", path)
            worker.request_cancel()
            worker.run()
            self.assertEqual(worker.result, "cancelled")
            self.assertFalse(os.path.exists(path))

    def test_json_run_writes_file(self):
        from src.ui.widgets.crawler_tab_parts.export_worker import ExportWorker

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.json")
            worker = ExportWorker(_items(10), "json", path)
            worker.run()
            self.assertEqual(worker.result, "ok")
            self.assertTrue(os.path.exists(path))

    def test_json_cancel_before_start_writes_no_file(self):
        # R6: JSON 경로도 저장 전에 취소를 확인한다.
        from src.ui.widgets.crawler_tab_parts.export_worker import ExportWorker

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.json")
            worker = ExportWorker(_items(50), "json", path)
            worker.request_cancel()
            worker.run()
            self.assertEqual(worker.result, "cancelled")
            self.assertFalse(os.path.exists(path))

    def test_json_bytes_equal_streaming_form(self):
        # R6: dumps 후 한 번 쓰기가 기존 스트리밍과 바이트가 같다.
        import json

        from src.core.export import DataExporter

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.json")
            items = _items(5)
            with patch(
                "src.core.export.DateTimeHelper.now_string",
                return_value="2026-12-13 00:00:00",
            ):
                result = DataExporter(items).export_json(path)
            self.assertTrue(result.ok)
            with open(path, "r", encoding="utf-8") as f:
                got = f.read()
            expected = json.dumps(
                {
                    "exported_at": "2026-12-13 00:00:00",
                    "total_count": len(items),
                    "new_count": 0,
                    "price_change_count": 0,
                    "data": items,
                },
                ensure_ascii=False,
                indent=2,
            )
            self.assertEqual(got, expected)

    def test_error_result_on_bad_path(self):
        from src.ui.widgets.crawler_tab_parts.export_worker import ExportWorker

        worker = ExportWorker(
            _items(5), "csv", os.path.join("Z:", "no-such-dir-xyz", "out.csv")
        )
        worker.run()
        self.assertEqual(worker.result, "error")
        self.assertTrue(worker.result_error)


@unittest.skipIf(
    importlib.util.find_spec("PySide6") is None, "PySide6 is not installed"
)
class TestBackgroundSaveRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls._qt_app = QApplication.instance() or QApplication([])

    def test_large_save_uses_worker_and_writes_file(self):
        from src.core.database import ComplexDatabase
        from src.ui.widgets.crawler_tab import CrawlerTab

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = ComplexDatabase(os.path.join(tmp.name, "route.db"))
        self.addCleanup(db.close)
        tab = CrawlerTab(db)
        self.addCleanup(tab.deleteLater)
        tab.collected_data = _items(1200)
        out_path = os.path.join(tmp.name, "bulk.csv")

        with (
            patch(
                "src.ui.widgets.crawler_tab.QFileDialog.getSaveFileName",
                return_value=(out_path, "CSV (*.csv)"),
            ),
            patch("src.ui.widgets.crawler_tab.QMessageBox.information"),
            patch("src.ui.widgets.crawler_tab.QMessageBox.critical") as mock_critical,
        ):
            tab.save_csv("raw")
            deadline = time.monotonic() + 20
            while not os.path.exists(out_path) and time.monotonic() < deadline:
                self._qt_app.processEvents()
                time.sleep(0.05)
            # 워커 완료 신호까지 처리한다.
            end = time.monotonic() + 5
            while (
                getattr(tab, "_export_worker", None) is not None
                and time.monotonic() < end
            ):
                self._qt_app.processEvents()
                time.sleep(0.05)

        self.assertTrue(os.path.exists(out_path))
        self.assertTrue(tab._results_exported)
        mock_critical.assert_not_called()

    def test_small_save_stays_synchronous(self):
        from src.core.database import ComplexDatabase
        from src.ui.widgets.crawler_tab import CrawlerTab

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = ComplexDatabase(os.path.join(tmp.name, "route.db"))
        self.addCleanup(db.close)
        tab = CrawlerTab(db)
        self.addCleanup(tab.deleteLater)
        tab.collected_data = _items(10)
        out_path = os.path.join(tmp.name, "small.csv")

        with (
            patch(
                "src.ui.widgets.crawler_tab.QFileDialog.getSaveFileName",
                return_value=(out_path, "CSV (*.csv)"),
            ),
            patch("src.ui.widgets.crawler_tab.QMessageBox.information"),
        ):
            tab.save_csv("raw")

        self.assertTrue(os.path.exists(out_path))
        self.assertIsNone(getattr(tab, "_export_worker", None))


if __name__ == "__main__":
    unittest.main()
