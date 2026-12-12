"""E5: 실행 단위 기록(시작·종료·출처·재시작 해석)이 DB에 남는지 검증한다."""

import os
import sqlite3
import tempfile
import unittest

from src.core.database import ComplexDatabase


class TestCollectionRuns(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "runs.db")
        self.db = ComplexDatabase(self.db_path)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_start_and_finish_round_trip(self):
        self.assertTrue(
            self.db.add_collection_run(
                "run-1", source="manual", mode="complex", target_desc="단지 2곳 · 매매"
            )
        )
        runs = self.db.get_collection_runs()
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["status"], "running")
        self.assertEqual(runs[0]["source"], "manual")

        self.assertTrue(
            self.db.finish_collection_run(
                "run-1",
                status="partial",
                item_count=7,
                stats_updated=False,
                block_reason="일부 수집·저장이 완료되지 않아 기존 가격 통계를 유지합니다.",
            )
        )
        runs = self.db.get_collection_runs()
        self.assertEqual(runs[0]["status"], "partial")
        self.assertEqual(runs[0]["item_count"], 7)
        self.assertFalse(runs[0]["stats_updated"])
        self.assertIn("유지", runs[0]["block_reason"])
        self.assertTrue(runs[0]["finished_at"])

    def test_duplicate_finish_keeps_first_result(self):
        self.db.add_collection_run("run-dup")
        self.assertTrue(self.db.finish_collection_run("run-dup", status="success"))
        # 중복 종료 이벤트는 처음 한 번만 반영한다.
        self.assertTrue(
            self.db.finish_collection_run("run-dup", status="failed", item_count=9)
        )
        runs = self.db.get_collection_runs()
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["status"], "success")
        self.assertEqual(runs[0]["item_count"], 0)

    def test_scheduled_source_is_marked(self):
        self.db.add_collection_run("run-sched", source="manual")
        self.assertTrue(
            self.db.mark_collection_run_scheduled("run-sched", slot="2026-12-06|09:00")
        )
        runs = self.db.get_collection_runs()
        self.assertEqual(runs[0]["source"], "scheduled")
        self.assertIn("2026-12-06", runs[0]["note"])
        # 종료 기록이 예약 슬롯 메모를 지우지 않는다.
        self.db.finish_collection_run("run-sched", status="success", item_count=3)
        runs = self.db.get_collection_runs()
        self.assertIn("2026-12-06", runs[0]["note"])

    def test_history_rows_link_back_to_run(self):
        self.assertTrue(self.db.add_collection_run("run-link"))
        self.db.add_crawl_history(
            "A단지", "111", "매매", 3, diagnostics={"run_id": "run-link"}
        )
        self.db.add_crawl_history(
            "B단지", "222", "전세", 1, diagnostics={"run_id": "run-link"}
        )
        self.db.add_crawl_history(
            "C단지", "333", "매매", 2, diagnostics={"run_id": "other-run"}
        )
        linked = self.db.get_crawl_history_for_run("run-link")
        self.assertEqual(len(linked), 2)
        self.assertEqual(self.db.get_crawl_history_for_run(""), [])
        self.assertEqual(self.db.get_crawl_history_for_run("missing"), [])

    def test_unfinished_run_survives_restart(self):
        self.db.add_collection_run("run-crash", target_desc="지도 37.5,127.0")
        self.db.close()
        reopened = ComplexDatabase(self.db_path)
        try:
            runs = reopened.get_collection_runs()
        finally:
            reopened.close()
        self.assertEqual(len(runs), 1)
        # 다음 시작 시 「종료 미확인」으로 해석한다.
        self.assertEqual(runs[0]["status"], "running")

    def test_backup_and_restore_keep_collection_runs(self):
        self.assertTrue(self.db.add_collection_run("run-bk", target_desc="단지 1곳"))
        self.assertTrue(
            self.db.finish_collection_run("run-bk", status="success", item_count=4)
        )
        backup_path = os.path.join(self.tmp.name, "backup.db")
        self.assertTrue(self.db.backup_database(backup_path))

        restored_path = os.path.join(self.tmp.name, "restored.db")
        restored = ComplexDatabase(restored_path)
        try:
            self.assertTrue(restored.restore_database(backup_path))
            runs = restored.get_collection_runs()
            self.assertEqual(len(runs), 1)
            self.assertEqual(runs[0]["status"], "success")
            self.assertEqual(runs[0]["item_count"], 4)
        finally:
            restored.close()

    def test_legacy_db_without_table_is_migrated_on_open(self):
        self.db.close()
        raw = sqlite3.connect(self.db_path)
        try:
            raw.execute("DROP TABLE IF EXISTS collection_runs")
            raw.commit()
        finally:
            raw.close()
        migrated = ComplexDatabase(self.db_path)
        try:
            self.assertEqual(migrated.get_collection_runs(), [])
            self.assertTrue(migrated.add_collection_run("run-new"))
            self.assertEqual(len(migrated.get_collection_runs()), 1)
        finally:
            migrated.close()


if __name__ == "__main__":
    unittest.main()
