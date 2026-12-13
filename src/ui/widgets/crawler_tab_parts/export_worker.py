"""E6: 대량 내보내기를 UI 스레드 밖에서 돌리는 워커.

합성 1만 건 기준 엑셀 약 12~15초가 UI를 멈추므로, 일정 건수를 넘으면 저장을
이 스레드로 옮긴다. 진행률은 256건마다 보고하고, 취소는 다음 검사 지점에서
멈춘다. 저장은 tmp 파일 뒤 원자 교체라 취소·실패해도 기존 파일이 남는다.
"""

from __future__ import annotations

import threading

from PySide6.QtCore import QThread, Signal

from src.core.export import DataExporter, ExportCancelled


class ExportWorker(QThread):
    """내보내기 워커. run()은 테스트에서 직접 호출해도 된다."""

    progress = Signal(int, int)
    finished_ok = Signal(str)
    finished_error = Signal(str)
    cancelled = Signal()

    def __init__(self, items, kind: str, path, template=None, parent=None):
        super().__init__(parent)
        self._items = [
            dict(item or {}) for item in (items or []) if isinstance(item, dict)
        ]
        self._kind = str(kind or "csv")
        self._path = path
        self._template = template
        self._cancel_event = threading.Event()
        # 이벤트 루프 없이 run()을 직접 돌리는 테스트가 읽는 결과 상태.
        self.result = "pending"
        self.result_path = ""
        self.result_error = ""

    def request_cancel(self) -> None:
        self._cancel_event.set()

    def run(self):  # noqa: D102 - QThread entry
        try:
            exporter = DataExporter(list(self._items))
            if self._kind == "excel":
                if hasattr(exporter, "export_excel"):
                    result = exporter.export_excel(
                        self._path,
                        self._template,
                        progress_callback=self._on_progress,
                        should_cancel=self._cancel_event.is_set,
                    )
                else:
                    result = exporter.to_excel(self._path, self._template)
            elif self._kind == "csv":
                if hasattr(exporter, "export_csv"):
                    result = exporter.export_csv(
                        self._path,
                        self._template,
                        progress_callback=self._on_progress,
                        should_cancel=self._cancel_event.is_set,
                    )
                else:
                    result = exporter.to_csv(self._path, self._template)
            else:
                # R6: JSON도 직렬화 전후로 취소를 확인한다(진행률은 양 끝만 보고).
                if hasattr(exporter, "export_json"):
                    result = exporter.export_json(
                        self._path,
                        progress_callback=self._on_progress,
                        should_cancel=self._cancel_event.is_set,
                    )
                else:
                    if self._cancel_event.is_set():
                        raise ExportCancelled("사용자가 저장을 취소했습니다.")
                    result = exporter.to_json(self._path)
        except ExportCancelled as exc:
            self.result = "cancelled"
            self.result_error = str(exc)
            self.cancelled.emit()
            return
        except Exception as exc:  # noqa: BLE001 - 결과를 시그널로 전달한다
            self.result = "error"
            self.result_error = str(exc)
            self.finished_error.emit(str(exc))
            return

        ok = bool(getattr(result, "ok", result))
        error = str(
            getattr(result, "error", "") or getattr(exporter, "last_error", "") or ""
        )
        if self._cancel_event.is_set():
            # 취소가 늦게 들어와 저장이 끝난 경우도 취소로 알린다.
            self.result = "cancelled"
            self.result_error = "사용자가 저장을 취소했습니다."
            self.cancelled.emit()
            return
        if ok:
            self.result = "ok"
            self.result_path = str(getattr(result, "path", None) or self._path or "")
            self.finished_ok.emit(self.result_path)
        else:
            self.result = "error"
            self.result_error = error or "파일을 저장하지 못했습니다."
            self.finished_error.emit(self.result_error)

    def _on_progress(self, done: int, total: int) -> None:
        try:
            self.progress.emit(int(done), int(total))
        except (AttributeError, RuntimeError, TypeError, ValueError):
            pass
