from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.ui.widgets.crawler_tab import *  # noqa: F403


class CrawlerTabIOActionsMixin:
    if TYPE_CHECKING:

        def __getattr__(self: Any, name: str) -> Any: ...

    def get_filter_state(self: Any):
        """현재 필터 상태 반환"""
        return {
            "area": {
                "enabled": self.check_area_filter.isChecked(),
                "min": self.spin_area_min.value(),
                "max": self.spin_area_max.value(),
            },
            "price": {
                "enabled": self.check_price_filter.isChecked(),
                "trade_min": self.spin_trade_min.value(),
                "trade_max": self.spin_trade_max.value(),
                "jeonse_min": self.spin_jeonse_min.value(),
                "jeonse_max": self.spin_jeonse_max.value(),
                "monthly_min": self.spin_monthly_rent_min.value(),
                "monthly_max": self.spin_monthly_rent_max.value(),
                "monthly_deposit_min": self.spin_monthly_deposit_min.value(),
                "monthly_deposit_max": self.spin_monthly_deposit_max.value(),
                "monthly_rent_min": self.spin_monthly_rent_min.value(),
                "monthly_rent_max": self.spin_monthly_rent_max.value(),
            },
        }

    def set_filter_state(self: Any, state):
        """필터 상태 적용"""
        if "area" in state:
            area = state["area"]
            self.check_area_filter.setChecked(area.get("enabled", False))
            self.spin_area_min.setValue(area.get("min", 0))
            self.spin_area_max.setValue(area.get("max", 0))
        if "price" in state:
            price = state["price"]
            self.check_price_filter.setChecked(price.get("enabled", False))
            self.spin_trade_min.setValue(price.get("trade_min", 0))
            self.spin_trade_max.setValue(price.get("trade_max", 100000))
            self.spin_jeonse_min.setValue(price.get("jeonse_min", 0))
            self.spin_jeonse_max.setValue(price.get("jeonse_max", 50000))
            self.spin_monthly_deposit_min.setValue(
                price.get("monthly_deposit_min", price.get("monthly_min", 0))
            )
            self.spin_monthly_deposit_max.setValue(
                price.get("monthly_deposit_max", price.get("monthly_max", 50000))
            )
            self.spin_monthly_rent_min.setValue(
                price.get("monthly_rent_min", price.get("monthly_min", 0))
            )
            self.spin_monthly_rent_max.setValue(
                price.get("monthly_rent_max", price.get("monthly_max", 5000))
            )

    # URL이 없는 행을 구분하는 화면 표시 필드(원본 값 그대로 적힌다).
    _EXPORT_FP_FIELDS = (
        "단지명",
        "거래유형",
        "자산유형",
        "층/방향",
        "타입/특징",
        "수집시각",
    )

    @staticmethod
    def _export_identity_key_for_item(item: Any):
        """내보내기 매칭 키. URL이 있으면 URL, 없으면 화면 표시 지문."""
        # mixin에서 직접 불려 파사드 전역이 없으므로 여기서 가져온다.
        from src.utils.helpers import get_article_url

        url = get_article_url(
            item.get("단지ID", ""),
            item.get("매물ID", ""),
            item.get("자산유형", "APT"),
        )
        if str(url or "").strip():
            return ("url", str(url).strip())
        fingerprint = tuple(
            str(item.get(field, "") or "")
            for field in CrawlerTabIOActionsMixin._EXPORT_FP_FIELDS
        )
        if not any(fingerprint):
            return None
        return ("fp",) + fingerprint

    def _export_identity_key_for_row(self: Any, row: int):
        """화면 행의 매칭 키. 셀을 못 읽거나 전부 비면 None."""
        url_item = self.result_table.item(row, self.COL_URL)
        row_url = url_item.text().strip() if url_item is not None else ""
        if row_url:
            return ("url", row_url)
        columns = (
            self.COL_COMPLEX,
            self.COL_TRADE,
            self.COL_ASSET_TYPE,
            self.COL_FLOOR,
            self.COL_FEATURE,
            self.COL_COLLECTED_AT,
        )
        fingerprint = []
        for column in columns:
            cell = self.result_table.item(row, column)
            if cell is None:
                return None
            fingerprint.append(cell.text())
        if not any(text.strip() for text in fingerprint):
            return None
        return ("fp",) + tuple(fingerprint)

    def _visible_export_items(self: Any):
        if str(getattr(self, "view_mode", "table") or "table") == "card":
            card_view = getattr(self, "card_view", None)
            filtered = getattr(card_view, "_filtered_data", None)
            if isinstance(filtered, list):
                return [dict(item) for item in filtered if isinstance(item, dict)]
        source_items = (
            list(self._compact_rows_data)
            if self._compact_duplicates
            else self._decorate_favorite_state(
                self._apply_advanced_filter_items(self.collected_data)
            )
        )
        if not source_items:
            return []

        lookup: dict = {}
        for item in source_items:
            key = CrawlerTabIOActionsMixin._export_identity_key_for_item(item)
            if key is None:
                continue
            lookup.setdefault(key, []).append(dict(item))

        visible: list[dict] = []
        row_count = int(self.result_table.rowCount() or 0)
        if row_count <= 0:
            # R8: 표에 행이 없으면 화면에 보이는 것이 없으므로 빈 목록을
            # 반환한다. 예전처럼 필터 결과 전체를 돌려주면 화면과 다른 파일이
            # 만들어진다. 호출자는 "조건에 맞는 매물이 없습니다"로 안내한다.
            return []

        for row in range(row_count):
            if self.result_table.isRowHidden(row):
                continue
            try:
                key = self._export_identity_key_for_row(row)
            except (AttributeError, RuntimeError, TypeError):
                key = None
            if key is None:
                continue
            matched = lookup.get(key, [])
            if matched:
                visible.append(matched.pop(0))
                continue
            # 매칭 실패 행은 건너뛴다: 다른 매물을 대신 넣지 않는다.
        return visible

    def _export_items_for_scope(self: Any, scope: str):
        if str(scope or "visible").lower() == "raw":
            return [dict(item) for item in self.collected_data]
        return self._visible_export_items()

    def show_save_menu(self: Any):
        menu = QMenu(self)
        menu.addAction(
            "엑셀로 저장 (지금 보이는 목록)", lambda: self.save_excel("visible")
        )
        other_visible = menu.addMenu("다른 형식으로 저장 (지금 보이는 목록)")
        if other_visible is not None:
            other_visible.addAction("CSV 파일", lambda: self.save_csv("visible"))
            other_visible.addAction("JSON 파일", lambda: self.save_json("visible"))
        menu.addSeparator()
        raw_menu = menu.addMenu("수집한 전체 원본 저장 (묶기·필터 적용 안 함)")
        if raw_menu is not None:
            raw_menu.addAction("엑셀 파일", lambda: self.save_excel("raw"))
            raw_menu.addAction("CSV 파일", lambda: self.save_csv("raw"))
            raw_menu.addAction("JSON 파일", lambda: self.save_json("raw"))
        menu.addSeparator()
        menu.addAction("엑셀에 담을 항목 고르기…", self._show_excel_template_dialog)
        menu.exec(self.btn_save.mapToGlobal(self.btn_save.rect().bottomLeft()))

    def _save_with_export_scope(self: Any, kind: str, scope: str = "visible"):
        from pathlib import Path

        from src.ui.widgets.crawler_tab import _get_data_exporter_cls

        items = self._export_items_for_scope(scope)
        scope_key = str(scope or "visible").lower()
        scope_label = "지금 보이는 목록" if scope_key != "raw" else "전체 원본"
        if not items:
            if scope_key != "raw" and bool(getattr(self, "collected_data", None)):
                message = "조건에 맞는 매물이 없습니다"
                try:
                    self.status_message.emit(message)
                except (AttributeError, RuntimeError, TypeError):
                    pass
                show_toast = getattr(self.window(), "show_toast", None)
                if callable(show_toast):
                    show_toast(message, toast_type="warning")
                    return
            QMessageBox.information(
                self, "저장할 매물이 없습니다", "먼저 매물을 수집해 주세요."
            )
            return

        suffix_map = {
            "excel": ("xlsx", "Excel (*.xlsx)"),
            "csv": ("csv", "CSV (*.csv)"),
            "json": ("json", "JSON (*.json)"),
        }
        suffix, filter_text = suffix_map[kind]
        path, _ = QFileDialog.getSaveFileName(
            self,
            f"{scope_label} 저장",
            f"부동산_{scope_key}_{DateTimeHelper.file_timestamp()}.{suffix}",
            filter_text,
        )
        if not path:
            return

        # E6: 일정 규모를 넘으면 UI 스레드를 멈추지 않게 워커로 저장한다.
        if len(items) > self._EXPORT_BACKGROUND_THRESHOLD:
            self._save_in_background(kind, items, path)
            return

        try:
            exporter_cls = _get_data_exporter_cls()
            exporter = exporter_cls(items)
            template = settings.get("excel_template")
            if kind == "excel":
                if hasattr(exporter, "export_excel"):
                    result = exporter.export_excel(Path(path), template)
                else:
                    result = exporter.to_excel(Path(path), template)
            elif kind == "csv":
                if hasattr(exporter, "export_csv"):
                    result = exporter.export_csv(Path(path), template)
                else:
                    result = exporter.to_csv(Path(path), template)
            else:
                if hasattr(exporter, "export_json"):
                    result = exporter.export_json(Path(path))
                else:
                    result = exporter.to_json(Path(path))

            ok = bool(getattr(result, "ok", result))
            error = str(
                getattr(result, "error", "")
                or getattr(exporter, "last_error", "")
                or ""
            )
            if ok:
                self._results_exported = True
                message = f"매물 {len(items)}건을 저장했습니다."
                self.status_message.emit(f"{message} ({path})")
                show_toast = getattr(self.window(), "show_toast", None)
                if callable(show_toast):
                    show_toast(message, toast_type="success")
                else:
                    QMessageBox.information(self, "저장 완료", f"{message}\n{path}")
                return

            if not error:
                error = "파일을 저장하지 못했습니다."
            QMessageBox.critical(
                self,
                "저장하지 못했습니다",
                f"파일을 저장하지 못했습니다. 파일이 다른 프로그램에서 열려 있지 않은지 확인해 주세요.\n\n{error}",
            )
            logger.error(f"{kind.upper()} save failed ({scope_key}): {error}")
        except Exception as exc:
            QMessageBox.critical(
                self,
                "저장하지 못했습니다",
                f"파일을 저장하는 중 문제가 생겼습니다.\n\n{exc}",
            )
            logger.error(f"{kind.upper()} save error ({scope_key}): {exc}")

    # E6: 이 건수를 넘으면 저장을 백그라운드 워커로 옮긴다.
    # 합성 1천 건 엑셀이 이미 약 1초라 여유 있게 잡았다.
    _EXPORT_BACKGROUND_THRESHOLD = 1000

    def _save_in_background(self: Any, kind: str, items: list, path) -> None:
        """대량 저장을 워커 스레드로 돌리고 진행률·취소·완료를 알린다."""
        from PySide6.QtWidgets import QProgressDialog

        from src.ui.widgets.crawler_tab_parts.export_worker import ExportWorker

        running = getattr(self, "_export_worker", None)
        try:
            already_running = bool(running is not None and running.isRunning())
        except (AttributeError, RuntimeError, TypeError):
            already_running = False
        if already_running:
            try:
                self.status_message.emit("파일을 저장하는 중입니다. 잠시 기다려 주세요.")
            except (AttributeError, RuntimeError, TypeError):
                pass
            return

        template = settings.get("excel_template") if kind == "excel" else None
        worker = ExportWorker(items, kind, path, template, self)
        dialog = QProgressDialog("파일을 저장하는 중입니다…", "취소", 0, len(items), self)
        try:
            dialog.setWindowTitle("저장 중")
            dialog.setWindowModality(Qt.WindowModality.WindowModal)
            dialog.setMinimumDuration(0)
            dialog.setValue(0)
        except (AttributeError, RuntimeError, TypeError):
            pass

        def _on_progress(done: int, total: int) -> None:
            try:
                dialog.setMaximum(int(total or 0))
                dialog.setValue(int(done or 0))
            except (AttributeError, RuntimeError, TypeError, ValueError):
                pass

        def _finish_common() -> None:
            self._export_worker = None
            try:
                dialog.close()
            except (AttributeError, RuntimeError, TypeError):
                pass
            try:
                worker.deleteLater()
            except (AttributeError, RuntimeError, TypeError):
                pass

        def _on_ok(saved_path: str) -> None:
            _finish_common()
            self._results_exported = True
            message = f"매물 {len(items)}건을 저장했습니다."
            try:
                self.status_message.emit(f"{message} ({saved_path})")
            except (AttributeError, RuntimeError, TypeError):
                pass
            show_toast = getattr(self.window(), "show_toast", None)
            if callable(show_toast):
                try:
                    show_toast(message, toast_type="success")
                    return
                except (AttributeError, RuntimeError, TypeError, ValueError):
                    pass
            QMessageBox.information(self, "저장 완료", f"{message}\n{saved_path}")

        def _on_error(error: str) -> None:
            _finish_common()
            message = str(error or "파일을 저장하지 못했습니다.")
            QMessageBox.critical(
                self,
                "저장하지 못했습니다",
                f"파일을 저장하지 못했습니다. 파일이 다른 프로그램에서 열려 있지 않은지 확인해 주세요.\n\n{message}",
            )
            logger.error(f"{kind.upper()} background save failed: {message}")

        def _on_cancelled() -> None:
            _finish_common()
            message = "저장을 취소했습니다."
            try:
                self.status_message.emit(message)
            except (AttributeError, RuntimeError, TypeError):
                pass
            show_toast = getattr(self.window(), "show_toast", None)
            if callable(show_toast):
                try:
                    show_toast(message, toast_type="warning")
                except (AttributeError, RuntimeError, TypeError, ValueError):
                    pass

        worker.progress.connect(_on_progress)
        worker.finished_ok.connect(_on_ok)
        worker.finished_error.connect(_on_error)
        worker.cancelled.connect(_on_cancelled)
        try:
            dialog.canceled.connect(worker.request_cancel)
        except (AttributeError, RuntimeError, TypeError):
            pass
        self._export_worker = worker
        try:
            self.status_message.emit(
                f"매물 {len(items)}건을 백그라운드에서 저장합니다…"
            )
        except (AttributeError, RuntimeError, TypeError):
            pass
        worker.start()

    def _wait_for_export_worker(self: Any, timeout_ms: int = 8000) -> bool:
        # 탭이 사라지기 전 백그라운드 저장을 끝낸다(실행 중 스레드 파괴 시 Qt가 중단한다).
        worker = getattr(self, "_export_worker", None)
        if worker is None:
            return True
        try:
            if not worker.isRunning():
                return True
        except Exception:
            return True
        try:
            wait_ms = max(100, int(timeout_ms))
        except (TypeError, ValueError):
            wait_ms = 8000
        try:
            finished = bool(worker.wait(wait_ms))
        except Exception:
            return True
        if not finished:
            try:
                self.append_log("파일 저장이 제때 끝나지 않았습니다.", 30)
            except Exception:
                pass
        return finished

    def save_excel(self: Any, scope: str = "visible"):
        self._save_with_export_scope("excel", scope)

    def save_csv(self: Any, scope: str = "visible"):
        self._save_with_export_scope("csv", scope)

    def save_json(self: Any, scope: str = "visible"):
        self._save_with_export_scope("json", scope)
