"""E2: 보이는 목록 내보내기가 화면과 일치하는지 검증한다.

URL이 있는 행은 URL로, URL이 없는 행은 화면 표시 6종(단지명·거래유형·자산유형·
층/방향·타입/특징·수집시각) 지문으로 맞춘다. ISSUE-001: 빈 URL + 정렬·숨김
조합에서도 보이는 행의 항목이 저장되어야 한다.
"""

import unittest

import src.ui.widgets.crawler_tab_parts.io_actions as io_mod
from src.ui.widgets.crawler_tab_parts.io_actions import CrawlerTabIOActionsMixin
from src.utils.helpers import get_article_url as real_get_article_url

io_mod.get_article_url = real_get_article_url

COL_COMPLEX = 0
COL_TRADE = 1
COL_AREA = 3
COL_FLOOR = 5
COL_FEATURE = 6
COL_ASSET_TYPE = 10
COL_COLLECTED_AT = 14
COL_URL = 16


class _Cell:
    def __init__(self, text):
        self._text = text

    def text(self):
        return self._text


class _Table:
    COL_URL = COL_URL
    COL_COMPLEX = COL_COMPLEX
    COL_TRADE = COL_TRADE
    COL_ASSET_TYPE = COL_ASSET_TYPE
    COL_FLOOR = COL_FLOOR
    COL_FEATURE = COL_FEATURE
    COL_COLLECTED_AT = COL_COLLECTED_AT

    def __init__(self, rows, hidden=()):
        # rows: [{col_index: text}] — 화면에 보이는 그대로.
        self._rows = list(rows)
        self._hidden = set(hidden)

    def rowCount(self):
        return len(self._rows)

    def isRowHidden(self, row):
        return row in self._hidden

    def item(self, row, col):
        return _Cell(self._rows[row].get(col, ""))


def _row_for(item):
    url = real_get_article_url(
        item.get("단지ID", ""), item.get("매물ID", ""), item.get("자산유형", "APT")
    )
    return {
        COL_COMPLEX: str(item.get("단지명", "")),
        COL_TRADE: str(item.get("거래유형", "")),
        COL_ASSET_TYPE: str(item.get("자산유형", "")),
        COL_FLOOR: str(item.get("층/방향", "")),
        COL_FEATURE: str(item.get("타입/특징", "")),
        COL_COLLECTED_AT: str(item.get("수집시각", "")),
        COL_URL: url,
    }


class _Stub(CrawlerTabIOActionsMixin):
    COL_URL = COL_URL
    COL_COMPLEX = COL_COMPLEX
    COL_TRADE = COL_TRADE
    COL_ASSET_TYPE = COL_ASSET_TYPE
    COL_FLOOR = COL_FLOOR
    COL_FEATURE = COL_FEATURE
    COL_COLLECTED_AT = COL_COLLECTED_AT

    def __init__(self, items, rows, hidden=(), compact=False, card_data=None):
        self.collected_data = list(items)
        self._compact_duplicates = compact
        self._compact_rows_data = list(items) if compact else []
        self.result_table = _Table(rows, hidden)
        self.view_mode = "card" if card_data is not None else "table"
        self.card_view = None
        if card_data is not None:
            from types import SimpleNamespace

            self.card_view = SimpleNamespace(_filtered_data=list(card_data))

    def _decorate_favorite_state(self, items):
        return [dict(item) for item in items]

    def _apply_advanced_filter_items(self, items):
        return list(items)


def _item(cid, aid, asset="APT", extra=None):
    item = {
        "단지ID": cid,
        "매물ID": aid,
        "자산유형": asset,
        "단지명": f"단지{cid or aid}",
        "거래유형": "매매",
        "층/방향": "10층 남향",
        "타입/특징": "역세권",
        "수집시각": "2026-12-12 10:00:00",
    }
    if extra:
        item.update(extra)
    return item


def _visible(stub):
    return CrawlerTabIOActionsMixin._visible_export_items(stub)


