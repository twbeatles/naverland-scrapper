from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.ui.app import *  # noqa: F403


class AppStatsScheduleConfigMixin:
    if TYPE_CHECKING:

        def __getattr__(self, name: str) -> Any: ...

    @staticmethod
    def should_record_schedule_slot(reason) -> bool:
        """지속 실패 사유면 슬롯 기록 대상이다.

        같은 슬롯(날짜·시각·대상)에서는 다시 시도해도 결과가 같으므로,
        슬롯을 기록해 catch-up 윈도우 안의 반복 시도를 멈춘다.
        (리바인드 후 클래스명 참조가 불가하므로 판정 집합은 리터럴로 둔다.)
        """
        return str(reason or "") in {
            "missing_geo_asset_type",
            "missing_group",
            "no_target",
            "no_trade_type",
            "invalid_filter",
        }

    @staticmethod
    def schedule_busy_retry_due(
        last_attempt_mono, now_mono, cooldown_seconds=120
    ) -> bool:
        """busy 재시도 시점이 됐는지 판정한다(순수 함수, 기본 120초)."""
        if last_attempt_mono is None:
            return True
        try:
            return (float(now_mono) - float(last_attempt_mono)) >= float(
                cooldown_seconds
            )
        except (TypeError, ValueError):
            return True

    def _collect_schedule_config(self: Any):
        mode = str(self.schedule_mode_combo.currentData() or "complex")
        current = settings.get("schedule_config", {}) or {}
        return {
            "enabled": bool(self.check_schedule.isChecked()),
            "mode": mode,
            "time": self.time_edit.time().toString("HH:mm"),
            "group_id": self.schedule_group_combo.currentData(),
            "last_run_slot": str(current.get("last_run_slot", "") or ""),
            "last_run_at": str(current.get("last_run_at", "") or ""),
            "geo": {
                "lat": float(self.schedule_geo_lat.value()),
                "lon": float(self.schedule_geo_lon.value()),
                "zoom": int(self.schedule_geo_zoom.value()),
                "rings": int(self.schedule_geo_rings.value()),
                "step_px": int(self.schedule_geo_step.value()),
                "dwell_ms": int(self.schedule_geo_dwell.value()),
                "asset_types": self._selected_schedule_geo_assets(),
            },
        }

    def _collect_schedule_conditions(self: Any) -> dict[str, Any]:
        from src.core.managers_parts.schedule_normalize import (
            _normalize_schedule_conditions,
        )

        stored = settings.get("schedule_conditions", {}) or {}
        policy_widget = getattr(self, "schedule_filter_policy_combo", None)
        if policy_widget is not None:
            policy = str(policy_widget.currentData() or "manual")
        else:
            policy = str(stored.get("policy", "manual") or "manual")
        trade_boxes = [
            getattr(self, "schedule_trade_trade", None),
            getattr(self, "schedule_trade_jeonse", None),
            getattr(self, "schedule_trade_monthly", None),
        ]
        if any(box is None for box in trade_boxes):
            raw_trades = stored.get("trade_types")
            trade_types = (
                list(raw_trades) if isinstance(raw_trades, list) else raw_trades
            )
        else:
            trade_types = []
            for name, box in zip(("매매", "전세", "월세"), trade_boxes, strict=True):
                assert box is not None
                if bool(box.isChecked()):
                    trade_types.append(name)
        merged = {
            "policy": policy,
            "trade_types": trade_types,
            "area_filter": stored.get("area_filter", {}),
            "price_filter": stored.get("price_filter", {}),
        }
        return _normalize_schedule_conditions(merged)

    def _save_schedule_config(self: Any, *_args):
        if bool(getattr(self, "_schedule_hydrating", False)):
            return settings.get("schedule_config", {}) or {}
        config = self._collect_schedule_config()
        if str(
            config.get("mode", "complex") or "complex"
        ) == "geo_sweep" and not self._normalize_geo_asset_types(
            config["geo"].get("asset_types", []), default_to_all=False
        ):
            QMessageBox.warning(
                self,
                "주택 종류를 선택해 주세요",
                "아파트 또는 빌라·연립 중 하나 이상 선택해 주세요.",
            )
            self.status_bar.showMessage(
                "예약 설정을 저장하지 않았습니다. 주택 종류를 하나 이상 선택해 주세요."
            )
            # 저장되지 않은 화면 값을 되돌린다(저장 유발 없음).
            self._hydrate_schedule_widgets()
            return settings.get("schedule_config", {}) or {}
        conditions = self._collect_schedule_conditions()
        from src.core.managers_parts.schedule_normalize import (
            validate_schedule_conditions,
        )

        issues = validate_schedule_conditions(conditions)
        if issues:
            QMessageBox.warning(
                self,
                "예약 조건을 확인해 주세요",
                "\n".join(issues),
            )
            self.status_bar.showMessage(
                "예약 설정을 저장하지 않았습니다. 예약 조건을 확인해 주세요."
            )
            # 저장되지 않은 화면 값을 되돌린다(저장 유발 없음).
            self._hydrate_schedule_widgets()
            return settings.get("schedule_config", {}) or {}
        settings.update(
            {
                "schedule_config": config,
                "schedule_conditions": conditions,
                "schedule_geo_lat": config["geo"]["lat"],
                "schedule_geo_lon": config["geo"]["lon"],
            }
        )
        self._refresh_schedule_conditions_summary(conditions)
        return config

    def _refresh_schedule_conditions_summary(self: Any, conditions=None):
        from src.core.managers_parts.schedule_normalize import (
            summarize_schedule_conditions,
        )

        if conditions is None:
            conditions = settings.get("schedule_conditions", {}) or {}
        summary_label = getattr(self, "schedule_conditions_summary", None)
        if summary_label is not None:
            try:
                summary_label.setText(summarize_schedule_conditions(conditions))
            except (AttributeError, RuntimeError, TypeError, ValueError):
                pass
        legacy_label = getattr(self, "schedule_legacy_notice", None)
        if legacy_label is not None:
            try:
                is_manual = (
                    str((conditions or {}).get("policy", "manual") or "manual")
                    != "explicit"
                )
                legacy_label.setVisible(bool(is_manual))
            except (AttributeError, RuntimeError, TypeError, ValueError):
                pass
        explicit_panel = getattr(self, "schedule_explicit_panel", None)
        if explicit_panel is not None:
            try:
                is_explicit = (
                    str((conditions or {}).get("policy", "manual") or "manual")
                    == "explicit"
                )
                explicit_panel.setVisible(is_explicit)
                # 기존 방식일 때는 바로 아래 안내문이 같은 내용을 더 자세히 말한다.
                if summary_label is not None:
                    summary_label.setVisible(is_explicit)
            except (AttributeError, RuntimeError, TypeError, ValueError):
                pass

    def _on_schedule_policy_changed(self: Any, *_args):
        if bool(getattr(self, "_schedule_hydrating", False)):
            return
        policy_widget = getattr(self, "schedule_filter_policy_combo", None)
        policy = (
            str(policy_widget.currentData() or "manual")
            if policy_widget is not None
            else "manual"
        )
        if policy == "explicit":
            # 처음 바꾸면 지금 수동 화면 값을 그대로 가져온다.
            self._copy_manual_conditions_to_schedule(silent=True)
            return
        self._refresh_schedule_conditions_summary({"policy": "manual"})
        self._save_schedule_config()

    def _copy_manual_conditions_to_schedule(self: Any, silent: bool = False):
        """현재 모드의 수동 화면 조건을 예약 전용 조건으로 복사한다."""
        from src.core.managers_parts.schedule_normalize import (
            _normalize_schedule_trade_types,
            ui_filter_state_to_engine,
        )

        mode_widget = getattr(self, "schedule_mode_combo", None)
        mode = (
            str(mode_widget.currentData() or "complex")
            if mode_widget is not None
            else "complex"
        )
        tab = self.crawler_tab if mode != "geo_sweep" else getattr(self, "geo_tab", None)
        if tab is None:
            return
        try:
            trades = []
            if bool(getattr(tab, "check_trade", None) is not None and tab.check_trade.isChecked()):
                trades.append("매매")
            if bool(getattr(tab, "check_jeonse", None) is not None and tab.check_jeonse.isChecked()):
                trades.append("전세")
            if bool(getattr(tab, "check_monthly", None) is not None and tab.check_monthly.isChecked()):
                trades.append("월세")
            filter_state = (
                tab.get_filter_state()
                if callable(getattr(tab, "get_filter_state", None))
                else {}
            )
            area, price = ui_filter_state_to_engine(
                (filter_state or {}).get("area", {}),
                (filter_state or {}).get("price", {}),
            )
        except (AttributeError, RuntimeError, TypeError, ValueError):
            return
        trade_trade = getattr(self, "schedule_trade_trade", None)
        trade_jeonse = getattr(self, "schedule_trade_jeonse", None)
        trade_monthly = getattr(self, "schedule_trade_monthly", None)
        previous_hydrating = bool(getattr(self, "_schedule_hydrating", False))
        self._schedule_hydrating = True
        try:
            if trade_trade is not None:
                trade_trade.setChecked("매매" in trades)
            if trade_jeonse is not None:
                trade_jeonse.setChecked("전세" in trades)
            if trade_monthly is not None:
                trade_monthly.setChecked("월세" in trades)
            policy_widget = getattr(self, "schedule_filter_policy_combo", None)
            if policy_widget is not None:
                index = policy_widget.findData("explicit")
                if index >= 0:
                    policy_widget.setCurrentIndex(index)
        finally:
            self._schedule_hydrating = previous_hydrating
        conditions = {
            "policy": "explicit",
            "trade_types": _normalize_schedule_trade_types(trades),
            "area_filter": area,
            "price_filter": price,
        }
        settings.update({"schedule_conditions": conditions})
        self._refresh_schedule_conditions_summary(conditions)
        if not silent:
            show_toast = getattr(self, "show_toast", None)
            if callable(show_toast):
                try:
                    show_toast(
                        "수동 화면의 거래·필터 조건을 예약 조건으로 가져왔습니다.",
                        toast_type="success",
                    )
                except (AttributeError, RuntimeError, TypeError, ValueError):
                    pass

    def _schedule_target_descriptor(self: Any, config: dict[str, Any]) -> str:
        mode = str(config.get("mode", "complex") or "complex")
        if mode == "geo_sweep":
            geo = config.get("geo", {}) if isinstance(config.get("geo"), dict) else {}
            raw_asset_types = geo.get("asset_types", ["APT", "VL"])
            asset_types = self._normalize_geo_asset_types(
                raw_asset_types,
                default_to_all=raw_asset_types is None,
            )
            return (
                f"{float(geo.get('lat', 37.5608)):.6f}/"
                f"{float(geo.get('lon', 126.9888)):.6f}/"
                f"{int(geo.get('zoom', 15))}/"
                f"{int(geo.get('rings', 1))}/"
                f"{int(geo.get('step_px', 480))}/"
                f"{int(geo.get('dwell_ms', 600))}/"
                f"{','.join(asset_types)}"
            )
        return str(config.get("group_id", "") or "")

    def _schedule_slot_for(self: Any, config: dict[str, Any], now_dt=None) -> str:
        current_dt = now_dt or datetime.now()
        time_text = str(config.get("time", "09:00") or "09:00")
        mode = str(config.get("mode", "complex") or "complex")
        target = self._schedule_target_descriptor(config)
        return f"{current_dt.strftime('%Y-%m-%d')}|{time_text}|{mode}|{target}"

    def _remember_schedule_skip(
        self: Any, slot: str, reason: str, message: str
    ) -> None:
        notice_key = (slot, reason)
        if getattr(self, "_schedule_skip_notice_key", None) == notice_key:
            return
        self._schedule_skip_notice_key = notice_key
        self.status_bar.showMessage(message)
        ui_logger.info(f"{message} [slot={slot}]")

    def _hydrate_schedule_widgets(self: Any) -> None:
        """저장된 예약 설정을 화면 위젯에 올린다. 저장 유발 없음(실패 복원용)."""
        previous_hydrating = bool(getattr(self, "_schedule_hydrating", False))
        self._schedule_hydrating = True
        try:
            self._hydrate_schedule_widgets_locked()
        finally:
            self._schedule_hydrating = previous_hydrating

    def _hydrate_schedule_widgets_locked(self: Any) -> None:
        config = settings.get("schedule_config", {}) or {}
        mode = str(config.get("mode", "complex") or "complex")
        time_text = str(config.get("time", "09:00") or "09:00")
        geo_config = (
            config.get("geo", {}) if isinstance(config.get("geo"), dict) else {}
        )
        self.check_schedule.blockSignals(True)
        self.time_edit.blockSignals(True)
        self.schedule_mode_combo.blockSignals(True)
        self.schedule_group_combo.blockSignals(True)
        self.schedule_geo_lat.blockSignals(True)
        self.schedule_geo_lon.blockSignals(True)
        self.schedule_geo_zoom.blockSignals(True)
        self.schedule_geo_rings.blockSignals(True)
        self.schedule_geo_step.blockSignals(True)
        self.schedule_geo_dwell.blockSignals(True)
        self.schedule_geo_asset_apt.blockSignals(True)
        self.schedule_geo_asset_vl.blockSignals(True)
        policy_combo = getattr(self, "schedule_filter_policy_combo", None)
        trade_trade = getattr(self, "schedule_trade_trade", None)
        trade_jeonse = getattr(self, "schedule_trade_jeonse", None)
        trade_monthly = getattr(self, "schedule_trade_monthly", None)
        if policy_combo is not None:
            policy_combo.blockSignals(True)
        for widget in (trade_trade, trade_jeonse, trade_monthly):
            if widget is not None:
                widget.blockSignals(True)
        try:
            self.check_schedule.setChecked(bool(config.get("enabled", False)))
            parsed_time = QTime.fromString(time_text, "HH:mm")
            self.time_edit.setTime(
                parsed_time if parsed_time.isValid() else QTime(9, 0)
            )

            mode_index = self.schedule_mode_combo.findData(mode)
            self.schedule_mode_combo.setCurrentIndex(
                mode_index if mode_index >= 0 else 0
            )

            gid = config.get("group_id")
            if gid is not None:
                group_index = self.schedule_group_combo.findData(gid)
                if group_index >= 0:
                    self.schedule_group_combo.setCurrentIndex(group_index)

            lat = geo_config.get("lat", settings.get("schedule_geo_lat", 37.5608))
            lon = geo_config.get("lon", settings.get("schedule_geo_lon", 126.9888))
            zoom = geo_config.get("zoom", settings.get("geo_default_zoom", 15))
            rings = geo_config.get("rings", settings.get("geo_grid_rings", 1))
            step_px = geo_config.get("step_px", settings.get("geo_grid_step_px", 480))
            dwell_ms = geo_config.get(
                "dwell_ms", settings.get("geo_sweep_dwell_ms", 600)
            )
            default_asset_types = settings.get("geo_asset_types", ["APT", "VL"])
            asset_types = geo_config.get("asset_types", default_asset_types)
            try:
                self.schedule_geo_lat.setValue(float(lat))
            except (TypeError, ValueError):
                self.schedule_geo_lat.setValue(37.5608)
            try:
                self.schedule_geo_lon.setValue(float(lon))
            except (TypeError, ValueError):
                self.schedule_geo_lon.setValue(126.9888)
            try:
                self.schedule_geo_zoom.setValue(int(zoom))
            except (TypeError, ValueError):
                self.schedule_geo_zoom.setValue(15)
            try:
                self.schedule_geo_rings.setValue(int(rings))
            except (TypeError, ValueError):
                self.schedule_geo_rings.setValue(1)
            try:
                self.schedule_geo_step.setValue(int(step_px))
            except (TypeError, ValueError):
                self.schedule_geo_step.setValue(480)
            try:
                self.schedule_geo_dwell.setValue(int(dwell_ms))
            except (TypeError, ValueError):
                self.schedule_geo_dwell.setValue(600)
            self._set_schedule_geo_assets(asset_types)
            from src.core.managers_parts.schedule_normalize import (
                _normalize_schedule_conditions,
            )

            conditions = _normalize_schedule_conditions(
                settings.get("schedule_conditions", {}) or {}
            )
            if policy_combo is not None:
                index = policy_combo.findData(conditions.get("policy", "manual"))
                if index >= 0:
                    policy_combo.setCurrentIndex(index)
            stored_trades = conditions.get("trade_types")
            if stored_trades is None:
                checked = {"매매": True, "전세": True, "월세": False}
            else:
                checked = {name: (name in stored_trades) for name in ("매매", "전세", "월세")}
            if trade_trade is not None:
                trade_trade.setChecked(bool(checked["매매"]))
            if trade_jeonse is not None:
                trade_jeonse.setChecked(bool(checked["전세"]))
            if trade_monthly is not None:
                trade_monthly.setChecked(bool(checked["월세"]))
            self._refresh_schedule_conditions_summary(conditions)
        finally:
            self.check_schedule.blockSignals(False)
            self.time_edit.blockSignals(False)
            self.schedule_mode_combo.blockSignals(False)
            self.schedule_group_combo.blockSignals(False)
            self.schedule_geo_lat.blockSignals(False)
            self.schedule_geo_lon.blockSignals(False)
            self.schedule_geo_zoom.blockSignals(False)
            self.schedule_geo_rings.blockSignals(False)
            self.schedule_geo_step.blockSignals(False)
            self.schedule_geo_dwell.blockSignals(False)
            self.schedule_geo_asset_apt.blockSignals(False)
            self.schedule_geo_asset_vl.blockSignals(False)
            if policy_combo is not None:
                policy_combo.blockSignals(False)
            for widget in (trade_trade, trade_jeonse, trade_monthly):
                if widget is not None:
                    widget.blockSignals(False)

    def _load_schedule_config(self: Any):
        # 로드는 화면 반영만 한다. 끝의 모드 갱신이 저장을 부르지 않게
        # 하이드레이션 플래그를 유지한다(저장 유발 금지).
        previous_hydrating = bool(getattr(self, "_schedule_hydrating", False))
        self._schedule_hydrating = True
        try:
            self._hydrate_schedule_widgets_locked()
            self._on_schedule_mode_changed()
        finally:
            self._schedule_hydrating = previous_hydrating

    def _load_schedule_groups(self: Any):
        current_gid = self.schedule_group_combo.currentData()
        selected = False
        previous_hydrating = bool(getattr(self, "_schedule_hydrating", False))
        self._schedule_hydrating = True
        self.schedule_group_combo.blockSignals(True)
        try:
            # 안내 문구가 있으면 Qt가 첫 항목을 자동으로 고르지 않으므로 먼저 지운다.
            self.schedule_group_combo.setPlaceholderText("")
            self.schedule_group_combo.clear()
            for gid, name, _ in self.db.get_all_groups():
                self.schedule_group_combo.addItem(name, gid)
            if current_gid is not None:
                idx = self.schedule_group_combo.findData(current_gid)
                if idx >= 0:
                    self.schedule_group_combo.setCurrentIndex(idx)
                    selected = True
            if not selected:
                saved_gid = (settings.get("schedule_config", {}) or {}).get("group_id")
                if saved_gid is not None:
                    idx = self.schedule_group_combo.findData(saved_gid)
                    if idx >= 0:
                        self.schedule_group_combo.setCurrentIndex(idx)
                        selected = True
            if not selected:
                try:
                    self.schedule_group_combo.setCurrentIndex(-1)
                    if self.schedule_group_combo.count() > 0:
                        self.schedule_group_combo.setPlaceholderText("묶음을 고르세요")
                except Exception:
                    pass
        finally:
            self.schedule_group_combo.blockSignals(False)
        self._update_schedule_state()
        self._schedule_hydrating = previous_hydrating

    def _on_schedule_mode_changed(self: Any, *_args):
        mode = str(self.schedule_mode_combo.currentData() or "complex")
        self.schedule_group_widget.setVisible(mode == "complex")
        self.schedule_geo_widget.setVisible(mode == "geo_sweep")
        self._update_schedule_state()
        self._save_schedule_config()
