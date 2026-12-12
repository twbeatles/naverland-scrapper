import importlib.util
import os
import tempfile
import time
import unittest
from unittest.mock import patch

# Ensure headless-friendly Qt platform for CI runners.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@unittest.skipIf(
    importlib.util.find_spec("PySide6") is None, "PySide6 is not installed"
)
class TestUIRuntimeSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls._qt_app = QApplication.instance() or QApplication([])

    def test_real_estate_app_instantiation(self):
        from src.ui.app import RealEstateApp

        w = RealEstateApp()

        # Prevent background activity leaking into other tests.
        if hasattr(w, "schedule_timer") and w.schedule_timer:
            w.schedule_timer.stop()
        if hasattr(w, "tray_icon") and w.tray_icon:
            # Avoid calling close()/quit paths; they can block in headless test runs.
            w.tray_icon.hide()

        # Close DB connections explicitly (RealEstateApp.closeEvent calls this, but close can block).
        if hasattr(w, "db") and w.db:
            w.db.close()

        w.deleteLater()
        self._qt_app.processEvents()

    def test_app_guide_tab_contains_moved_help_content(self):
        from PySide6.QtWidgets import QTextBrowser

        from src.ui.app import RealEstateApp

        w = RealEstateApp()

        browsers = w.findChildren(QTextBrowser)
        guide_html = "\n".join(browser.toHtml() for browser in browsers)
        self.assertIn("빠른 시작 가이드", guide_html)
        self.assertIn("화면 안내", guide_html)
        self.assertIn("메뉴 안내", guide_html)
        self.assertIn("매물 수집", guide_html)
        self.assertIn("데이터 백업", guide_html)

        if hasattr(w, "schedule_timer") and w.schedule_timer:
            w.schedule_timer.stop()
        if hasattr(w, "tray_icon") and w.tray_icon:
            w.tray_icon.hide()
        if hasattr(w, "db") and w.db:
            w.db.close()

        w.deleteLater()
        self._qt_app.processEvents()

    def test_app_defers_dashboard_widget_until_first_open(self):
        from src.ui.app import RealEstateApp

        w = RealEstateApp()

        self.assertIsNotNone(getattr(w, "db_tab", None))
        self.assertIsNotNone(getattr(w, "favorites_tab", None))
        self.assertIsNone(getattr(w, "dashboard_widget", None))
        self.assertIs(w.tabs.widget(w.TAB_DB), w.db_tab)
        self.assertIs(w.tabs.widget(w.TAB_FAVORITES), w.favorites_tab)

        w.tabs.setCurrentWidget(w.dashboard_tab)
        w._refresh_tab()
        self.assertIsNotNone(getattr(w, "dashboard_widget", None))

        if hasattr(w, "schedule_timer") and w.schedule_timer:
            w.schedule_timer.stop()
        if hasattr(w, "tray_icon") and w.tray_icon:
            w.tray_icon.hide()
        if hasattr(w, "db") and w.db:
            w.db.close()

        w.deleteLater()
        self._qt_app.processEvents()

    def test_dashboard_first_open_receives_existing_collected_data(self):
        from src.ui.app import RealEstateApp

        w = RealEstateApp()
        sample_data = [
            {
                "단지명": "지연대시보드단지",
                "단지ID": "10101",
                "매물ID": "D1",
                "거래유형": "매매",
                "매매가": "1억 2,000만",
                "보증금": "",
                "월세": "",
                "면적(평)": 33.0,
                "층/방향": "10층",
                "타입/특징": "테스트",
                "수집시각": "2026-03-18 09:00:00",
                "is_new": True,
                "price_change": 0,
            }
        ]
        w._on_crawl_data_collected(sample_data)
        self.assertIsNone(getattr(w, "dashboard_widget", None))

        w.tabs.setCurrentWidget(w.dashboard_tab)
        w._refresh_tab()

        self.assertIsNotNone(getattr(w, "dashboard_widget", None))
        self.assertEqual(len(getattr(w.dashboard_widget, "_data", [])), 1)

        if hasattr(w, "schedule_timer") and w.schedule_timer:
            w.schedule_timer.stop()
        if hasattr(w, "tray_icon") and w.tray_icon:
            w.tray_icon.hide()
        if hasattr(w, "db") and w.db:
            w.db.close()

        w.deleteLater()
        self._qt_app.processEvents()

    def test_dashboard_clears_stale_state_when_data_becomes_empty(self):
        from src.core.database import ComplexDatabase
        from src.ui.widgets.dashboard import DashboardWidget

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "dashboard_clear.db"))
            widget = DashboardWidget(db)
            try:
                sample_data = [
                    {
                        "단지명": "대시보드단지",
                        "단지ID": "40101",
                        "매물ID": "D1",
                        "거래유형": "매매",
                        "매매가": "1억 2,000만",
                        "보증금": "",
                        "월세": "",
                        "면적(평)": 33.0,
                        "층/방향": "10층",
                        "타입/특징": "테스트",
                        "수집시각": "2026-03-18 09:00:00",
                        "is_new": True,
                        "price_change": 500,
                    }
                ]

                with patch.object(
                    db, "count_disappeared_articles_for_targets", return_value=2
                ):
                    widget.set_data(sample_data)

                total_label = getattr(widget.total_card, "_value_label", None)
                self.assertIsNotNone(total_label)
                assert total_label is not None
                self.assertEqual(total_label.text(), "1")

                widget.set_data([])

                self.assertEqual(total_label.text(), "0")
                self.assertFalse(widget.empty_label.isHidden())
                self.assertIn("총 매물 0건", widget.trend_label.text())
                self.assertIsNone(widget._last_trade_chart_sig)
                self.assertIsNone(widget._last_price_chart_sig)
            finally:
                db.close()
                widget.deleteLater()
                self._qt_app.processEvents()

    def test_dashboard_hides_trend_frame_when_setting_disabled(self):
        from src.core.database import ComplexDatabase
        from src.ui.widgets.dashboard import DashboardWidget

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "dashboard_trend_visibility.db"))

            def _settings_get(key, default=None):
                if key == "show_trend_analysis":
                    return False
                return default

            with patch(
                "src.ui.widgets.dashboard.settings.get", side_effect=_settings_get
            ):
                widget = DashboardWidget(db)
                widget.refresh()

            self.assertTrue(widget.trend_frame.isHidden())

            db.close()
            widget.deleteLater()
            self._qt_app.processEvents()

    def test_dashboard_monthly_price_distribution_uses_rent_metric(self):
        from src.core.database import ComplexDatabase
        from src.ui.widgets.dashboard import DashboardWidget

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "dashboard_monthly_metric.db"))
            widget = DashboardWidget(db)
            try:
                widget.set_data(
                    [
                        {
                            "단지명": "월세단지",
                            "단지ID": "50101",
                            "매물ID": "M1",
                            "거래유형": "월세",
                            "매매가": "",
                            "보증금": "1억",
                            "월세": "80",
                            "면적(평)": 20.0,
                            "층/방향": "10층",
                            "타입/특징": "테스트",
                            "수집시각": "2026-03-18 09:00:00",
                        }
                    ]
                )
                snapshot = widget._build_stats_snapshot()
                self.assertEqual(snapshot["prices"], [0.008])
            finally:
                db.close()
                widget.deleteLater()
                self._qt_app.processEvents()

    def test_dialogs_instantiation(self):
        from src.ui.dialogs import (
            AdvancedFilterDialog,
            KeywordSearchDialog,
            URLBatchDialog,
        )

        d1 = URLBatchDialog()
        d2 = AdvancedFilterDialog()
        d3 = KeywordSearchDialog()
        d1.deleteLater()
        d2.deleteLater()
        d3.deleteLater()
        self._qt_app.processEvents()

    def test_url_batch_dialog_unverified_defaults_unchecked(self):
        from unittest.mock import MagicMock

        from PySide6.QtWidgets import QCheckBox

        from src.ui.dialogs.batch import URLBatchDialog

        fallback = MagicMock()
        fallback.fetch_complex_name.return_value = ""

        with (
            patch(
                "src.ui.dialogs.batch.NaverURLParser.extract_from_text",
                return_value=[("URL", "11111"), ("ID", "22222")],
            ),
            patch(
                "src.ui.dialogs.batch.NaverURLParser.fetch_complex_name",
                side_effect=["단지_11111", "검증단지"],
            ),
            # 1차 조회 뒤 도는 브라우저 폴백까지 막아야 결과가 고정된다.
            # 모의하지 않으면 실제 조회가 타이밍에 따라 미확인 행을 확인됨으로 바꾼다.
            patch(
                "src.ui.dialogs.batch.NaverURLParser.create_article_browser_fallback",
                return_value=fallback,
            ),
        ):
            dlg = URLBatchDialog()
            dlg.input_text.setPlainText("dummy")
            dlg._parse_urls()
            for _ in range(60):
                self._qt_app.processEvents()
                if not dlg._parsing:
                    break
                time.sleep(0.01)

            chk_unknown = dlg.result_table.cellWidget(0, 0)
            chk_verified = dlg.result_table.cellWidget(1, 0)
            assert isinstance(chk_unknown, QCheckBox)
            assert isinstance(chk_verified, QCheckBox)
            self.assertFalse(chk_unknown.isChecked())
            self.assertTrue(chk_verified.isChecked())

            dlg.deleteLater()
            self._qt_app.processEvents()

    def test_url_batch_dialog_placeholder_and_get_urls_follow_current_family_rules(
        self,
    ):
        from src.ui.dialogs.batch import URLBatchDialog

        dlg = URLBatchDialog()
        placeholder = dlg.input_text.placeholderText()
        self.assertIn("https://new.land.naver.com/complexes/102378", placeholder)
        self.assertIn("https://fin.land.naver.com/articles/2539123450", placeholder)
        self.assertIn("https://fin.land.naver.com/complexes/111515", placeholder)
        dlg._selected_complexes = [
            ("테스트단지", "102378"),
            ("빌라단지", "202020", "VL"),
        ]
        self.assertEqual(
            dlg.get_urls(),
            [
                "https://fin.land.naver.com/complexes/102378?tab=article",
                "https://fin.land.naver.com/complexes/202020?tab=article&isVilla=true",
            ],
        )
        dlg.deleteLater()
        self._qt_app.processEvents()

    def test_url_batch_dialog_cancel_restores_button_state(self):
        from src.ui.dialogs.batch import URLBatchDialog

        def _slow_fetch(cid, asset_type="APT", cancel_checker=None):
            # give event loop time to click cancel
            for _ in range(20):
                if callable(cancel_checker) and cancel_checker():
                    raise Exception("cancelled")
                time.sleep(0.01)
            return f"단지_{cid}"

        with (
            patch(
                "src.ui.dialogs.batch.NaverURLParser.extract_from_text",
                return_value=[("URL", "11111"), ("ID", "22222")],
            ),
            patch(
                "src.ui.dialogs.batch.NaverURLParser.fetch_complex_name",
                side_effect=_slow_fetch,
            ),
        ):
            dlg = URLBatchDialog()
            dlg.input_text.setPlainText("dummy")
            dlg._parse_urls()
            self.assertTrue(dlg._parsing)
            dlg._cancel_lookup()

            for _ in range(120):
                self._qt_app.processEvents()
                if not dlg._parsing:
                    break
                time.sleep(0.01)

            self.assertFalse(dlg._parsing)
            self.assertTrue(dlg.btn_parse.isEnabled())
            self.assertFalse(dlg.btn_cancel.isEnabled())

            dlg.deleteLater()
            self._qt_app.processEvents()

    def test_url_batch_dialog_ignores_stale_lookup_generation_progress(self):
        from src.ui.dialogs.batch import URLBatchDialog

        dlg = URLBatchDialog()
        try:
            dlg._prepare_rows([("URL", "22222", "APT")])
            dlg._lookup_generation = 2

            dlg._on_lookup_progress_for_generation(
                1,
                0,
                1,
                "11111",
                "이전단지",
                True,
                "APT",
                "stale",
            )

            cid_item = dlg.result_table.item(0, 1)
            name_item = dlg.result_table.item(0, 2)
            assert cid_item is not None
            assert name_item is not None
            self.assertEqual(cid_item.text(), "22222")
            self.assertEqual(name_item.text(), "단지_22222")

            dlg._on_lookup_progress_for_generation(
                2,
                0,
                1,
                "22222",
                "현재단지",
                True,
                "APT",
                "current",
            )

            cid_item = dlg.result_table.item(0, 1)
            name_item = dlg.result_table.item(0, 2)
            assert cid_item is not None
            assert name_item is not None
            self.assertEqual(cid_item.text(), "22222")
            self.assertEqual(name_item.text(), "현재단지")
        finally:
            dlg.deleteLater()
            self._qt_app.processEvents()

    def test_url_batch_dialog_resolves_article_only_url(self):
        from PySide6.QtWidgets import QCheckBox

        from src.ui.dialogs.batch import URLBatchDialog

        article_entry = {
            "source": "매물 URL에서 추출",
            "complex_id": "",
            "asset_type": "APT",
            "article_id": "2513105556",
            "url": "https://fin.land.naver.com/articles/2513105556",
            "needs_article_lookup": True,
        }

        with (
            patch(
                "src.ui.dialogs.batch.NaverURLParser.extract_from_text",
                return_value=[article_entry],
            ),
            patch(
                "src.ui.dialogs.batch.NaverURLParser.resolve_article_complex",
                return_value={
                    "source": "fin_article",
                    "complex_id": "102378",
                    "asset_type": "APT",
                    "article_id": "2513105556",
                    "url": "https://fin.land.naver.com/articles/2513105556",
                },
            ),
            patch(
                "src.ui.dialogs.batch.NaverURLParser.fetch_complex_name",
                return_value="검증단지",
            ),
        ):
            dlg = URLBatchDialog()
            dlg.input_text.setPlainText(
                "https://fin.land.naver.com/articles/2513105556"
            )
            dlg._parse_urls()
            for _ in range(80):
                self._qt_app.processEvents()
                if not dlg._parsing:
                    break
                time.sleep(0.01)

            chk = dlg.result_table.cellWidget(0, 0)
            assert isinstance(chk, QCheckBox)
            self.assertTrue(chk.isChecked())
            cid_item = dlg.result_table.item(0, 1)
            name_item = dlg.result_table.item(0, 2)
            status_item = dlg.result_table.item(0, 3)
            self.assertIsNotNone(cid_item)
            self.assertIsNotNone(name_item)
            self.assertIsNotNone(status_item)
            assert cid_item is not None
            assert name_item is not None
            assert status_item is not None
            self.assertEqual(cid_item.text(), "102378")
            self.assertEqual(name_item.text(), "검증단지")
            self.assertIn("APT", status_item.text())

            dlg.deleteLater()
            self._qt_app.processEvents()

    def test_url_batch_dialog_leaves_failed_article_lookup_unchecked(self):
        from PySide6.QtWidgets import QCheckBox

        from src.ui.dialogs.batch import URLBatchDialog

        article_entry = {
            "source": "매물 URL에서 추출",
            "complex_id": "",
            "asset_type": "APT",
            "article_id": "2513105556",
            "url": "https://fin.land.naver.com/articles/2513105556",
            "needs_article_lookup": True,
        }

        with (
            patch(
                "src.ui.dialogs.batch.NaverURLParser.extract_from_text",
                return_value=[article_entry],
            ),
            patch(
                "src.ui.dialogs.batch.NaverURLParser.resolve_article_complex",
                return_value={},
            ),
            patch(
                "src.ui.dialogs.batch.NaverURLParser.fetch_complex_name"
            ) as mock_fetch_name,
        ):
            dlg = URLBatchDialog()
            dlg.input_text.setPlainText(
                "https://fin.land.naver.com/articles/2513105556"
            )
            dlg._parse_urls()
            for _ in range(80):
                self._qt_app.processEvents()
                if not dlg._parsing:
                    break
                time.sleep(0.01)

            chk = dlg.result_table.cellWidget(0, 0)
            assert isinstance(chk, QCheckBox)
            self.assertFalse(chk.isChecked())
            status_item = dlg.result_table.item(0, 3)
            self.assertIsNotNone(status_item)
            assert status_item is not None
            self.assertIn("단지를 찾지 못함", status_item.text())
            mock_fetch_name.assert_not_called()

            dlg.deleteLater()
            self._qt_app.processEvents()

    def test_name_lookup_worker_reuses_article_browser_fallback_session(self):
        from src.ui.dialogs.batch import _NameLookupWorker

        class _Fallback:
            def __init__(self):
                self.calls = []
                self.closed = False

            def resolve(
                self, article_id, *, cancel_checker=None, fallback_asset_type="APT"
            ):
                self.calls.append((article_id, fallback_asset_type))
                return {
                    "source": "injected:browser_fallback",
                    "complex_id": f"10{len(self.calls)}",
                    "asset_type": fallback_asset_type,
                    "article_id": article_id,
                    "url": f"https://fin.land.naver.com/articles/{article_id}",
                }

            def close(self):
                self.closed = True

        fallback = _Fallback()
        entries = [
            {
                "source": "매물 URL에서 추출",
                "complex_id": "",
                "asset_type": "APT",
                "article_id": "2513105556",
                "needs_article_lookup": True,
            },
            {
                "source": "매물 URL에서 추출",
                "complex_id": "",
                "asset_type": "VL",
                "article_id": "2513105557",
                "needs_article_lookup": True,
            },
        ]
        worker = _NameLookupWorker(entries)
        progress = []
        worker.progress.connect(lambda *args: progress.append(args))

        with (
            patch(
                "src.ui.dialogs.batch.NaverURLParser._fetch_article_lookup_impl",
                side_effect=OSError("down"),
            ),
            patch(
                "src.ui.dialogs.batch.NaverURLParser.create_article_browser_fallback",
                return_value=fallback,
            ) as mock_create,
            patch(
                "src.ui.dialogs.batch.NaverURLParser.fetch_complex_name",
                side_effect=lambda cid, **_kwargs: f"단지_{cid}",
            ),
        ):
            worker.run()

        mock_create.assert_called_once()
        self.assertEqual(fallback.calls, [("2513105556", "APT"), ("2513105557", "VL")])
        self.assertTrue(fallback.closed)
        self.assertEqual(len(progress), 2)
        self.assertEqual(progress[0][2], "101")
        self.assertEqual(progress[1][2], "102")

    def test_crawler_tab_batch_render_smoke(self):
        from PySide6.QtWidgets import QLabel

        from src.core.database import ComplexDatabase
        from src.ui.widgets.crawler_tab import CrawlerTab

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "test_ui_batch.db"))
            tab = CrawlerTab(db)
            sample = [
                {
                    "단지명": "A단지",
                    "단지ID": "11111",
                    "거래유형": "매매",
                    "매매가": "10억",
                    "보증금": "",
                    "월세": "",
                    "면적(평)": 34.0,
                    "평당가_표시": "2,941만/평",
                    "층/방향": "10/20층 남향",
                    "타입/특징": "올수리",
                    "매물ID": "A1",
                    "수집시각": "2026-02-16 10:00:00",
                },
                {
                    "단지명": "B단지",
                    "단지ID": "22222",
                    "거래유형": "전세",
                    "매매가": "",
                    "보증금": "5억",
                    "월세": "",
                    "면적(평)": 25.0,
                    "평당가_표시": "2,000만/평",
                    "층/방향": "5/15층 동향",
                    "타입/특징": "역세권",
                    "매물ID": "B1",
                    "수집시각": "2026-02-16 10:00:01",
                },
            ]

            tab._on_items_batch(sample)
            self.assertEqual(tab.result_table.rowCount(), 2)
            self.assertEqual(len(tab.collected_data), 2)

            tab._update_stats_ui(
                {
                    "total_found": 2,
                    "filtered_out": 0,
                    "cache_hits": 0,
                    "by_trade_type": {"매매": 1, "전세": 1, "월세": 0},
                }
            )
            total_value = tab.summary_card.total_widget.findChild(QLabel, "value")
            self.assertIsNotNone(total_value)
            assert total_value is not None
            self.assertEqual(total_value.text(), "2건")

            db.close()
            tab.deleteLater()
            self._qt_app.processEvents()

    def test_database_migration_creates_alert_log_table(self):
        from src.core.database import ComplexDatabase

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "migration_check.db"))
            conn = db._pool.get_connection()
            try:
                row = (
                    conn.cursor()
                    .execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name='article_alert_log'"
                    )
                    .fetchone()
                )
            finally:
                db._pool.return_connection(conn)

            self.assertIsNotNone(row)
            db.close()