class TestVisibleExport(unittest.TestCase):
    def test_all_hidden_returns_empty(self):
        items = [_item("1", "a"), _item("2", "b")]
        stub = _Stub(items, [_row_for(i) for i in items], hidden=(0, 1))
        self.assertEqual(_visible(stub), [])

    def test_visible_rows_follow_table_order(self):
        items = [_item("1", "a"), _item("2", "b"), _item("3", "c")]
        rows = [_row_for(items[2]), _row_for(items[0])]
        stub = _Stub(items, rows, hidden=())
        got = _visible(stub)
        self.assertEqual([g["매물ID"] for g in got], ["c", "a"])

    def test_duplicate_urls_export_each_row(self):
        items = [_item("1", "a"), _item("1", "a")]
        rows = [_row_for(items[0]), _row_for(items[1])]
        stub = _Stub(items, rows, hidden=())
        self.assertEqual(len(_visible(stub)), 2)

    def test_empty_urls_match_by_fingerprint_after_sort_and_hide(self):
        # ISSUE-001: 화면 순서 [B행, A행]에서 A행을 숨기면 보이는 B가 저장되어야 한다.
        a = _item("", "", extra={"단지명": "A단지", "타입/특징": "한강뷰"})
        b = _item("", "", extra={"단지명": "B단지", "타입/특징": "역세권"})
        stub = _Stub([a, b], [_row_for(b), _row_for(a)], hidden=(1,))
        got = _visible(stub)
        self.assertEqual([g["단지명"] for g in got], ["B단지"])

    def test_empty_urls_match_in_order_without_fallback(self):
        items = [
            _item("", "", extra={"단지명": "첫째", "타입/특징": "한강뷰"}),
            _item("", "", extra={"단지명": "둘째", "타입/특징": "역세권"}),
        ]
        stub = _Stub(items, [_row_for(i) for i in items], hidden=())
        got = _visible(stub)
        self.assertEqual([g["단지명"] for g in got], ["첫째", "둘째"])

    def test_unmatched_row_is_skipped(self):
        items = [_item("1", "a")]
        stub = _Stub(
            items,
            [{**_row_for(items[0]), COL_URL: "https://fin.land.naver.com/articles/999"}],
            hidden=(),
        )
        self.assertEqual(_visible(stub), [])

    def test_fully_empty_rows_are_skipped(self):
        items = [{"단지ID": "", "매물ID": ""}]
        stub = _Stub(items, [{COL_URL: ""}], hidden=())
        self.assertEqual(_visible(stub), [])

    def test_card_mode_uses_filtered_cards(self):
        items = [_item("1", "a"), _item("2", "b")]
        rows = [_row_for(i) for i in items]
        stub = _Stub(items, rows, card_data=[_item("2", "b")])
        got = _visible(stub)
        self.assertEqual([g["매물ID"] for g in got], ["b"])

    def test_zero_rows_returns_empty_despite_source_items(self):
        # R8: 렌더 전이라 표 행이 0개인데 데이터가 있어도 화면에 보이는 것은
        # 없으므로 빈 목록을 반환한다. 호출자는 "조건에 맞는 매물이 없습니다".
        items = [_item("1", "a"), _item("2", "b")]
        stub = _Stub(items, [], hidden=())
        self.assertEqual(_visible(stub), [])

    def test_card_mode_with_compact_uses_card_filtered_data(self):
        # R8: 카드 보기 + 묶기 + 고급 필터 조합에서도 카드의 필터 결과가
        # 그대로 저장된다. 표 행이 따로 있어도 카드 목록을 덮어쓰지 않는다.
        items = [_item("1", "a"), _item("2", "b"), _item("3", "c")]
        rows = [_row_for(i) for i in items]
        stub = _Stub(items, rows, compact=True, card_data=[_item("3", "c")])
        got = _visible(stub)
        self.assertEqual([g["매물ID"] for g in got], ["c"])


if __name__ == "__main__":
    unittest.main()
