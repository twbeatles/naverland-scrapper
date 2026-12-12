"""E3: 종료 상태 문구가 저장 결과(부분·중단·캐시·저장 실패·확정 0건)를 구분하는지 검증한다."""

import unittest

from src.ui.widgets.crawler_tab_parts.crawl_control_parts.finish import (
    CrawlerTabFinishMixin,
)


class _Harness(CrawlerTabFinishMixin):
    pass


class TestFinishStatusText(unittest.TestCase):
    def setUp(self):
        self.h = _Harness()

    def test_stopped(self):
        text = self.h._build_finish_status_text(12, stopped=True)
        self.assertIn("중지", text)
        self.assertIn("12건", text)

    def test_partial_mentions_stats_kept(self):
        text = self.h._build_finish_status_text(7, incomplete=True)
        self.assertIn("일부", text)
        self.assertIn("7건", text)
        self.assertIn("기존 전체 통계는 유지", text)

    def test_save_failure_is_explicit(self):
        text = self.h._build_finish_status_text(
            5, incomplete=True, snapshot_save_failed=True
        )
        self.assertIn("저장에 실패", text)
        text = self.h._build_finish_status_text(5, snapshot_save_failed=True)
        self.assertIn("저장에 실패", text)

    def test_confirmed_zero_vs_blocked_zero(self):
        plain = self.h._build_finish_status_text(0)
        self.assertIn("조건에 맞는 매물이 없습니다", plain)
        self.assertNotIn("유지", plain)
        blocked = self.h._build_finish_status_text(
            0, snapshot_reason="캐시 결과가 포함되어 기존 전체 통계를 유지합니다."
        )
        self.assertIn("조건에 맞는 매물이 없습니다", blocked)
        self.assertIn("캐시", blocked)

    def test_cache_complete_mentions_freshness(self):
        text = self.h._build_finish_status_text(
            9,
            snapshot_reason="캐시 결과가 포함되어 기존 전체 통계를 유지합니다.",
            cache_hit=True,
        )
        self.assertIn("9건", text)
        self.assertIn("캐시", text)
        self.assertIn("유지", text)

    def test_clean_complete(self):
        text = self.h._build_finish_status_text(9)
        self.assertIn("9건", text)
        self.assertNotIn("유지", text)


if __name__ == "__main__":
    unittest.main()
