from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.ui.app import *  # noqa: F403


class AppStatsScheduleGroupStateMixin:
    if TYPE_CHECKING:

        def __getattr__(self, name: str) -> Any: ...

    def _update_group_empty_state(self: Any):
        has_groups = self.group_list.count() > 0
        if hasattr(self, "group_empty_label"):
            self.group_empty_label.setVisible(not has_groups)
        self.group_list.setEnabled(has_groups)
        if not has_groups:
            self.group_complex_table.setRowCount(0)
            self._update_group_complex_empty_state(0)

    def _update_group_action_state(self: Any):
        has_selection = self.group_list.currentRow() >= 0
        has_groups = self.group_list.count() > 0
        if hasattr(self, "group_btn_delete"):
            self.group_btn_delete.setEnabled(has_selection)
        if hasattr(self, "group_btn_add"):
            self.group_btn_add.setEnabled(has_groups)
        if hasattr(self, "group_btn_add_multi"):
            self.group_btn_add_multi.setEnabled(has_groups)
        if not has_groups:
            if hasattr(self, "group_btn_remove"):
                self.group_btn_remove.setEnabled(False)

    def _update_group_complex_empty_state(self: Any, count):
        is_empty = count == 0
        if hasattr(self, "group_complex_empty_label"):
            self.group_complex_empty_label.setVisible(is_empty)
        self.group_complex_table.setEnabled(not is_empty)

    def _update_group_complex_action_state(self: Any):
        has_selection = self.group_complex_table.currentRow() >= 0
        if hasattr(self, "group_btn_remove"):
            self.group_btn_remove.setEnabled(has_selection)

    def _update_schedule_state(self: Any):
        mode = str(self.schedule_mode_combo.currentData() or "complex")
        has_groups = self.schedule_group_combo.count() > 0
        can_run = mode == "geo_sweep" or has_groups
        self.check_schedule.setEnabled(can_run)
        self.time_edit.setEnabled(can_run)
        self.schedule_mode_combo.setEnabled(True)
        self.schedule_group_combo.setEnabled(mode == "complex" and has_groups)
        self.schedule_geo_lat.setEnabled(mode == "geo_sweep")
        self.schedule_geo_lon.setEnabled(mode == "geo_sweep")
        if hasattr(self, "schedule_empty_label"):
            self.schedule_empty_label.setVisible(mode == "complex" and not has_groups)
        skip_label = getattr(self, "schedule_skip_label", None)
        if skip_label is not None:
            try:
                last_skip = settings.get("schedule_last_skip", {}) or {}
            except Exception:
                last_skip = {}
            if isinstance(last_skip, dict) and last_skip.get("slot"):
                # 리바인드 후 모듈 전역 참조가 불가하므로 라벨은 리터럴로 둔다.
                reason_text = {
                    "busy": "다른 수집이 진행 중이어서",
                    "missing_geo_asset_type": "주택 종류가 선택되지 않아",
                    "missing_group": "수집할 묶음이 없어",
                    "no_target": "묶음에 수집할 단지가 없어",
                    "no_trade_type": "거래 종류가 선택되지 않아",
                }.get(str(last_skip.get("reason", "")), "예약 조건이 맞지 않아")
                at_text = str(last_skip.get("at", "") or "").strip()
                suffix = f" ({at_text})" if at_text else ""
                skip_label.setText(
                    f"최근 예약을 건너뛰었습니다{suffix}: {reason_text} 건너뛰었습니다."
                )
                skip_label.setVisible(True)
            else:
                skip_label.setVisible(False)
