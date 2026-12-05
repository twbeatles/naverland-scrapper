import os
import sys
import unittest
from unittest.mock import patch

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.utils.helpers import (
    ChromeParamHelper,
    build_article_url,
    build_complex_url,
    get_article_url,
    get_complex_url,
)


class TestURLHelpers(unittest.TestCase):
    def test_build_complex_url_defaults_to_fin_complex_link(self):
        # new.land is being retired; fin /complexes/{id} redirects to the map layer.
        self.assertEqual(
            build_complex_url("12345"),
            "https://fin.land.naver.com/complexes/12345?tab=article",
        )
        self.assertEqual(
            build_complex_url("12345", preferred_family="new"),
            "https://new.land.naver.com/complexes/12345",
        )
        self.assertEqual(
            build_complex_url("54321", asset_type="VL"),
            "https://fin.land.naver.com/complexes/54321?tab=article&isVilla=true",
        )
        self.assertEqual(
            build_complex_url("54321", asset_type="VL", preferred_family="new"),
            "https://new.land.naver.com/houses/54321",
        )

    def test_build_article_url_defaults_to_fin_family(self):
        self.assertEqual(
            build_article_url("2513105556", complex_id="12345", asset_type="APT"),
            "https://fin.land.naver.com/articles/2513105556",
        )
        self.assertEqual(
            build_article_url(
                "999999999",
                complex_id="654321",
                asset_type="VL",
                preferred_family="new",
            ),
            "https://new.land.naver.com/houses/654321?articleId=999999999",
        )

    def test_legacy_helper_wrappers_remain_compatible(self):
        self.assertEqual(
            get_complex_url("12345"),
            "https://fin.land.naver.com/complexes/12345?tab=article",
        )
        self.assertEqual(
            get_article_url("12345", "2513105556", "APT"),
            "https://fin.land.naver.com/articles/2513105556",
        )

    def test_skip_local_chrome_env_disables_chrome_detection(self):
        with patch.dict(os.environ, {"NAVERLAND_SKIP_LOCAL_CHROME": "1"}, clear=False):
            self.assertEqual(ChromeParamHelper.get_chrome_executable_path(), "")
            self.assertIsNone(ChromeParamHelper.get_chrome_major_version())

    def test_helpers_import_without_winreg(self):
        import importlib

        import src.utils.helpers as helpers_mod

        blocked = dict(sys.modules)
        try:
            sys.modules["winreg"] = None  # type: ignore[assignment]
            reloaded = importlib.reload(helpers_mod)
            self.assertEqual(
                reloaded.build_complex_url("12345"),
                "https://fin.land.naver.com/complexes/12345?tab=article",
            )
            self.assertIsNone(
                reloaded.ChromeParamHelper.get_chrome_major_version()
            )
            self.assertEqual(
                list(reloaded.ChromeParamHelper._iter_registry_app_paths()), []
            )
        finally:
            sys.modules.clear()
            sys.modules.update(blocked)
            importlib.reload(helpers_mod)


if __name__ == "__main__":
    unittest.main()
