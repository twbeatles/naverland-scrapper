from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.core.database import *  # noqa: F403


class ComplexDatabaseCrawlHistoryOpsMixin:
    if TYPE_CHECKING:

        def __getattr__(self, name: str) -> Any: ...

    def add_crawl_history(
        self,
        name,
        cid,
        types,
        count,
        *,
        engine="",
        mode="complex",
        source_lat=None,
        source_lon=None,
        source_zoom=None,
        asset_type="",
        run_status="success",
        diagnostics=None,
    ):
        if self.is_write_disabled():
            return False
        import json

        conn = self._pool.get_connection()
        try:
            with self._write_lock:
                try:
                    conn.execute("PRAGMA busy_timeout=1200")
                except Exception:
                    pass
                for attempt in range(3):
                    try:
                        conn.cursor().execute(
                            """
                            INSERT INTO crawl_history (
                                complex_name, complex_id, trade_types, item_count,
                                engine, mode, source_lat, source_lon, source_zoom, asset_type, run_status,
                                diagnostics_json
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                name,
                                cid,
                                types,
                                count,
                                engine,
                                mode,
                                float(source_lat or 0),
                                float(source_lon or 0),
                                int(source_zoom or 0),
                                asset_type,
                                str(run_status or "success"),
                                json.dumps(
                                    diagnostics or {},
                                    ensure_ascii=False,
                                    allow_nan=False,
                                ),
                            ),
                        )
                        conn.commit()
                        return True
                    except sqlite3.OperationalError as e:
                        try:
                            conn.rollback()
                        except Exception:
                            pass
                        if self._is_locked_sqlite_error(e) and attempt < 2:
                            time.sleep(0.1 * (attempt + 1))
                            continue
                        if self._is_corruption_sqlite_error(e):
                            self._disable_writes("database_corruption", e)
                        logger.error(f"크롤링 이력 저장 실패: {e}")
                        return False
                    except sqlite3.DatabaseError as e:
                        try:
                            conn.rollback()
                        except Exception:
                            pass
                        if self._is_corruption_sqlite_error(e):
                            self._disable_writes("database_corruption", e)
                        logger.error(f"크롤링 이력 저장 실패: {e}")
                        return False
        except Exception as e:
            logger.error(f"크롤링 이력 저장 실패: {e}")
            return False
        finally:
            try:
                conn.execute("PRAGMA busy_timeout=30000")
            except Exception:
                pass
            self._pool.return_connection(conn)

    def get_crawl_history(self, limit=100):
        conn = self._pool.get_connection()
        try:
            result = self._fetchall_safe(
                conn,
                "SELECT complex_name, complex_id, "
                "COALESCE(NULLIF(asset_type, ''), 'APT') AS asset_type, "
                "COALESCE(engine, '') AS engine, "
                "COALESCE(mode, 'complex') AS mode, "
                "COALESCE(run_status, 'success') AS run_status, "
                "trade_types, item_count, crawled_at "
                "FROM crawl_history ORDER BY crawled_at DESC LIMIT ?",
                params=(limit,),
                context="크롤링 이력 조회(crawl_history)",
            )
            return result
        except Exception as e:
            self._log_corruption_detected("크롤링 이력 조회", e)
            logger.error(f"크롤링 이력 조회 실패: {e}")
            return []
        finally:
            self._pool.return_connection(conn)

    def get_crawl_history_for_run(self, run_id, limit=200):
        """실행 ID로 연결된 수집 기록(단지별)을 조회한다. 없으면 빈 목록."""
        run_id = str(run_id or "").strip()
        if not run_id:
            return []
        conn = self._pool.get_connection()
        try:
            result = self._fetchall_safe(
                conn,
                "SELECT complex_name, complex_id, "
                "COALESCE(NULLIF(asset_type, ''), 'APT') AS asset_type, "
                "COALESCE(engine, '') AS engine, "
                "COALESCE(mode, 'complex') AS mode, "
                "COALESCE(run_status, 'success') AS run_status, "
                "trade_types, item_count, crawled_at "
                "FROM crawl_history WHERE diagnostics_json LIKE ? "
                "ORDER BY crawled_at DESC LIMIT ?",
                params=(f'%"run_id": "{run_id}"%', int(limit or 200)),
                context="실행 연결 수집 기록 조회(crawl_history)",
            )
            return result
        except Exception as e:
            self._log_corruption_detected("실행 연결 수집 기록 조회", e)
            logger.error(f"실행 연결 수집 기록 조회 실패: {e}")
            return []
        finally:
            self._pool.return_connection(conn)

    def add_collection_run(self, run_id, *, source="manual", mode="complex",
                           target_desc=""):
        """E5: 실행 시작 기록. 실패해도 수집은 계속한다."""
        if self.is_write_disabled():
            return False
        import sqlite3
        import time

        run_id = str(run_id or "").strip()
        if not run_id:
            return False
        conn = self._pool.get_connection()
        try:
            with self._write_lock:
                try:
                    conn.execute("PRAGMA busy_timeout=1200")
                except Exception:
                    pass
                for attempt in range(3):
                    try:
                        conn.cursor().execute(
                            "INSERT OR IGNORE INTO collection_runs "
                            "(run_id, source, mode, status, target_desc) "
                            "VALUES (?, ?, ?, 'running', ?)",
                            (
                                run_id,
                                str(source or "manual"),
                                str(mode or "complex"),
                                str(target_desc or "")[:500],
                            ),
                        )
                        conn.commit()
                        return True
                    except sqlite3.OperationalError as e:
                        try:
                            conn.rollback()
                        except Exception:
                            pass
                        if self._is_locked_sqlite_error(e) and attempt < 2:
                            time.sleep(0.1 * (attempt + 1))
                            continue
                        if self._is_corruption_sqlite_error(e):
                            self._disable_writes("database_corruption", e)
                        logger.error(f"수집 실행 기록 저장 실패: {e}")
                        return False
                    except sqlite3.DatabaseError as e:
                        try:
                            conn.rollback()
                        except Exception:
                            pass
                        if self._is_corruption_sqlite_error(e):
                            self._disable_writes("database_corruption", e)
                        logger.error(f"수집 실행 기록 저장 실패: {e}")
                        return False
        except Exception as e:
            logger.error(f"수집 실행 기록 저장 실패: {e}")
            return False
        finally:
            try:
                conn.execute("PRAGMA busy_timeout=30000")
            except Exception:
                pass
            self._pool.return_connection(conn)

    def mark_collection_run_scheduled(self, run_id, slot=""):
        """예약으로 시작한 실행임을 표시한다(없으면 무시)."""
        if self.is_write_disabled():
            return False
        import sqlite3
        import time

        run_id = str(run_id or "").strip()
        if not run_id:
            return False
        conn = self._pool.get_connection()
        try:
            with self._write_lock:
                for attempt in range(3):
                    try:
                        conn.cursor().execute(
                            "UPDATE collection_runs SET source='scheduled', "
                            "note=? WHERE run_id=?",
                            (str(slot or "")[:200], run_id),
                        )
                        conn.commit()
                        return True
                    except sqlite3.OperationalError as e:
                        try:
                            conn.rollback()
                        except Exception:
                            pass
                        if self._is_locked_sqlite_error(e) and attempt < 2:
                            time.sleep(0.1 * (attempt + 1))
                            continue
                        logger.error(f"수집 실행 출처 기록 실패: {e}")
                        return False
                    except sqlite3.DatabaseError as e:
                        try:
                            conn.rollback()
                        except Exception:
                            pass
                        logger.error(f"수집 실행 출처 기록 실패: {e}")
                        return False
        except Exception as e:
            logger.error(f"수집 실행 출처 기록 실패: {e}")
            return False
        finally:
            self._pool.return_connection(conn)

    def finish_collection_run(self, run_id, *, status="success", item_count=0,
                              stats_updated=False, block_reason="", note=""):
        """E5: 실행 종료 기록. 중복 종료는 처음 한 번만 반영한다."""
        if self.is_write_disabled():
            return False
        import sqlite3
        import time

        run_id = str(run_id or "").strip()
        if not run_id:
            return False
        conn = self._pool.get_connection()
        try:
            with self._write_lock:
                for attempt in range(3):
                    try:
                        cursor = conn.cursor()
                        cursor.execute(
                            "UPDATE collection_runs SET status=?, finished_at=CURRENT_TIMESTAMP, "
                            "item_count=?, stats_updated=?, block_reason=?, "
                            "note=COALESCE(NULLIF(?, ''), note) "
                            "WHERE run_id=? AND status='running'",
                            (
                                str(status or "success"),
                                int(item_count or 0),
                                1 if stats_updated else 0,
                                str(block_reason or "")[:500],
                                str(note or "")[:500],
                                run_id,
                            ),
                        )
                        conn.commit()
                        return True
                    except sqlite3.OperationalError as e:
                        try:
                            conn.rollback()
                        except Exception:
                            pass
                        if self._is_locked_sqlite_error(e) and attempt < 2:
                            time.sleep(0.1 * (attempt + 1))
                            continue
                        logger.error(f"수집 실행 종료 기록 실패: {e}")
                        return False
                    except sqlite3.DatabaseError as e:
                        try:
                            conn.rollback()
                        except Exception:
                            pass
                        logger.error(f"수집 실행 종료 기록 실패: {e}")
                        return False
        except Exception as e:
            logger.error(f"수집 실행 종료 기록 실패: {e}")
            return False
        finally:
            self._pool.return_connection(conn)

    def get_collection_runs(self, limit=100):
        """최근 실행 기록(수동·예약 공통). running은 다음 시작 시 종료 미확인으로 본다."""
        conn = self._pool.get_connection()
        try:
            rows = self._fetchall_safe(
                conn,
                "SELECT run_id, started_at, finished_at, "
                "COALESCE(source, 'manual'), COALESCE(mode, 'complex'), "
                "COALESCE(status, 'running'), COALESCE(target_desc, ''), "
                "COALESCE(item_count, 0), COALESCE(stats_updated, 0), "
                "COALESCE(block_reason, ''), COALESCE(note, '') "
                "FROM collection_runs ORDER BY started_at DESC, rowid DESC LIMIT ?",
                params=(limit,),
                context="수집 실행 기록 조회(collection_runs)",
            )
            runs = []
            for row in rows or []:
                try:
                    runs.append(
                        {
                            "run_id": str(row[0] or ""),
                            "started_at": str(row[1] or ""),
                            "finished_at": str(row[2] or ""),
                            "source": str(row[3] or "manual"),
                            "mode": str(row[4] or "complex"),
                            "status": str(row[5] or "running"),
                            "target_desc": str(row[6] or ""),
                            "item_count": int(row[7] or 0),
                            "stats_updated": bool(row[8]),
                            "block_reason": str(row[9] or ""),
                            "note": str(row[10] or ""),
                        }
                    )
                except (TypeError, ValueError, IndexError):
                    continue
            return runs
        except Exception as e:
            self._log_corruption_detected("수집 실행 기록 조회", e)
            logger.error(f"수집 실행 기록 조회 실패: {e}")
            return []
        finally:
            self._pool.return_connection(conn)
