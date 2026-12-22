"""ISSUE-001: 예약 실패 슬롯 기록 정책 회귀 테스트."""

import copy
import importlib.util
import os
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class TestScheduleSlotPolicy(unittest.TestCase):
    def test_persistent_reasons_record_slot(self):
        from src.ui.app_parts.stats_schedule_parts.schedule_config import (
            AppStatsScheduleConfigMixin as ConfigMixin,
        )

        for reason in (
            "missing_geo_asset_type",
            "missing_group",
            "no_target",
            "no_trade_type",
        ):
            with self.subTest(reason=reason):
                self.assertTrue(
                    ConfigMixin.should_record_schedule_slot(reason), reason
                )

    def test_transient_and_unknown_reasons_do_not_record_slot(self):
        from src.ui.app_parts.stats_schedule_parts.schedule_config import (
            AppStatsScheduleConfigMixin as ConfigMixin,
        )

        for reason in ("busy", "", None, "something-else"):
            with self.subTest(reason=reason):
                self.assertFalse(
                    ConfigMixin.should_record_schedule_slot(reason), reason
                )

    def test_busy_retry_due(self):
        from src.ui.app_parts.stats_schedule_parts.schedule_config import (
            AppStatsScheduleConfigMixin as ConfigMixin,
        )

        self.assertTrue(ConfigMixin.schedule_busy_retry_due(None, 1000.0))
        self.assertFalse(ConfigMixin.schedule_busy_retry_due(999.0, 1000.0))
        self.assertTrue(ConfigMixin.schedule_busy_retry_due(800.0, 1000.0))
        self.assertTrue(ConfigMixin.schedule_busy_retry_due("broken", 1000.0))

    def test_mark_slot_skipped_records_slot_and_skip_summary(self):
        import src.ui.app_parts.stats_schedule_parts.schedule_run as run_mod
        from src.ui.app_parts.stats_schedule_parts.schedule_run import (
            AppStatsScheduleRunMixin as RunMixin,
        )

        saved = []
        notices = []

        class _FakeSettings:
            def update(self, payload):
                saved.append(payload)

        stub = SimpleNamespace(_schedule_skip_notice_key=None)

        def _remember(slot, reason, message):
            notices.append((slot, reason, message))

        stub._remember_schedule_skip = _remember

        class _FakeDateTimeHelper:
            @staticmethod
            def now_string():
                return "2026-12-05 09:05:00"

        config = {"last_run_slot": "", "last_run_at": ""}
        with (
            patch.object(run_mod, "settings", _FakeSettings(), create=True),
            patch.object(
                run_mod, "DateTimeHelper", _FakeDateTimeHelper, create=True
            ),
        ):
            RunMixin._mark_schedule_slot_skipped(
                stub, config, "2026-12-05|09:00|complex|1", "no_target", "메시지"
            )

        self.assertEqual(config["last_run_slot"], "2026-12-05|09:00|complex|1")
        self.assertEqual(
            notices, [("2026-12-05|09:00|complex|1", "no_target", "메시지")]
        )
        self.assertEqual(len(saved), 1)
        self.assertEqual(
            saved[0]["schedule_config"]["last_run_slot"],
            "2026-12-05|09:00|complex|1",
        )
        self.assertEqual(
            saved[0]["schedule_last_skip"]["reason"], "no_target"
        )
        self.assertEqual(
            saved[0]["schedule_last_skip"]["slot"], "2026-12-05|09:00|complex|1"
        )


