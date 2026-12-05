import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.core.cache import CrawlCache
from src.core.managers import (
    DEFAULT_SETTINGS,
    FilterPresetManager,
    RecentlyViewedManager,
    SearchHistoryManager,
    SettingsManager,
    _sanitize_settings_payload,
    get_settings,
    settings,
)


class TestCacheAndManagers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)

    def tearDown(self):
        SettingsManager.reset_for_tests()
        self.tmp.cleanup()

    def test_settings_manager_reset_for_tests_clears_singleton(self):
        settings_path = self.tmp_path / "settings.json"
        SettingsManager.reset_for_tests()
        with patch("src.utils.paths.get_settings_path", return_value=settings_path):
            first = SettingsManager()
            first.set("theme", "reset-test-theme")
            SettingsManager.reset_for_tests()
            if settings_path.exists():
                settings_path.unlink()
            second = SettingsManager()
            self.assertIsNot(first, second)
            self.assertEqual(second.get("theme"), DEFAULT_SETTINGS["theme"])
        SettingsManager.reset_for_tests()

    def test_settings_accessor_delegates_to_singleton(self):
        settings_path = self.tmp_path / "settings.json"
        SettingsManager.reset_for_tests()
        with patch("src.utils.paths.get_settings_path", return_value=settings_path):
            settings.set("theme", "accessor-theme")
            self.assertEqual(settings.get("theme"), "accessor-theme")
            self.assertEqual(get_settings().get("theme"), "accessor-theme")
            settings._settings = dict(DEFAULT_SETTINGS)
            self.assertEqual(get_settings().get("theme"), DEFAULT_SETTINGS["theme"])
        SettingsManager.reset_for_tests()

    def test_settings_accessor_save_delegates_without_error(self):
        settings_path = self.tmp_path / "settings.json"
        SettingsManager.reset_for_tests()
        with patch("src.utils.paths.get_settings_path", return_value=settings_path):
            settings.set("theme", "persist-theme")
            settings._save()
            self.assertTrue(settings_path.exists())
        SettingsManager.reset_for_tests()

    def test_settings_update_coalesces_rapid_file_writes(self):
        from src.core.managers_parts import settings_manager as manager_mod

        settings_path = self.tmp_path / "settings.json"
        SettingsManager.reset_for_tests()
        try:
            with (
                patch("src.utils.paths.get_settings_path", return_value=settings_path),
                patch.object(
                    manager_mod, "atomic_write_json", wraps=manager_mod.atomic_write_json
                ) as mock_write,
            ):
                for i in range(20):
                    settings.update({"crawl_speed": f"속도{i}"})
                self.assertEqual(settings.get("crawl_speed"), "속도19")
                self.assertLessEqual(mock_write.call_count, 2)
                settings.flush()
                self.assertTrue(settings_path.exists())
                stored = json.loads(settings_path.read_text(encoding="utf-8"))
                self.assertEqual(stored.get("crawl_speed"), "속도19")
        finally:
            SettingsManager.reset_for_tests()

    def test_crawl_cache_set_get_clear(self):
        cache_path = self.tmp_path / "crawl_cache.json"
        with patch("src.core.cache.CACHE_PATH", cache_path):
            cache = CrawlCache(ttl_minutes=30)
            cache.set("12345", "매매", [{"id": 1}])

            data = cache.get("12345", "매매")
            self.assertIsNotNone(data)
            if data is None:
                self.fail("cache data should not be None")
            self.assertEqual(data[0]["id"], 1)

            cache.clear()
            self.assertIsNone(cache.get("12345", "매매"))

    def test_crawl_cache_write_back_flush(self):
        cache_path = self.tmp_path / "crawl_cache.json"
        with patch("src.core.cache.CACHE_PATH", cache_path):
            cache = CrawlCache(
                ttl_minutes=30, write_back_interval_sec=999, max_entries=2000
            )
            with patch.object(cache, "_save", wraps=cache._save) as mock_save:
                for i in range(10):
                    cache.set(f"1{i}", "매매", [{"id": i}])
                self.assertEqual(mock_save.call_count, 0)
                cache.flush()
                self.assertEqual(mock_save.call_count, 1)
                self.assertTrue(cache_path.exists())

    def test_crawl_cache_legacy_items_compatibility(self):
        cache_path = self.tmp_path / "crawl_cache.json"
        legacy_payload = {
            "12345_매매": {
                "cached_at": datetime.now().isoformat(),
                "items": [{"id": 7}],
            }
        }
        cache_path.write_text(
            json.dumps(legacy_payload, ensure_ascii=False), encoding="utf-8"
        )

        with patch("src.core.cache.CACHE_PATH", cache_path):
            cache = CrawlCache(ttl_minutes=30)
            data = cache.get("12345", "매매")
            assert data is not None
            self.assertEqual(data[0]["id"], 7)

            cache.set("99999", "매매", [{"id": 9}])
            cache.flush()
            stored = json.loads(cache_path.read_text(encoding="utf-8"))
            self.assertIn("raw_items", stored["99999_매매"])
            self.assertNotIn("items", stored["99999_매매"])

    def test_settings_and_preset_and_history_managers(self):
        settings_path = self.tmp_path / "settings.json"
        presets_path = self.tmp_path / "presets.json"
        history_path = self.tmp_path / "search_history.json"

        with (
            patch("src.utils.paths.get_settings_path", return_value=settings_path),
            patch("src.utils.paths.get_presets_path", return_value=presets_path),
            patch("src.utils.paths.get_history_path", return_value=history_path),
        ):
            SettingsManager.reset_for_tests()
            settings = SettingsManager()
            settings.set("theme", "light")
            self.assertEqual(settings.get("theme"), "light")
            self.assertEqual(settings.get("history_batch_size"), 200)
            self.assertEqual(settings.get("cache_negative_ttl_minutes"), 5)
            self.assertEqual(settings.get("result_filter_debounce_ms"), 220)
            self.assertEqual(settings.get("max_log_lines"), 1500)
            self.assertEqual(settings.get("playwright_response_drain_timeout_ms"), 3000)
            self.assertEqual(settings.get("playwright_navigation_timeout_ms"), 15000)
            self.assertTrue(settings.get("playwright_article_api_fast_path"))
            self.assertEqual(settings.get("playwright_article_api_timeout_ms"), 2500)
            self.assertEqual(settings.get("playwright_article_response_wait_ms"), 1200)
            self.assertTrue(settings.get("geo_incomplete_safety_mode"))
            self.assertFalse(settings.get("startup_lazy_noncritical_tabs"))
            self.assertTrue(settings.get("compact_duplicate_listings"))
            self.assertIsNone(settings.get("result_tab_mode"))
            settings.update(
                {
                    "history_batch_size": 320,
                    "result_filter_debounce_ms": 260,
                    "max_log_lines": 2400,
                    "geo_incomplete_safety_mode": False,
                    "startup_lazy_noncritical_tabs": False,
                    "compact_duplicate_listings": False,
                    "result_tab_mode": "combined",
                }
            )
            self.assertEqual(settings.get("history_batch_size"), 320)
            self.assertEqual(settings.get("result_filter_debounce_ms"), 260)
            self.assertEqual(settings.get("max_log_lines"), 2400)
            self.assertFalse(settings.get("geo_incomplete_safety_mode"))
            self.assertFalse(settings.get("startup_lazy_noncritical_tabs"))
            self.assertFalse(settings.get("compact_duplicate_listings"))
            self.assertIsNone(settings.get("result_tab_mode"))

            presets = FilterPresetManager()
            presets.add("기본", {"trade": "매매"})
            self.assertIn("기본", presets.get_all_names())

            history = SearchHistoryManager(max_items=5)
            history.add({"complexes": ["11111"]})
            self.assertEqual(len(history.get_recent()), 1)
            history.add(
                {
                    "complexes": [{"name": "단지A", "cid": "11111"}],
                    "trade_types": ["전세"],
                }
            )
            history.add(
                {
                    "complexes": [{"name": "단지A", "cid": "11111"}],
                    "trade_types": ["매매"],
                }
            )
            self.assertEqual(len(history.get_recent()), 3)
            self.assertAlmostEqual(settings.get("geo_last_lat"), 37.5608, places=4)
            self.assertAlmostEqual(settings.get("geo_last_lon"), 126.9888, places=4)

    def test_settings_sanitizer_preserves_explicit_empty_geo_assets(self):
        sanitized = _sanitize_settings_payload(
            {
                "geo_asset_types": [],
                "schedule_config": {
                    "mode": "geo_sweep",
                    "geo": {"asset_types": []},
                },
            }
        )

        self.assertEqual(sanitized["geo_asset_types"], [])
        self.assertEqual(sanitized["schedule_config"]["geo"]["asset_types"], [])

        missing = _sanitize_settings_payload(
            {"schedule_config": {"mode": "geo_sweep", "geo": {}}}
        )
        self.assertEqual(
            missing["schedule_config"]["geo"]["asset_types"],
            DEFAULT_SETTINGS["schedule_config"]["geo"]["asset_types"],
        )

    def test_settings_sanitizer_collection_and_extra_columns(self):
        sanitized = _sanitize_settings_payload(
            {
                "include_pre_sale_rights": 1,
                "detail_enrichment_enabled": 0,
                "detail_enrichment_max_per_complex": 999,
                "article_api_page_delay_ms": 5000,
                "playwright_detail_workers": 99,
                "result_extra_columns": [
                    "confirm_date",
                    "bogus",
                    "building",
                    "confirm_date",
                ],
            }
        )
        self.assertTrue(sanitized["include_pre_sale_rights"])
        self.assertFalse(sanitized["detail_enrichment_enabled"])
        self.assertEqual(sanitized["detail_enrichment_max_per_complex"], 500)
        self.assertEqual(sanitized["article_api_page_delay_ms"], 2000)
        self.assertEqual(sanitized["playwright_detail_workers"], 16)
        self.assertEqual(
            sanitized["result_extra_columns"], ["confirm_date", "building"]
        )
        self.assertIn("detail_front_api_enabled", sanitized)
        self.assertEqual(
            sanitized["card_show_extra_meta"], DEFAULT_SETTINGS["card_show_extra_meta"]
        )

    def test_detail_workers_default_is_lightweight(self):
        self.assertEqual(DEFAULT_SETTINGS["playwright_detail_workers"], 4)
        self.assertTrue(DEFAULT_SETTINGS["playwright_headless"])
        self.assertTrue(_sanitize_settings_payload({})["playwright_headless"])
        sanitized = _sanitize_settings_payload({})
        self.assertEqual(sanitized["playwright_detail_workers"], 4)
        explicit = _sanitize_settings_payload({"playwright_detail_workers": 8})
        self.assertEqual(explicit["playwright_detail_workers"], 8)

    def test_light_defaults_migration_applies_once(self):
        from src.core.managers_parts.settings_manager import (
            _LIGHT_DEFAULTS_MIGRATION_KEY,
        )

        settings_path = self.tmp_path / "settings.json"
        legacy = dict(DEFAULT_SETTINGS)
        legacy["playwright_headless"] = False
        legacy["playwright_detail_workers"] = 12
        settings_path.write_text(json.dumps(legacy), encoding="utf-8")
        SettingsManager.reset_for_tests()
        with patch("src.utils.paths.get_settings_path", return_value=settings_path):
            migrated = SettingsManager()
            self.assertTrue(migrated.get("playwright_headless"))
            self.assertEqual(migrated.get("playwright_detail_workers"), 4)
            migrated.set("playwright_headless", False)
            migrated.set("playwright_detail_workers", 12)
        SettingsManager.reset_for_tests()
        with patch("src.utils.paths.get_settings_path", return_value=settings_path):
            respected = SettingsManager()
            self.assertFalse(respected.get("playwright_headless"))
            self.assertEqual(respected.get("playwright_detail_workers"), 12)
            self.assertTrue(respected.get(_LIGHT_DEFAULTS_MIGRATION_KEY))
        SettingsManager.reset_for_tests()

    def test_crawl_cache_empty_result_with_custom_ttl(self):
        cache_path = self.tmp_path / "crawl_cache.json"
        with patch("src.core.cache.CACHE_PATH", cache_path):
            cache = CrawlCache(ttl_minutes=30)
            cache.set("12345", "매매", [], ttl_seconds=60)
            data = cache.get("12345", "매매")
            self.assertEqual(data, [])

    def test_crawl_cache_context_key_isolation_and_legacy_compat(self):
        cache_path = self.tmp_path / "crawl_cache.json"
        with patch("src.core.cache.CACHE_PATH", cache_path):
            cache = CrawlCache(ttl_minutes=30)
            complex_items = [{"id": "complex"}]
            geo_items = [{"id": "geo"}]

            cache.set("12345", "매매", complex_items, mode="complex", asset_type="APT")
            cache.set(
                "12345",
                "매매",
                geo_items,
                mode="geo_sweep",
                asset_type="APT",
                source_lat=37.55,
                source_lon=126.99,
                source_zoom=15,
                marker_id="M1",
            )

            self.assertEqual(
                cache.get("12345", "매매", mode="complex", asset_type="APT"),
                complex_items,
            )
            self.assertEqual(
                cache.get(
                    "12345",
                    "매매",
                    mode="geo_sweep",
                    asset_type="APT",
                    source_lat=37.55,
                    source_lon=126.99,
                    source_zoom=15,
                    marker_id="M1",
                ),
                geo_items,
            )
            self.assertIsNone(
                cache.get(
                    "12345",
                    "매매",
                    mode="geo_sweep",
                    asset_type="APT",
                    source_lat=37.56,
                    source_lon=126.99,
                    source_zoom=15,
                    marker_id="M1",
                )
            )

            cache.set("99999", "매매", [{"id": "legacy"}])  # 무컨텍스트(레거시)
            self.assertEqual(cache.get("99999", "매매"), [{"id": "legacy"}])
            self.assertIsNone(
                cache.get("99999", "매매", mode="complex", asset_type="APT")
            )

    def test_recently_viewed_manager(self):
        storage_path = self.tmp_path / "recently_viewed.json"
        with patch.object(
            RecentlyViewedManager, "_storage_path", return_value=storage_path
        ):
            mgr = RecentlyViewedManager(max_items=2)
            mgr.add(
                {
                    "매물ID": "A1",
                    "단지ID": "10001",
                    "자산유형": "APT",
                    "단지명": "단지A",
                }
            )
            mgr.add(
                {"매물ID": "A1", "단지ID": "10001", "자산유형": "VL", "단지명": "단지A"}
            )
            mgr.add(
                {
                    "매물ID": "A1",
                    "단지ID": "10001",
                    "자산유형": "APT",
                    "단지명": "단지A-최신",
                }
            )
            mgr.add(
                {
                    "매물ID": "A2",
                    "단지ID": "10001",
                    "자산유형": "APT",
                    "단지명": "단지A",
                }
            )

            rows = mgr.get_recent()
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["매물ID"], "A2")
            self.assertEqual(rows[1]["자산유형"], "APT")
            self.assertEqual(rows[1]["단지명"], "단지A-최신")

    def test_settings_manager_recovers_from_broken_json_and_quarantines_file(self):
        settings_path = self.tmp_path / "settings.json"
        settings_path.write_text("{broken", encoding="utf-8")

        with patch("src.utils.paths.get_settings_path", return_value=settings_path):
            SettingsManager.reset_for_tests()
            mgr = SettingsManager()

        self.assertEqual(mgr.get("theme"), "dark")
        backups = list(self.tmp_path.glob("settings.json.broken.settings.*"))
        self.assertEqual(len(backups), 1)
        self.assertFalse((self.tmp_path / "settings.json.tmp").exists())

    def test_crawl_cache_recovers_from_broken_json_and_rewrites_atomically(self):
        cache_path = self.tmp_path / "crawl_cache.json"
        cache_path.write_text("{broken", encoding="utf-8")

        with patch("src.core.cache.CACHE_PATH", cache_path):
            cache = CrawlCache(ttl_minutes=30)
            self.assertIsNone(cache.get("12345", "매매"))
            backups = list(self.tmp_path.glob("crawl_cache.json.broken.crawl_cache.*"))
            self.assertEqual(len(backups), 1)

            cache.set("12345", "매매", [{"id": 1}])
            cache.flush()

        stored = json.loads(cache_path.read_text(encoding="utf-8"))
        self.assertIn("12345_매매", stored)
        self.assertFalse((self.tmp_path / "crawl_cache.json.tmp").exists())


if __name__ == "__main__":
    unittest.main()
