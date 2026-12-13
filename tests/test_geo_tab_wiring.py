import copy
import importlib.util
import os
import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _table_text(table, row: int, column: int) -> str:
    item = table.item(row, column)
    assert item is not None
    return item.text()


@unittest.skipIf(
    importlib.util.find_spec("PySide6") is None, "PySide6 is not installed"
)
class TestGeoTabWiring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls._qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        from src.core.crawl_lock import reset_crawl_lock_for_tests

        reset_crawl_lock_for_tests()

    def tearDown(self):
        from src.core.crawl_lock import reset_crawl_lock_for_tests

        reset_crawl_lock_for_tests()

    def test_geo_tab_builds_geo_sweep_thread(self):
        from src.core.database import ComplexDatabase

        try:
            from src.ui.widgets.geo_crawler_tab import GeoCrawlerTab
        except ImportError as exc:
            if "_imaging" in str(exc):
                self.skipTest("Pillow DLL blocked in this environment")
            raise

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_tab.db"))
            tab = GeoCrawlerTab(db)
            tab.spin_lat.setValue(37.55)
            tab.spin_lon.setValue(126.99)
            tab.check_trade.setChecked(True)

            def _settings_get(key, default=None):
                if key == "fallback_engine_enabled":
                    return True
                return default

            with (
                patch(
                    "src.ui.widgets.geo_crawler_tab.settings.get",
                    side_effect=_settings_get,
                ),
                patch("src.core.crawler.CrawlerThread.start", return_value=None),
            ):
                self.assertTrue(tab.start_crawling())

            thread = tab.crawler_thread
            assert thread is not None
            self.assertEqual(thread.crawl_mode, "geo_sweep")
            self.assertEqual(thread.engine_name, "playwright")
            self.assertFalse(thread.fallback_engine_enabled)
            self.assertTrue(thread.geo_incomplete_safety_mode)
            geo_config = thread.geo_config
            assert geo_config is not None
            self.assertAlmostEqual(geo_config.lat, 37.55)
            # 엔진 관련 기술 경고는 더 이상 진행 기록에 매번 찍지 않는다.
            self.assertNotIn("Selenium", tab.log_browser.toPlainText())

            db.close()
            tab.deleteLater()
            self._qt_app.processEvents()

    def test_geo_discovered_table_upserts_by_asset_and_complex(self):
        from src.core.database import ComplexDatabase

        try:
            from src.ui.widgets.geo_crawler_tab import GeoCrawlerTab
        except ImportError as exc:
            if "_imaging" in str(exc):
                self.skipTest("Pillow DLL blocked in this environment")
            raise

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_table_upsert.db"))
            tab = GeoCrawlerTab(db)
            tab._discovered_row_map = {}

            tab._on_discovered_complex(
                {
                    "db_status": "inserted",
                    "asset_type": "APT",
                    "complex_name": "테스트단지",
                    "complex_id": "12345",
                    "count": 7,
                }
            )
            tab._on_discovered_complex(
                {
                    "db_status": "existing",
                    "asset_type": "APT",
                    "complex_name": "테스트단지",
                    "complex_id": "12345",
                    "count": 9,
                }
            )

            self.assertEqual(tab.discovered_table.rowCount(), 1)
            self.assertEqual(_table_text(tab.discovered_table, 0, 0), "기존")
            self.assertEqual(_table_text(tab.discovered_table, 0, 4), "9")

            db.close()
            tab.deleteLater()
            self._qt_app.processEvents()

    def test_geo_tab_disables_retry_when_retry_setting_off(self):
        from src.core.database import ComplexDatabase

        try:
            from src.ui.widgets.geo_crawler_tab import GeoCrawlerTab
        except ImportError as exc:
            if "_imaging" in str(exc):
                self.skipTest("Pillow DLL blocked in this environment")
            raise

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_retry_off.db"))
            tab = GeoCrawlerTab(db)
            tab.check_trade.setChecked(True)

            def _settings_get(key, default=None):
                overrides = {
                    "retry_on_error": False,
                    "max_retry_count": 7,
                    "cache_enabled": False,
                }
                return overrides.get(key, default)

            with (
                patch(
                    "src.ui.widgets.geo_crawler_tab.settings.get",
                    side_effect=_settings_get,
                ),
                patch(
                    "src.ui.widgets.geo_crawler_tab.CrawlerThread"
                ) as mock_thread_cls,
            ):
                tab.start_crawling()

            kwargs = mock_thread_cls.call_args.kwargs
            self.assertEqual(kwargs["max_retry_count"], 0)
            mock_thread_cls.return_value.start.assert_called_once()

            db.close()
            tab.deleteLater()
            self._qt_app.processEvents()

    def test_discovered_complex_db_registration_runs_once_per_asset_and_complex(self):
        from src.core.crawler import CrawlerThread

        class _DBStub:
            def __init__(self):
                self.calls = 0

            def add_complex(self, name, cid, *, asset_type="APT", return_status=False):
                self.calls += 1
                return "inserted"

        db_stub = _DBStub()
        thread = CrawlerThread(
            targets=[],
            trade_types=["매매"],
            area_filter={"enabled": False},
            price_filter={"enabled": False},
            db=db_stub,
        )
        emitted = []
        thread.discovered_complex_signal.connect(
            lambda payload: emitted.append(payload)
        )

        thread.register_discovered_complex(
            {
                "asset_type": "APT",
                "complex_id": "12345",
                "complex_name": "테스트단지",
                "count": 5,
            }
        )
        thread.register_discovered_complex(
            {
                "asset_type": "APT",
                "complex_id": "12345",
                "complex_name": "테스트단지",
                "count": 8,
            }
        )
        self.assertEqual(db_stub.calls, 0)
        self.assertEqual(emitted[-1]["db_status"], "pending")
        thread._flush_discovered_complex_registrations()

        self.assertEqual(db_stub.calls, 1)
        self.assertEqual(len(emitted), 3)
        self.assertEqual(emitted[-1]["db_status"], "inserted")

    def test_geo_status_message_updates_from_stats(self):
        from src.core.database import ComplexDatabase

        try:
            from src.ui.widgets.geo_crawler_tab import GeoCrawlerTab
        except ImportError as exc:
            if "_imaging" in str(exc):
                self.skipTest("Pillow DLL blocked in this environment")
            raise

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_status.db"))
            tab = GeoCrawlerTab(db)
            messages = []
            tab.status_message.connect(lambda msg: messages.append(msg))

            tab._update_stats_ui(
                {
                    "total_found": 0,
                    "filtered_out": 0,
                    "cache_hits": 0,
                    "new_count": 0,
                    "price_up": 0,
                    "price_down": 0,
                    "by_trade_type": {"매매": 0, "전세": 0, "월세": 0},
                    "geo_discovered_count": 4,
                    "geo_dedup_count": 2,
                    "geo_marker_switch_attempt_count": 3,
                    "geo_marker_switch_success_count": 2,
                    "geo_marker_switch_fail_count": 1,
                    "geo_marker_switch_last_method": "text:매물",
                    "response_drain_wait_count": 7,
                    "response_drain_timeout_count": 1,
                }
            )

            # 상태 표시줄에는 쉬운 말만, 기술 진단 수치는 last_diagnostic_text(툴팁)에 남는다.
            self.assertTrue(any("지도 탐색 중 · 단지 4곳 발견" in m for m in messages))
            self.assertFalse(any("drain" in m or "marker" in m for m in messages))
            diagnostics = tab.last_diagnostic_text
            self.assertIn(
                "Geo 발견 4 / 중복제거 2 / drain대기 7 / drain타임아웃 1", diagnostics
            )
            self.assertIn("marker전환 2/3 / marker실패 1", diagnostics)
            self.assertIn("marker방법 text:매물", diagnostics)
            self.assertEqual(tab.progress_widget.toolTip(), diagnostics)
            db.close()
            tab.deleteLater()
            self._qt_app.processEvents()

    def test_geo_tab_preserves_zero_settings_and_disables_retry_when_configured(self):
        from src.core.database import ComplexDatabase

        try:
            from src.ui.widgets.geo_crawler_tab import GeoCrawlerTab
        except ImportError as exc:
            if "_imaging" in str(exc):
                self.skipTest("Pillow DLL blocked in this environment")
            raise

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_zero_settings.db"))

            def _settings_get(key, default=None):
                overrides = {
                    "geo_grid_rings": 0,
                    "retry_on_error": False,
                    "max_retry_count": 9,
                    "cache_enabled": False,
                    "fallback_engine_enabled": False,
                }
                return overrides.get(key, default)

            with patch(
                "src.ui.widgets.geo_crawler_tab.settings.get", side_effect=_settings_get
            ):
                tab = GeoCrawlerTab(db)
                self.assertEqual(tab.spin_rings.value(), 0)
                tab.check_trade.setChecked(True)

                with patch("src.core.crawler.CrawlerThread.start", return_value=None):
                    tab.start_crawling()

                thread = tab.crawler_thread
                assert thread is not None
                retry_handler = thread.retry_handler
                assert retry_handler is not None
                self.assertEqual(retry_handler.max_retries, 0)

            db.close()
            tab.deleteLater()
            self._qt_app.processEvents()

    def test_scheduled_geo_run_start_failure_keeps_slot_empty(self):
        from PySide6.QtCore import QTime

        from src.ui.app import RealEstateApp
        from src.ui.app import settings as app_settings

        class _FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 3, 19, 9, 5, 0)

        with patch(
            "src.ui.app.QSystemTrayIcon.isSystemTrayAvailable", return_value=False
        ):
            app = RealEstateApp()

        original_settings = copy.deepcopy(app_settings._settings)
        try:
            with patch.object(app_settings, "_save", return_value=None):
                app_settings._settings = copy.deepcopy(original_settings)
                app_settings._settings["schedule_config"] = copy.deepcopy(
                    app_settings._settings.get("schedule_config", {})
                )
                app_settings._settings["schedule_config"]["last_run_slot"] = ""
                app_settings._settings["schedule_config"]["last_run_at"] = ""
                app.check_schedule.setChecked(True)
                app.time_edit.setTime(QTime(9, 0))
                app.schedule_mode_combo.setCurrentIndex(
                    app.schedule_mode_combo.findData("geo_sweep")
                )
                app.schedule_geo_lat.setValue(37.4321)
                app.schedule_geo_lon.setValue(127.1234)

                with (
                    patch("src.ui.app.datetime", _FixedDateTime),
                    patch.object(
                        app.geo_tab, "start_crawling", return_value=False
                    ) as mock_start,
                ):
                    app._check_schedule()

                mock_start.assert_called_once()
                self.assertEqual(
                    app_settings.get("schedule_config", {}).get("last_run_slot"), ""
                )
        finally:
            app_settings._settings = original_settings
            if hasattr(app, "schedule_timer") and app.schedule_timer:
                app.schedule_timer.stop()
            if hasattr(app, "db") and app.db:
                app.db.close()
            app.deleteLater()
            self._qt_app.processEvents()

    def test_geo_tab_restores_last_coordinates_and_saves_manual_location_on_start(self):
        from src.core.database import ComplexDatabase

        try:
            from src.ui.widgets.geo_crawler_tab import GeoCrawlerTab
        except ImportError as exc:
            if "_imaging" in str(exc):
                self.skipTest("Pillow DLL blocked in this environment")
            raise

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_last_coords.db"))

            def _settings_get(key, default=None):
                overrides = {
                    "geo_last_lat": 37.1111,
                    "geo_last_lon": 127.2222,
                    "cache_enabled": False,
                    "fallback_engine_enabled": False,
                }
                return overrides.get(key, default)

            with patch(
                "src.ui.widgets.geo_crawler_tab.settings.get", side_effect=_settings_get
            ):
                tab = GeoCrawlerTab(db)

            self.assertAlmostEqual(tab.spin_lat.value(), 37.1111, places=4)
            self.assertAlmostEqual(tab.spin_lon.value(), 127.2222, places=4)

            tab.check_trade.setChecked(True)
            tab.spin_lat.setValue(37.3333)
            tab.spin_lon.setValue(127.4444)

            with (
                patch("src.ui.widgets.geo_crawler_tab.settings.update") as mock_update,
                patch("src.core.crawler.CrawlerThread.start", return_value=None),
            ):
                tab.start_crawling()

            self.assertTrue(
                any(
                    call.args
                    and isinstance(call.args[0], dict)
                    and call.args[0].get("geo_last_lat") == 37.3333
                    and call.args[0].get("geo_last_lon") == 127.4444
                    for call in mock_update.call_args_list
                )
            )

            db.close()
            tab.deleteLater()
            self._qt_app.processEvents()

    def test_geo_tab_can_apply_scheduled_profile_without_overwriting_last_manual_coords(
        self,
    ):
        from src.core.database import ComplexDatabase

        try:
            from src.ui.widgets.geo_crawler_tab import GeoCrawlerTab
        except ImportError as exc:
            if "_imaging" in str(exc):
                self.skipTest("Pillow DLL blocked in this environment")
            raise

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_scheduled_profile.db"))

            def _settings_get(key, default=None):
                overrides = {
                    "cache_enabled": False,
                    "fallback_engine_enabled": False,
                }
                return overrides.get(key, default)

            with patch(
                "src.ui.widgets.geo_crawler_tab.settings.get", side_effect=_settings_get
            ):
                tab = GeoCrawlerTab(db)

            tab.check_trade.setChecked(True)
            tab.apply_geo_profile(
                lat=37.7777,
                lon=127.8888,
                zoom=14,
                rings=2,
                step_px=360,
                dwell_ms=900,
                asset_types=["VL"],
                persist_last=False,
            )

            with (
                patch("src.ui.widgets.geo_crawler_tab.settings.update") as mock_update,
                patch("src.core.crawler.CrawlerThread.start", return_value=None),
            ):
                tab.start_crawling()

            self.assertFalse(mock_update.called)
            thread = tab.crawler_thread
            assert thread is not None
            geo_config = thread.geo_config
            assert geo_config is not None
            self.assertAlmostEqual(geo_config.lat, 37.7777, places=4)
            self.assertAlmostEqual(geo_config.lon, 127.8888, places=4)
            self.assertEqual(geo_config.zoom, 14)
            self.assertEqual(geo_config.rings, 2)

            db.close()
            tab.deleteLater()
            self._qt_app.processEvents()

    def test_geo_final_summary_log_on_finish(self):
        from src.core.database import ComplexDatabase

        try:
            from src.ui.widgets.geo_crawler_tab import GeoCrawlerTab
        except ImportError as exc:
            if "_imaging" in str(exc):
                self.skipTest("Pillow DLL blocked in this environment")
            raise

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_finish_summary.db"))
            tab = GeoCrawlerTab(db)

            class _ThreadStub:
                def __init__(self):
                    self.stats = {
                        "geo_discovered_count": 11,
                        "geo_dedup_count": 3,
                        "response_drain_wait_count": 19,
                        "response_drain_timeout_count": 2,
                        "geo_marker_switch_attempt_count": 5,
                        "geo_marker_switch_success_count": 4,
                        "geo_marker_switch_fail_count": 1,
                        "geo_marker_switch_last_method": "selector:button",
                    }

            tab.crawler_thread = _ThreadStub()
            messages = []
            tab.status_message.connect(lambda msg: messages.append(msg))

            tab._on_crawl_finished([])

            text = tab.log_browser.toPlainText()
            self.assertIn(
                "진단(지도) 발견 11, 중복제거 3, drain대기 19, drain타임아웃 2", text
            )
            self.assertIn(
                "marker전환 4/5, marker실패 1, marker방법 selector:button", text
            )
            self.assertTrue(
                any("지도 탐색을 마쳤습니다. 단지 11곳" in m for m in messages)
            )
            self.assertFalse(any("drain" in m or "marker" in m for m in messages))
            self.assertIn(
                "Geo 완료: 발견 11, 중복제거 3, drain대기 19, drain타임아웃 2",
                tab.last_diagnostic_text,
            )

            db.close()
            tab.deleteLater()
            self._qt_app.processEvents()


