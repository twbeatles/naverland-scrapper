"""E4: 예약 조건이 수동 화면과 분리되어 저장·실행되는지 검증한다."""

import copy
import importlib.util
import os
import unittest
from datetime import datetime
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.core.managers_parts.schedule_normalize import (
    _normalize_schedule_conditions,
    summarize_schedule_conditions,
    ui_filter_state_to_engine,
    validate_schedule_conditions,
)


class TestScheduleConditionsNormalize(unittest.TestCase):
    def test_legacy_config_stays_manual(self):
        normalized = _normalize_schedule_conditions({"mode": "complex"})
        self.assertEqual(normalized["policy"], "manual")
        self.assertIsNone(normalized["trade_types"])

    def test_explicit_trades_are_ordered_and_deduped(self):
        normalized = _normalize_schedule_conditions(
            {"policy": "explicit", "trade_types": ["월세", "매매", "매매", "X"]}
        )
        self.assertEqual(normalized["policy"], "explicit")
        self.assertEqual(normalized["trade_types"], ["매매", "월세"])

    def test_manual_needs_no_trades(self):
        self.assertEqual(validate_schedule_conditions({"policy": "manual"}), [])

    def test_explicit_requires_trades(self):
        issues = validate_schedule_conditions(
            {"policy": "explicit", "trade_types": []}
        )
        self.assertTrue(issues)

    def test_reversed_area_range_is_reported(self):
        issues = validate_schedule_conditions(
            {
                "policy": "explicit",
                "trade_types": ["매매"],
                "area_filter": {"enabled": True, "min": 84, "max": 59},
                "price_filter": {"enabled": False},
            }
        )
        self.assertTrue(any("면적" in issue for issue in issues))

    def test_reversed_monthly_range_is_reported(self):
        issues = validate_schedule_conditions(
            {
                "policy": "explicit",
                "trade_types": ["월세"],
                "area_filter": {"enabled": False},
                "price_filter": {
                    "enabled": True,
                    "월세": {
                        "deposit_min": 0,
                        "deposit_max": 0,
                        "rent_min": 200,
                        "rent_max": 100,
                    },
                },
            }
        )
        self.assertTrue(any("월납" in issue for issue in issues))

    def test_reversed_monthly_deposit_is_reported(self):
        issues = validate_schedule_conditions(
            {
                "policy": "explicit",
                "trade_types": ["월세"],
                "area_filter": {"enabled": False},
                "price_filter": {
                    "enabled": True,
                    "월세": {
                        "deposit_min": 5000,
                        "deposit_max": 1000,
                        "rent_min": 0,
                        "rent_max": 100,
                    },
                },
            }
        )
        self.assertTrue(any("보증금" in issue for issue in issues))

    def test_disabled_price_filter_skips_range_check(self):
        self.assertEqual(
            validate_schedule_conditions(
                {
                    "policy": "explicit",
                    "trade_types": ["매매"],
                    "area_filter": {"enabled": False},
                    "price_filter": {
                        "enabled": False,
                        "매매": {"min": 100, "max": 0},
                    },
                }
            ),
            [],
        )

    def test_summary_shows_filter_note(self):
        summary = summarize_schedule_conditions(
            {
                "policy": "explicit",
                "trade_types": ["전세"],
                "area_filter": {"enabled": True, "min": 59, "max": 84},
                "price_filter": {"enabled": False},
            }
        )
        self.assertIn("전세", summary)
        self.assertIn("59~84", summary)
        self.assertIn("유지", summary)

    def test_valid_explicit_passes(self):
        self.assertEqual(
            validate_schedule_conditions(
                {
                    "policy": "explicit",
                    "trade_types": ["매매"],
                    "area_filter": {"enabled": True, "min": 59, "max": 84},
                    "price_filter": {"enabled": False},
                }
            ),
            [],
        )

    def test_ui_filter_state_converts_to_engine_shape(self):
        area, price = ui_filter_state_to_engine(
            {"enabled": True, "min": 59, "max": 84},
            {
                "enabled": True,
                "trade_min": 0,
                "trade_max": 100000,
                "jeonse_min": 0,
                "jeonse_max": 50000,
                "monthly_deposit_min": 1000,
                "monthly_deposit_max": 2000,
                "monthly_rent_min": 50,
                "monthly_rent_max": 100,
            },
        )
        self.assertEqual(area, {"enabled": True, "min": 59, "max": 84})
        self.assertEqual(price["매매"], {"min": 0, "max": 100000})
        self.assertEqual(
            price["월세"],
            {
                "deposit_min": 1000,
                "deposit_max": 2000,
                "rent_min": 50,
                "rent_max": 100,
            },
        )

    def test_summary_mentions_legacy_and_full_stats(self):
        legacy = summarize_schedule_conditions({"policy": "manual"})
        self.assertIn("기존 방식", legacy)
        full = summarize_schedule_conditions(
            {
                "policy": "explicit",
                "trade_types": ["매매", "전세"],
                "area_filter": {"enabled": False},
                "price_filter": {"enabled": False},
            }
        )
        self.assertIn("매매", full)
        self.assertIn("전체 수집", full)


