"""SEC-001: 빈 URL 브라우저 열기 방지 회귀 테스트."""

import importlib.util
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@unittest.skipIf(
    importlib.util.find_spec("PySide6") is None, "PySide6 is not installed"
)
class TestBrowserOpenGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls._qt_app = QApplication.instance() or QApplication([])

    def test_favorites_open_without_ids_does_not_open_browser(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QTableWidgetItem

        from src.core.database import ComplexDatabase
        from src.ui.widgets import tabs as tabs_mod

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "fav.db"))
            try:
                tab = tabs_mod.FavoritesTab(db)
                try:
                    tab.table.setRowCount(1)
                    item = QTableWidgetItem("이름없는 매물")
                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        {"complex_id": "", "article_id": ""},
                    )
                    tab.table.setItem(0, 0, item)
                    tab.table.selectRow(0)
                    with patch("webbrowser.open") as mock_open:
                        tab._open_article()
                    mock_open.assert_not_called()
                finally:
                    tab.deleteLater()
                    self._qt_app.processEvents()
            finally:
                db.close()

    def test_task_url_open_without_cid_does_not_open_browser(self):
        from PySide6.QtWidgets import QTableWidgetItem

        from src.core.database import ComplexDatabase
        from src.ui.widgets.crawler_tab import CrawlerTab

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "task.db"))
            try:
                tab = CrawlerTab(db, history_manager=None)
                try:
                    tab.table_list.setRowCount(1)
                    tab.table_list.setItem(0, 0, QTableWidgetItem("이름"))
                    tab.table_list.setItem(0, 1, QTableWidgetItem(""))
                    tab.table_list.setItem(0, 2, QTableWidgetItem("APT"))
                    tab.table_list.setCurrentCell(0, 0)
                    with patch("webbrowser.open") as mock_open:
                        tab._open_complex_url()
                    mock_open.assert_not_called()
                finally:
                    tab.deleteLater()
                    self._qt_app.processEvents()
            finally:
                db.close()

    def test_card_click_without_ids_does_not_open_browser(self):
        from src.core.database import ComplexDatabase
        from src.ui.widgets.crawler_tab import CrawlerTab

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "card.db"))
            try:
                tab = CrawlerTab(db, history_manager=None)
                try:
                    with patch("webbrowser.open") as mock_open:
                        tab.card_view.article_clicked.emit(
                            {"단지ID": "", "매물ID": ""}
                        )
                        self._qt_app.processEvents()
                    mock_open.assert_not_called()
                finally:
                    tab.deleteLater()
                    self._qt_app.processEvents()
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