@unittest.skipIf(
    importlib.util.find_spec("PySide6") is None, "PySide6 is not installed"
)
class TestGeoDiscoveredGroupAdd(unittest.TestCase):
    """N1: 지도에서 찾은 단지를 기존 묶음에 넣는다."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls._qt_app = QApplication.instance() or QApplication([])

    def _make_tab(self, db):
        try:
            from src.ui.widgets.geo_crawler_tab import GeoCrawlerTab
        except ImportError as exc:
            if "_imaging" in str(exc):
                self.skipTest("Pillow DLL blocked in this environment")
            raise
        return GeoCrawlerTab(db)

    def _discover(self, tab, *, db_status, asset="APT", cid="12345", name="테스트단지"):
        tab._discovered_row_map = {}
        tab._on_discovered_complex(
            {
                "db_status": db_status,
                "asset_type": asset,
                "complex_name": name,
                "complex_id": cid,
                "count": 7,
            }
        )

    def test_registered_rows_move_to_picked_group(self):
        from PySide6.QtWidgets import QAbstractItemView, QInputDialog, QMessageBox

        from src.core.database import ComplexDatabase

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_group_add.db"))
            self.assertTrue(db.add_complex("테스트단지", "12345", asset_type="APT"))
            self.assertTrue(db.add_complex("망원빌라", "615902", asset_type="VL"))
            self.assertTrue(db.create_group("관심"))
            groups = {name: gid for gid, name, _desc in db.get_all_groups()}
            tab = self._make_tab(db)
            try:
                self._discover(tab, db_status="inserted")
                self._discover(
                    tab, db_status="pending", asset="VL", cid="615902", name="망원빌라"
                )
                self.assertEqual(tab.discovered_table.rowCount(), 2)
                tab.discovered_table.setSelectionMode(
                    QAbstractItemView.SelectionMode.MultiSelection
                )
                tab.discovered_table.selectRow(0)
                tab.discovered_table.selectRow(1)
                messages = []
                tab.status_message.connect(messages.append)
                with (
                    patch.object(
                        QInputDialog, "getItem", return_value=("관심", True)
                    ),
                    patch.object(QMessageBox, "information"),
                ):
                    tab._add_discovered_to_group()
                in_group = {
                    str(row[3])
                    for row in db.get_complexes_in_group(groups["관심"])
                }
                # APT 행만 들어간다. VL 행은 상태가 pending이라 제외된다.
                self.assertEqual(in_group, {"12345"})
                self.assertTrue(
                    any("1건을 묶음 '관심'에 넣었습니다" in m for m in messages)
                )
                self.assertTrue(any("미등록 1건은 제외" in m for m in messages))
            finally:
                db.close()
                tab.deleteLater()
                self._qt_app.processEvents()

    def test_repeat_add_reports_already_present(self):
        from PySide6.QtWidgets import QInputDialog, QMessageBox

        from src.core.database import ComplexDatabase

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_group_repeat.db"))
            db.add_complex("테스트단지", "12345", asset_type="APT")
            db.create_group("관심")
            groups = {name: gid for gid, name, _desc in db.get_all_groups()}
            tab = self._make_tab(db)
            try:
                self._discover(tab, db_status="existing")
                tab.discovered_table.selectRow(0)
                with (
                    patch.object(
                        QInputDialog, "getItem", return_value=("관심", True)
                    ),
                    patch.object(QMessageBox, "information"),
                ):
                    tab._add_discovered_to_group()
                    messages = []
                    tab.status_message.connect(messages.append)
                    tab._add_discovered_to_group()
                in_group = [
                    str(row[3]) for row in db.get_complexes_in_group(groups["관심"])
                ]
                self.assertEqual(in_group, ["12345"])
                self.assertTrue(any("이미 들어 있던 1건" in m for m in messages))
            finally:
                db.close()
                tab.deleteLater()
                self._qt_app.processEvents()

    def test_unregistered_only_selection_warns_without_dialog(self):
        from PySide6.QtWidgets import QInputDialog, QMessageBox

        from src.core.database import ComplexDatabase

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_group_skip.db"))
            db.create_group("관심")
            tab = self._make_tab(db)
            try:
                self._discover(tab, db_status="blocked_incomplete")
                tab.discovered_table.selectRow(0)
                with (
                    patch.object(
                        QInputDialog, "getItem", return_value=("관심", True)
                    ) as mock_pick,
                    patch.object(QMessageBox, "information") as mock_info,
                ):
                    tab._add_discovered_to_group()
                mock_pick.assert_not_called()
                self.assertTrue(mock_info.called)
            finally:
                db.close()
                tab.deleteLater()
                self._qt_app.processEvents()

    def test_villa_and_apt_with_same_number_stay_distinct(self):
        from src.core.database import ComplexDatabase

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "geo_group_asset.db"))
            self.assertTrue(db.add_complex("아파트", "999", asset_type="APT"))
            self.assertTrue(db.add_complex("빌라", "999", asset_type="VL"))
            apt_id = db.get_complex_db_id("APT", "999")
            vl_id = db.get_complex_db_id("VL", "999")
            self.assertIsNotNone(apt_id)
            self.assertIsNotNone(vl_id)
            self.assertNotEqual(apt_id, vl_id)
            self.assertIsNone(db.get_complex_db_id("APT", "000"))
            db.close()


if __name__ == "__main__":
    unittest.main()