@unittest.skipIf(
    importlib.util.find_spec("PySide6") is None, "PySide6 is not installed"
)
class TestScheduledSkipIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls._qt_app = QApplication.instance() or QApplication([])

    def _make_app_in_slot_window(self, app_settings):
        from PySide6.QtCore import QTime

        from src.ui.app import RealEstateApp

        with patch(
            "src.ui.app.QSystemTrayIcon.isSystemTrayAvailable", return_value=False
        ):
            app = RealEstateApp()
        app_settings._settings["schedule_config"]["last_run_slot"] = ""
        app_settings._settings["schedule_config"]["last_run_at"] = ""
        app.check_schedule.setChecked(True)
        app.time_edit.setTime(QTime(9, 0))
        mode_index = app.schedule_mode_combo.findData("complex")
        app.schedule_mode_combo.setCurrentIndex(
            mode_index if mode_index >= 0 else 0
        )
        return app

    def test_empty_group_records_slot_and_suppresses_retry(self):
        from src.ui.app import settings as app_settings

        class _FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 5, 9, 5, 0)

        app = self._make_app_in_slot_window(app_settings)
        original_settings = copy.deepcopy(app_settings._settings)
        try:
            with patch.object(app_settings, "_save", return_value=None):
                self.assertTrue(app.db.create_group("빈묶음"))
                groups = app.db.get_all_groups()
                gid = groups[-1][0]
                app._load_schedule_groups()
                idx = app.schedule_group_combo.findData(gid)
                self.assertGreaterEqual(idx, 0)
                app.schedule_group_combo.setCurrentIndex(idx)
                app_settings._settings["schedule_config"]["group_id"] = gid

                with (
                    patch("src.ui.app.datetime", _FixedDateTime),
                    patch.object(
                        app.crawler_tab, "start_crawling"
                    ) as mock_start,
                ):
                    app._check_schedule()
                    app._check_schedule()

                mock_start.assert_not_called()
                slot = app_settings.get("schedule_config", {}).get(
                    "last_run_slot"
                )
                self.assertTrue(slot)
                self.assertIn("complex", slot)
                self.assertEqual(
                    app_settings.get("schedule_last_skip", {}).get("reason"),
                    "no_target",
                )
        finally:
            app_settings._settings = original_settings
            if hasattr(app, "schedule_timer") and app.schedule_timer:
                app.schedule_timer.stop()
            if hasattr(app, "db") and app.db:
                app.db.close()
            app.deleteLater()
            self._qt_app.processEvents()

    def test_unchecked_trade_types_record_slot_without_start(self):
        from src.ui.app import settings as app_settings

        class _FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 5, 9, 5, 0)

        app = self._make_app_in_slot_window(app_settings)
        original_settings = copy.deepcopy(app_settings._settings)
        try:
            with patch.object(app_settings, "_save", return_value=None):
                self.assertTrue(app.db.create_group("거래없음묶음"))
                self.assertTrue(
                    app.db.add_complex("테스트단지", "12345", asset_type="APT")
                )
                groups = app.db.get_all_groups()
                gid = groups[-1][0]
                complex_row_ids = [
                    row[0]
                    for row in app.db.get_all_complexes()
                    if str(row[3]) == "12345"
                ]
                self.assertTrue(complex_row_ids)
                self.assertGreater(
                    app.db.add_complexes_to_group(gid, complex_row_ids), 0
                )
                app._load_schedule_groups()
                idx = app.schedule_group_combo.findData(gid)
                app.schedule_group_combo.setCurrentIndex(idx)
                app_settings._settings["schedule_config"]["group_id"] = gid
                app.crawler_tab.check_trade.setChecked(False)
                app.crawler_tab.check_jeonse.setChecked(False)
                app.crawler_tab.check_monthly.setChecked(False)

                with (
                    patch("src.ui.app.datetime", _FixedDateTime),
                    patch.object(
                        app.crawler_tab, "start_crawling"
                    ) as mock_start,
                ):
                    app._check_schedule()

                mock_start.assert_not_called()
                slot = app_settings.get("schedule_config", {}).get(
                    "last_run_slot"
                )
                self.assertTrue(slot)
                self.assertEqual(
                    app_settings.get("schedule_last_skip", {}).get("reason"),
                    "no_trade_type",
                )
        finally:
            app_settings._settings = original_settings
            if hasattr(app, "schedule_timer") and app.schedule_timer:
                app.schedule_timer.stop()
            if hasattr(app, "db") and app.db:
                app.db.close()
            app.deleteLater()
            self._qt_app.processEvents()


    def test_busy_keeps_slot_empty_and_retries_after_cooldown(self):
        from src.core.crawl_lock import (
            get_crawl_lock,
            reset_crawl_lock_for_tests,
        )
        from src.ui.app import settings as app_settings

        class _FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 5, 9, 5, 0)

        app = self._make_app_in_slot_window(app_settings)
        original_settings = copy.deepcopy(app_settings._settings)
        try:
            with patch.object(app_settings, "_save", return_value=None):
                app.schedule_group_combo.clear()
                app.schedule_group_combo.addItem("테스트그룹", 10)
                app.schedule_group_combo.setCurrentIndex(0)
                self.assertTrue(get_crawl_lock().try_acquire("other-tab"))
                try:
                    with (
                        patch("src.ui.app.datetime", _FixedDateTime),
                        patch.object(
                            app.crawler_tab, "start_crawling"
                        ) as mock_start,
                    ):
                        self.assertFalse(app._check_schedule())
                        self.assertFalse(app._check_schedule())
                        app._last_schedule_busy_attempt -= 200
                        self.assertFalse(app._check_schedule())
                    mock_start.assert_not_called()
                    self.assertEqual(
                        app_settings.get("schedule_config", {}).get(
                            "last_run_slot"
                        ),
                        "",
                    )
                finally:
                    reset_crawl_lock_for_tests()
        finally:
            app_settings._settings = original_settings
            if hasattr(app, "schedule_timer") and app.schedule_timer:
                app.schedule_timer.stop()
            if hasattr(app, "db") and app.db:
                app.db.close()
            app.deleteLater()
            self._qt_app.processEvents()


if __name__ == "__main__":
    unittest.main()
