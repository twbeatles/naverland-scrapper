"""E1: fin 구역 상한·커서 누락이 부분 탐색으로 기록되는지 검증한다."""

import asyncio
import unittest
from types import SimpleNamespace

from src.core.engines.playwright_parts.geo_mode_parts.fin_markers import (
    PlaywrightGeoFinMarkerMixin,
)


def _bounded_payload(*, has_next, last_info, count_key="dealCount"):
    return {
        "isSuccess": True,
        "detailCode": "success",
        "result": {
            "seed": "s",
            "lastInfo": last_info,
            "hasNextPage": has_next,
            "totalCount": 1,
            "list": [
                {
                    "type": "COMPLEX",
                    "complex": {
                        "complexInfo": {
                            "complexNumber": "1",
                            "name": "단지1",
                            "type": "A01",
                            "address": {"coordinates": {}},
                        },
                        "articleCountInfoDto": {count_key: 5},
                    },
                }
            ],
        },
    }


class _Harness(PlaywrightGeoFinMarkerMixin):
    FIN_GEO_MAX_PAGES = 2
    FIN_GEO_PAGE_DELAY_SEC = 0.0

    def __init__(self, pages):
        self._pages = list(pages)
        self.thread = SimpleNamespace(
            stats={},
            include_pre_sale_rights=False,
            logs=[],
            incomplete=[],
        )
        self.thread._should_stop = lambda: False

        def _mark(reason, detail=""):
            self.thread.incomplete.append((reason, detail))
            self.thread.stats["geo_incomplete"] = True

        self.thread._mark_geo_incomplete = _mark
        self.thread.log = lambda msg, level=20: self.thread.logs.append((msg, level))
        self.thread.emit_stats = lambda: None

    async def _fin_fetch(self, *args, **kwargs):
        import json

        return 200, json.dumps(self._pages.pop(0))

    def _ingest_normalized_markers(self, discovered, markers, *, asset_type="APT"):
        for marker in markers:
            discovered[str(marker.get("complex_id"))] = dict(marker)
        return len(markers)


def _run(coro):
    return asyncio.run(coro)


class TestGeoTruncation(unittest.TestCase):
    def test_page_cap_marks_partial_and_keeps_markers(self):
        full_page = _bounded_payload(has_next=True, last_info=["c1"])
        harness = _Harness([full_page, full_page])
        discovered: dict = {}
        ok, added = _run(
            harness._fetch_fin_bounded_complexes(
                discovered, asset_type="APT", trade_type="매매",
                lat=37.5, lon=127.0, zoom=15,
            )
        )
        self.assertTrue(ok)
        self.assertGreater(added, 0)
        self.assertTrue(discovered)
        self.assertIn(
            ("fin_page_cap", "APT/매매"), harness.thread.incomplete
        )
        scopes = harness.thread.stats.get("geo_truncated_scopes") or []
        self.assertEqual(len(scopes), 1)
        self.assertEqual(scopes[0]["reason"], "fin_page_cap")

    def test_cursor_missing_marks_partial_and_keeps_markers(self):
        bad_page = _bounded_payload(
            has_next=True, last_info=[], count_key="leaseDepositCount"
        )
        harness = _Harness([bad_page])
        discovered: dict = {}
        ok, added = _run(
            harness._fetch_fin_bounded_complexes(
                discovered, asset_type="VL", trade_type="전세",
                lat=37.5, lon=127.0, zoom=15,
            )
        )
        self.assertTrue(ok)
        self.assertGreater(added, 0)
        self.assertTrue(discovered)
        self.assertIn(
            ("fin_cursor_missing", "VL/전세"), harness.thread.incomplete
        )

    def test_clean_finish_does_not_mark_partial(self):
        last_page = _bounded_payload(has_next=False, last_info=[])
        harness = _Harness([last_page])
        discovered: dict = {}
        ok, added = _run(
            harness._fetch_fin_bounded_complexes(
                discovered, asset_type="APT", trade_type="매매",
                lat=37.5, lon=127.0, zoom=15,
            )
        )
        self.assertTrue(ok)
        self.assertEqual(harness.thread.incomplete, [])


if __name__ == "__main__":
    unittest.main()
