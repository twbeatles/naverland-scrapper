"""대시보드 집계·저장 매물 요약·표시 도우미 회귀 테스트."""

import builtins
import dis
import os
import tempfile
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from src.core.database import ComplexDatabase
from src.core.services.listing_summary import (
    price_change_of,
    stored_rows_to_items,
    summarize_listings,
)
from src.ui.dialogs.settings import AlertSettingDialog
from src.ui.widgets.cards import ArticleCard
from src.ui.widgets.crawler_tab import CrawlerTab
from src.ui.widgets.dashboard import DashboardWidget
from src.utils.helpers import DateTimeHelper


def _item(trade, amount, area=20.0, cid="1", **extra):
    item = {"단지명": f"단지{cid}", "단지ID": cid, "거래유형": trade, "면적(평)": area}
    if trade == "월세":
        item.update({"보증금": "1억", "월세": amount})
    else:
        item["매매가" if trade == "매매" else "보증금"] = amount
    item.update(extra)
    return item


def _cell(table, column):
    return table.item(0, column).text()


class ListingSummaryTests(unittest.TestCase):
    def test_trade_types_are_not_mixed_and_rent_uses_monthly_amount(self):
        by_trade, _ = summarize_listings(
            [
                _item("매매", "10억"),
                _item("매매", "20억"),
                _item("매매", "90억"),
                _item("전세", "6억"),
                _item("월세", "250만"),
            ]
        )
        sale = by_trade["매매"]
        self.assertEqual(
            (sale.count, sale.low, sale.mid, sale.high), (3, 100000, 200000, 900000)
        )
        self.assertEqual(by_trade["전세"].mid, 60000)
        self.assertEqual(by_trade["월세"].mid, 250)

    def test_jeonse_ratio_compares_per_pyeong_and_orders_by_count(self):
        _, complexes = summarize_listings(
            [
                _item("매매", "20억", area=40, cid="a"),
                _item("전세", "5억", area=20, cid="a", price_change=-500),
                _item("매매", "9억", cid="b"),
            ]
        )
        self.assertEqual([c.complex_id for c in complexes], ["a", "b"])
        self.assertAlmostEqual(complexes[0].jeonse_ratio or 0, 50.0)
        self.assertEqual(complexes[0].price_down, 1)
        self.assertIsNone(complexes[1].jeonse_ratio)

    def test_missing_price_or_area_does_not_distort_summary(self):
        by_trade, _ = summarize_listings(
            [_item("매매", ""), _item("매매", "10억", area=0), _item("기타", "1억")]
        )
        sale = by_trade["매매"]
        self.assertEqual((sale.count, sale.prices, sale.per_pyeong), (2, [100000], []))

    def test_price_change_accepts_text_and_numbers(self):
        self.assertEqual(price_change_of({"price_change": "-3,000만"}), -3000)
        self.assertEqual(price_change_of({"price_change": 500}), 500)
        self.assertEqual(price_change_of({}), 0)

    def test_stored_rows_split_rent_and_mark_only_later_arrivals_new(self):
        base = {
            "complex_id": "1",
            "complex_name": "단지",
            "asset_type": "APT",
            "trade_type": "월세",
            "price_text": "1억/250만",
            "area_pyeong": 20,
            "price_change": 0,
            "last_seen": "2026-12-20",
        }
        old = {**base, "article_id": "old", "first_seen": "2026-12-01"}
        new = {**base, "article_id": "new", "first_seen": "2026-12-20"}
        items = stored_rows_to_items([old, new])
        self.assertEqual((items[0]["보증금"], items[0]["월세"]), ("1억", "250만"))
        self.assertEqual([i["is_new"] for i in items], [False, True])
        # 첫 수집뿐이면 전부 신규로 부풀리지 않는다.
        self.assertFalse(stored_rows_to_items([new])[0]["is_new"])