@unittest.skipIf(
    importlib.util.find_spec("PySide6") is None, "PySide6 is not installed"
)
class TestScheduledConditionsRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls._qt_app = QApplication.instance() or QApplication([])

    def _make_app(self):
        from src.core.crawl_lock import reset_crawl_lock_for_tests
        from src.ui.app import RealEstateApp
        from src.ui.app import settings as app_settings

        reset_crawl_lock_for_tests()
        original = copy.deepcopy(app_settings._settings)
        with patch(
            "src.ui.app.QSystemTrayIcon.isSystemTrayAvailable", return_value=False
        ):
            app = RealEstateApp()
        return app, app_settings, original

    def _close_app(self, app, app_settings, original):
        from src.core.crawl_lock import reset_crawl_lock_for_tests

        app_settings._settings = original
        if hasattr(app, "schedule_timer") and app.schedule_timer:
            app.schedule_timer.stop()
        if hasattr(app, "db") and app.db:
            app.db.close()
        app.deleteLater()
        self._qt_app.processEvents()
        reset_crawl_lock_for_tests()

    def _enable_schedule_slot(self, app, app_settings, mode="complex"):
        from PySide6.QtCore import QTime

        app_settings._settings["schedule_conditions"] = _normalize_schedule_conditions(
            app_settings._settings.get("schedule_conditions", {})
        )
        app.check_schedule.setChecked(True)
        app.time_edit.setTime(QTime(9, 0))
        app.schedule_mode_combo.setCurrentIndex(
            app.schedule_mode_combo.findData(mode)
        )
        if app.schedule_group_combo.count() == 0:
            app.schedule_group_combo.addItem("테스트그룹", 7)
        app.schedule_group_combo.setCurrentIndex(0)

    def test_explicit_uses_stored_conditions_and_restores_manual(self):
        from src.ui.app import settings as app_settings

        app, settings_obj, original = self._make_app()
        try:
            self._enable_schedule_slot(app, settings_obj)
            app_settings._settings["schedule_conditions"] = {
                "policy": "explicit",
                "trade_types": ["전세"],
                "area_filter": {"enabled": True, "min": 59, "max": 84},
                "price_filter": {"enabled": False},
            }
            # 수동 화면은 예약과 다르게 둔다.
            app.crawler_tab.check_trade.setChecked(True)
            app.crawler_tab.check_jeonse.setChecked(False)
            app.crawler_tab.check_monthly.setChecked(True)
            app.crawler_tab.check_area_filter.setChecked(False)

            seen = {}

            def _fake_start():
                seen["trade"] = app.crawler_tab.check_trade.isChecked()
                seen["jeonse"] = app.crawler_tab.check_jeonse.isChecked()
                seen["monthly"] = app.crawler_tab.check_monthly.isChecked()
                seen["area_enabled"] = app.crawler_tab.check_area_filter.isChecked()
                seen["area_min"] = app.crawler_tab.spin_area_min.value()
                seen["area_max"] = app.crawler_tab.spin_area_max.value()
                return True

            with (
                patch.object(app_settings, "_save", return_value=None),
                patch.object(
                    app.db,
                    "get_complexes_in_group",
                    return_value=[(1, "예약단지", "APT", "11111", "")],
                ),
                patch.object(app.crawler_tab, "start_crawling", side_effect=_fake_start),
                patch("src.ui.app.datetime", _FixedDateTime),
            ):
                app._load_schedule_config()
                self.assertTrue(app._run_scheduled(slot="2026-12-06|09:00|complex|7"))

            # 예약은 저장된 조건(전세만·면적 59~84)으로 시작했다.
            self.assertEqual(
                (seen["trade"], seen["jeonse"], seen["monthly"]),
                (False, True, False),
            )
            self.assertTrue(seen["area_enabled"])
            self.assertEqual((seen["area_min"], seen["area_max"]), (59, 84))
            # 수동 화면은 예약 실행 뒤에도 그대로다.
            self.assertTrue(app.crawler_tab.check_trade.isChecked())
            self.assertFalse(app.crawler_tab.check_jeonse.isChecked())
            self.assertTrue(app.crawler_tab.check_monthly.isChecked())
            self.assertFalse(app.crawler_tab.check_area_filter.isChecked())
        finally:
            self._close_app(app, settings_obj, original)

    def test_invalid_explicit_conditions_record_slot_without_start(self):
        from src.ui.app import settings as app_settings

        app, settings_obj, original = self._make_app()
        try:
            self._enable_schedule_slot(app, settings_obj)
            app_settings._settings["schedule_conditions"] = {
                "policy": "explicit",
                "trade_types": ["매매"],
                "area_filter": {"enabled": True, "min": 84, "max": 59},
                "price_filter": {"enabled": False},
            }

            with (
                patch.object(app_settings, "_save", return_value=None),
                patch.object(
                    app.db,
                    "get_complexes_in_group",
                    return_value=[(1, "예약단지", "APT", "11111", "")],
                ),
                patch.object(app.crawler_tab, "start_crawling") as mock_start,
                patch("src.ui.app.QMessageBox.warning") as mock_warning,
                patch("src.ui.app.datetime", _FixedDateTime),
            ):
                app._load_schedule_config()
                # 로드는 저장을 유발하지 않으므로 경고가 없다.
                mock_warning.assert_not_called()
                self.assertFalse(
                    app._run_scheduled(slot="2026-12-06|09:00|complex|7")
                )
                mock_warning.assert_not_called()

            mock_start.assert_not_called()
            stored = app_settings._settings["schedule_config"]
            self.assertEqual(
                stored.get("last_run_slot"), "2026-12-06|09:00|complex|7"
            )
            skip = app_settings._settings.get("schedule_last_skip", {}) or {}
            self.assertEqual(skip.get("slot"), "2026-12-06|09:00|complex|7")
            self.assertEqual(skip.get("reason"), "invalid_filter")
        finally:
            self._close_app(app, settings_obj, original)

    def test_failed_save_restores_widgets_to_stored_values(self):
        app, settings_obj, original = self._make_app()
        try:
            self._enable_schedule_slot(app, settings_obj)
            app.schedule_geo_asset_apt.setChecked(True)
            app.schedule_geo_asset_vl.setChecked(True)
            app._save_schedule_config()
            # 저장되지 않는 값으로 바꾼 뒤 저장을 시도하면 경고 후 저장값으로 돌아온다.
            # (자동 저장을 막아야 저장값과 화면값이 어긋난 상태가 된다.)
            app.schedule_geo_asset_apt.blockSignals(True)
            app.schedule_geo_asset_vl.blockSignals(True)
            app.schedule_geo_asset_apt.setChecked(False)
            app.schedule_geo_asset_vl.setChecked(False)
            app.schedule_geo_asset_apt.blockSignals(False)
            app.schedule_geo_asset_vl.blockSignals(False)
            app.schedule_mode_combo.blockSignals(True)
            app.schedule_mode_combo.setCurrentIndex(
                app.schedule_mode_combo.findData("geo_sweep")
            )
            app.schedule_mode_combo.blockSignals(False)
            with patch("src.ui.app.QMessageBox.warning") as mock_warning:
                app._save_schedule_config()
            mock_warning.assert_called_once()
            self.assertTrue(app.schedule_geo_asset_apt.isChecked())
            self.assertTrue(app.schedule_geo_asset_vl.isChecked())
        finally:
            self._close_app(app, settings_obj, original)

    def test_legacy_manual_reads_live_tabs(self):
        from src.ui.app import settings as app_settings

        app, settings_obj, original = self._make_app()
        try:
            self._enable_schedule_slot(app, settings_obj)
            app_settings._settings["schedule_conditions"] = {"policy": "manual"}
            app.crawler_tab.check_trade.setChecked(False)
            app.crawler_tab.check_jeonse.setChecked(True)
            app.crawler_tab.check_monthly.setChecked(False)

            seen = {}

            def _fake_start():
                seen["trade"] = app.crawler_tab.check_trade.isChecked()
                seen["jeonse"] = app.crawler_tab.check_jeonse.isChecked()
                return True

            with (
                patch.object(app_settings, "_save", return_value=None),
                patch.object(
                    app.db,
                    "get_complexes_in_group",
                    return_value=[(1, "예약단지", "APT", "11111", "")],
                ),
                patch.object(app.crawler_tab, "start_crawling", side_effect=_fake_start),
                patch("src.ui.app.datetime", _FixedDateTime),
            ):
                app._load_schedule_config()
                self.assertTrue(app._run_scheduled(slot="2026-12-06|09:00|complex|7"))

            self.assertEqual((seen["trade"], seen["jeonse"]), (False, True))
        finally:
            self._close_app(app, settings_obj, original)


class _FixedDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 12, 6, 9, 1)


if __name__ == "__main__":
    unittest.main()
