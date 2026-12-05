"""ISSUE-004: 단지번호 검증 일원화 회귀 테스트."""

import importlib.util
import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@unittest.skipIf(
    importlib.util.find_spec("PySide6") is None, "PySide6 is not installed"
)
class TestComplexIdValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls._qt_app = QApplication.instance() or QApplication([])

    def _make_tab(self, tmp, db):
        from src.ui.widgets.crawler_tab import CrawlerTab

        return CrawlerTab(db, history_manager=None)

    def test_add_task_rejects_non_digit_complex_id(self):
        from src.core.database import ComplexDatabase

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "cid.db"))
            try:
                tab = self._make_tab(tmp, db)
                try:
                    self.assertFalse(tab.add_task("나쁜단지", "abc"))
                    self.assertFalse(tab.add_task("공백", "  "))
                    self.assertFalse(tab.add_task("빈값", ""))
                    self.assertFalse(tab.add_task("혼합", "12a34"))
                    self.assertEqual(tab.table_list.rowCount(), 0)
                    self.assertTrue(tab.add_task("좋은단지", "12345"))
                    self.assertFalse(tab.add_task("중복", "12345"))
                    self.assertEqual(tab.table_list.rowCount(), 1)
                finally:
                    tab.deleteLater()
                    self._qt_app.processEvents()
            finally:
                db.close()

    def test_url_batch_counts_unreadable_non_digit_id(self):
        from src.core.database import ComplexDatabase

        with tempfile.TemporaryDirectory() as tmp:
            db = ComplexDatabase(os.path.join(tmp, "cid_url.db"))
            try:
                tab = self._make_tab(tmp, db)
                try:
                    messages = []
                    tab.status_message.connect(messages.append)
                    tab._add_complexes_from_url(
                        [
                            "https://new.land.naver.com/complexes/12345",
                            "not-a-url-at-all",
                        ]
                    )
                    cids = []
                    for row in range(tab.table_list.rowCount()):
                        cell = tab.table_list.item(row, 1)
                        self.assertIsNotNone(cell)
                        assert cell is not None
                        cids.append(cell.text())
                    self.assertEqual(cids, ["12345"])
                    self.assertTrue(
                        any("1곳" in m and "건너" in m for m in messages),
                        messages,
                    )
                finally:
                    tab.deleteLater()
                    self._qt_app.processEvents()
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