class DisplayHelperTests(unittest.TestCase):
    def test_floor_category_reads_listing_api_format(self):
        cases = {
            "2/29층 동향": "low",
            "10/20": "mid",
            "33/35 남서향": "high",
            "저/25 남향": "low",
            "중/25": "mid",
            "고/25": "high",
            "B1/5": "low",
            "5층 남향": "mid",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(CrawlerTab._floor_category(text), expected)

    def test_utc_timestamp_is_shown_in_local_time(self):
        expected = (
            datetime(2026, 12, 22, 22, 35, tzinfo=timezone.utc)
            .astimezone()
            .strftime("%Y-%m-%d %H:%M")
        )
        self.assertEqual(DateTimeHelper.utc_to_local("2026-12-22 22:35:10"), expected)
        self.assertEqual(DateTimeHelper.utc_to_local("2026-12-22"), "2026-12-22")
        self.assertEqual(DateTimeHelper.utc_to_local(None), "")
        self.assertEqual(DateTimeHelper.utc_to_local("알 수 없는 시각"), "알 수 없는 시각")


class ReboundMixinGlobalsTests(unittest.TestCase):
    """mixin 메서드는 파사드 모듈 전역으로 옮겨지므로, 거기 없는 이름은 누를 때 터진다."""

    def test_rebound_methods_only_use_names_visible_at_runtime(self):
        from src.core.engines.playwright_engine import PlaywrightCrawlerEngine
        from src.ui.app import RealEstateApp
        from src.ui.widgets.geo_crawler_tab import GeoCrawlerTab

        def codes(code):
            yield code
            for const in code.co_consts:
                if isinstance(const, types.CodeType):
                    yield from codes(const)

        missing = set()
        for cls in (
            RealEstateApp,
            CrawlerTab,
            GeoCrawlerTab,
            PlaywrightCrawlerEngine,
        ):
            for name, value in vars(cls).items():
                func = getattr(value, "__func__", value)
                if not isinstance(func, types.FunctionType):
                    continue
                for code in codes(func.__code__):
                    for op in dis.get_instructions(code):
                        if (
                            op.opname == "LOAD_GLOBAL"
                            and op.argval not in func.__globals__
                            and not hasattr(builtins, op.argval)
                        ):
                            missing.add(f"{cls.__name__}.{name}: {op.argval}")
        self.assertEqual(missing, set())


class DashboardAndCardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_dashboard_falls_back_to_stored_listings(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(str(Path(tmp) / "t.db"))
            widget = None
            try:
                widget = DashboardWidget(db)
                widget.set_data([])
                self.assertFalse(widget.empty_label.isHidden())
                db.upsert_article_history_bulk(
                    [
                        dict(
                            article_id="A1",
                            complex_id="1",
                            complex_name="단지",
                            trade_type="매매",
                            price=100000,
                            price_text="10억",
                            area=25,
                            floor="3/10",
                            feature="",
                            last_price=100000,
                            asset_type="APT",
                        )
                    ]
                )
                widget.set_data([])
                self.assertTrue(widget.empty_label.isHidden())
                self.assertIn("저장된 기록", widget._subtitle.text())
                self.assertEqual(_cell(widget.trade_table, 3), "10억")
                self.assertEqual(_cell(widget.complex_table, 0), "단지")
                widget.set_data([_item("전세", "6억")])
                self.assertIn("방금 수집한", widget._subtitle.text())
                self.assertEqual(widget.price_trade_combo.currentText(), "전세")
            finally:
                if widget is not None:
                    widget.deleteLater()
                db.close()

    def test_stored_results_load_and_favorite_from_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(str(Path(tmp) / "t.db"))
            tab = CrawlerTab(db)
            try:
                self.assertFalse(tab._can_show_stored_results())
                db.upsert_article_history_bulk(
                    [
                        dict(
                            article_id=f"A{cid}",
                            complex_id=cid,
                            complex_name=f"단지{cid}",
                            trade_type="매매",
                            price=100000,
                            price_text="10억",
                            area=25,
                            floor="3/10",
                            feature="올수리",
                            last_price=100000,
                            asset_type="APT",
                        )
                        for cid in ("1", "2")
                    ]
                )
                tab._update_result_empty_state()
                button = tab.result_empty.action_button
                assert button is not None
                self.assertFalse(button.isHidden())
                tab._add_row("단지2", "2", "APT")
                tab._load_stored_results()
                # 목록에 담은 단지만 불러오고, 저장·필터에 쓰는 원본도 채운다.
                self.assertEqual(tab.result_table.rowCount(), 1)
                self.assertEqual(tab.collected_data[0]["매물ID"], "A2")
                self.assertEqual(_cell(tab.result_table, tab.COL_FLOOR), "3/10")
                self.assertEqual(len(tab._export_items_for_scope("visible")), 1)
                self.assertTrue(tab.btn_save.isEnabled())
                self.assertIn("저장된 기록", tab.lbl_run_summary_notes.text())

                toggled = []
                tab.card_view.favorite_toggled.connect(lambda *a: toggled.append(a))
                tab._on_result_cell_clicked(0, tab.COL_FAVORITE)
                self.assertEqual(toggled, [("A2", "2", "APT", True)])
                key = ("APT", "A2", "2")
                for compact in (False, True):
                    tab._compact_duplicates = compact
                    tab._rebuild_result_views_from_collected_data()
                    for keys, star in ((set(), "☆"), ({key}, "★")):
                        # 메인 창과 같은 순서: 키를 먼저 바꾸고 화면을 갱신한다.
                        tab.favorite_keys_provider = lambda keys=keys: set(keys)
                        tab._update_favorite_state_for_key(key, bool(keys))
                        self.assertEqual(
                            _cell(tab.result_table, tab.COL_FAVORITE), star
                        )
                tab._on_result_cell_clicked(0, tab.COL_FAVORITE)
                self.assertEqual(toggled[-1], ("A2", "2", "APT", False))
            finally:
                tab.deleteLater()
                db.close()

    def test_alert_dialog_shows_price_in_eok_and_resets_for_rent(self):
        dialog = AlertSettingDialog()
        try:
            self.assertIn("10억", dialog.lbl_price_preview.text())
            dialog.spin_price_max.setValue(1_250_000)
            self.assertIn("125억", dialog.lbl_price_preview.text())
            dialog.combo_type.setCurrentText("월세")
            self.assertEqual(dialog.spin_price_max.value(), 300)
            self.assertIn("월세 기준", dialog.lbl_price_preview.text())
        finally:
            dialog.deleteLater()

    def test_card_opens_with_enter_key(self):
        card = ArticleCard(_item("매매", "10억", price_change=-3000))
        opened = []
        card.clicked.connect(opened.append)
        card.keyPressEvent(
            QKeyEvent(
                QEvent.Type.KeyPress,
                Qt.Key.Key_Return,
                Qt.KeyboardModifier.NoModifier,
            )
        )
        self.assertEqual(len(opened), 1)
        self.assertIn("매매", card.accessibleName())
        card.deleteLater()


if __name__ == "__main__":
    unittest.main()
