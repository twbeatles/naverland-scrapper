import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app_entry


class TestAppEntry(unittest.TestCase):
    def test_parse_args_supports_live_smoke_flags(self):
        args = app_entry._parse_args(
            [
                "--live-smoke",
                "--smoke-url",
                "https://example.com/a",
                "--smoke-url",
                "https://example.com/b",
                "--smoke-timeout-ms",
                "5000",
                "--smoke-headless",
                "--smoke-complex-id",
                "77777",
                "--smoke-article-id",
                "88888",
                "--smoke-json-log",
                "smoke.json",
                "--smoke-skip-article-lookup",
                "--smoke-skip-geo-marker",
                "--live-smoke-detail-fields",
            ]
        )

        self.assertTrue(args.live_smoke)
        self.assertEqual(
            args.smoke_url, ["https://example.com/a", "https://example.com/b"]
        )
        self.assertEqual(args.smoke_timeout_ms, 5000)
        self.assertTrue(args.smoke_headless)
        self.assertEqual(args.smoke_complex_id, "77777")
        self.assertEqual(args.smoke_article_id, "88888")
        self.assertEqual(args.smoke_json_log, "smoke.json")
        self.assertTrue(args.smoke_skip_article_lookup)
        self.assertTrue(args.smoke_skip_geo_marker)
        self.assertTrue(args.live_smoke_detail_fields)

    def test_main_dispatches_live_smoke_runner(self):
        with patch(
            "src.utils.live_smoke.run_live_smoke", return_value=(True, ["[ok] smoke"])
        ) as mock_runner:
            exit_code = app_entry.main(
                [
                    "--live-smoke",
                    "--smoke-url",
                    "https://example.com/probe",
                    "--smoke-timeout-ms",
                    "7000",
                    "--smoke-headless",
                    "--smoke-complex-id",
                    "77777",
                    "--smoke-article-id",
                    "88888",
                ]
            )

        self.assertEqual(exit_code, 0)
        mock_runner.assert_called_once_with(
            ["https://example.com/probe"],
            headless=True,
            timeout_ms=7000,
            complex_id="77777",
            article_id="88888",
            json_log_path=None,
            include_article_lookup=True,
            include_geo_marker=True,
            include_detail_fields=False,
        )

    def test_main_rejects_file_data_dir_with_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "not-a-dir"
            marker.write_text("x", encoding="utf-8")
            with patch.dict(os.environ, {"NAVERLAND_DATA_DIR": str(marker)}):
                self.assertEqual(app_entry.main(["--preflight"]), 2)


if __name__ == "__main__":
    unittest.main()
