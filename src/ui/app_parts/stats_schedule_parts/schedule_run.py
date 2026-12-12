from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.ui.app import *  # noqa: F403


class AppStatsScheduleRunMixin:
    if TYPE_CHECKING:

        def __getattr__(self, name: str) -> Any: ...

    def _snapshot_crawler_tasks(self: Any) -> tuple[list[tuple[str, str, str]], int]:
        rows: list[tuple[str, str, str]] = []
        table = getattr(getattr(self, "crawler_tab", None), "table_list", None)
        if table is None:
            return rows, -1
        for row in range(table.rowCount()):
            name_item = table.item(row, 0)
            cid_item = table.item(row, 1)
            asset_item = table.item(row, 2)
            asset_type = (
                str(asset_item.text() if asset_item else "APT").strip().upper() or "APT"
            )
            if asset_type not in {"APT", "VL"}:
                asset_type = "APT"
            rows.append(
                (
                    name_item.text() if name_item else "",
                    cid_item.text() if cid_item else "",
                    asset_type,
                )
            )
        return rows, table.currentRow()

    def _restore_crawler_tasks(
        self: Any, rows: list[tuple[str, ...]], current_row: int = -1
    ) -> None:
        if not hasattr(self, "crawler_tab"):
            return
        self.crawler_tab.clear_tasks()
        for row in rows:
            name = row[0] if len(row) >= 1 else ""
            cid = row[1] if len(row) >= 2 else ""
            asset_type = row[2] if len(row) >= 3 else "APT"
            self.crawler_tab._append_task_row(str(name), str(cid), str(asset_type))
        if rows and 0 <= current_row < len(rows):
            self.crawler_tab.table_list.selectRow(current_row)
        elif getattr(self.crawler_tab, "table_list", None) is not None:
            self.crawler_tab.table_list.clearSelection()

    def _mark_schedule_run_started(
        self: Any, config: dict[str, Any], slot: str
    ) -> None:
        config["last_run_slot"] = slot
        config["last_run_at"] = DateTimeHelper.now_string()
        self._schedule_skip_notice_key = None
        settings.update(
            {
                "schedule_config": config,
                "schedule_geo_lat": config["geo"]["lat"],
                "schedule_geo_lon": config["geo"]["lon"],
                # 성공적으로 시작했으므로 이전 건너뜀 요약을 지운다.
                "schedule_last_skip": {},
            }
        )

    def _mark_schedule_slot_skipped(
        self: Any, config: dict[str, Any], slot: str, reason: str, message: str
    ) -> None:
        """ISSUE-001: 지속 실패 슬롯을 기록해 같은 윈도우에서 다시 시도하지 않는다."""
        self._remember_schedule_skip(slot, reason, message)
        try:
            config["last_run_slot"] = slot
        except (TypeError, AttributeError):
            return
        settings.update(
            {
                "schedule_config": config,
                "schedule_last_skip": {
                    "slot": slot,
                    "reason": str(reason or ""),
                    "at": DateTimeHelper.now_string(),
                    "message": str(message or ""),
                },
            }
        )

    # 예약 조건 컨트롤 이름(두 수집 탭 공통).
    _SCHEDULE_CONDITION_CHECKBOXES = (
        "check_trade",
        "check_jeonse",
        "check_monthly",
        "check_area_filter",
        "check_price_filter",
    )
    _SCHEDULE_CONDITION_SPINS = (
        "spin_area_min",
        "spin_area_max",
        "spin_trade_min",
        "spin_trade_max",
        "spin_jeonse_min",
        "spin_jeonse_max",
        "spin_monthly_deposit_min",
        "spin_monthly_deposit_max",
        "spin_monthly_rent_min",
        "spin_monthly_rent_max",
    )

    def _snapshot_tab_conditions(self: Any, tab: Any) -> dict:
        """수동 화면의 거래·필터 값을 복사해 둔다(예약 실행 후 복원용)."""
        snapshot: dict = {"checks": {}, "spins": {}}
        for name in self._SCHEDULE_CONDITION_CHECKBOXES:
            box = getattr(tab, name, None)
            try:
                snapshot["checks"][name] = (
                    bool(box.isChecked()) if box is not None else None
                )
            except (AttributeError, RuntimeError, TypeError):
                snapshot["checks"][name] = None
        for name in self._SCHEDULE_CONDITION_SPINS:
            spin = getattr(tab, name, None)
            try:
                snapshot["spins"][name] = int(spin.value()) if spin is not None else None
            except (AttributeError, RuntimeError, TypeError, ValueError):
                snapshot["spins"][name] = None
        return snapshot

    def _apply_tab_conditions(
        self: Any,
        tab: Any,
        trade_types,
        area_filter: dict,
        price_filter: dict,
    ) -> None:
        """예약 조건을 수동 화면 컨트롤에 올린다(스레드는 이 값을 복사해 쓴다)."""
        trades = {str(trade or "") for trade in (trade_types or [])}
        area = area_filter if isinstance(area_filter, dict) else {}
        price = price_filter if isinstance(price_filter, dict) else {}
        monthly = price.get("월세", {}) if isinstance(price.get("월세"), dict) else {}
        sale = price.get("매매", {}) if isinstance(price.get("매매"), dict) else {}
        jeonse = price.get("전세", {}) if isinstance(price.get("전세"), dict) else {}
        values = {
            "check_trade": "매매" in trades,
            "check_jeonse": "전세" in trades,
            "check_monthly": "월세" in trades,
            "check_area_filter": bool(area.get("enabled", False)),
            "spin_area_min": area.get("min", 0),
            "spin_area_max": area.get("max", 0),
            "check_price_filter": bool(price.get("enabled", False)),
            "spin_trade_min": sale.get("min", 0),
            "spin_trade_max": sale.get("max", 0),
            "spin_jeonse_min": jeonse.get("min", 0),
            "spin_jeonse_max": jeonse.get("max", 0),
            "spin_monthly_deposit_min": monthly.get("deposit_min", 0),
            "spin_monthly_deposit_max": monthly.get("deposit_max", 0),
            "spin_monthly_rent_min": monthly.get("rent_min", 0),
            "spin_monthly_rent_max": monthly.get("rent_max", 0),
        }
        blocked: list = []
        for name in (
            self._SCHEDULE_CONDITION_CHECKBOXES + self._SCHEDULE_CONDITION_SPINS
        ):
            widget = getattr(tab, name, None)
            if widget is None:
                continue
            try:
                widget.blockSignals(True)
                blocked.append(widget)
            except (AttributeError, RuntimeError, TypeError):
                continue
        try:
            for name in self._SCHEDULE_CONDITION_CHECKBOXES:
                widget = getattr(tab, name, None)
                if widget is None or name not in values:
                    continue
                try:
                    widget.setChecked(bool(values[name]))
                except (AttributeError, RuntimeError, TypeError):
                    continue
            for name in self._SCHEDULE_CONDITION_SPINS:
                widget = getattr(tab, name, None)
                if widget is None or name not in values:
                    continue
                try:
                    widget.setValue(int(values[name] or 0))
                except (AttributeError, RuntimeError, TypeError, ValueError):
                    continue
        finally:
            for widget in blocked:
                try:
                    widget.blockSignals(False)
                except (AttributeError, RuntimeError, TypeError):
                    continue

    def _restore_tab_conditions(self: Any, tab: Any, snapshot: dict) -> None:
        """예약 실행 전 수동 화면 값을 되돌린다."""
        if not isinstance(snapshot, dict):
            return
        checks = snapshot.get("checks", {}) or {}
        spins = snapshot.get("spins", {}) or {}
        blocked: list = []
        for name in (
            self._SCHEDULE_CONDITION_CHECKBOXES + self._SCHEDULE_CONDITION_SPINS
        ):
            widget = getattr(tab, name, None)
            if widget is None:
                continue
            try:
                widget.blockSignals(True)
                blocked.append(widget)
            except (AttributeError, RuntimeError, TypeError):
                continue
        try:
            for name, value in checks.items():
                if value is None:
                    continue
                widget = getattr(tab, name, None)
                if widget is None:
                    continue
                try:
                    widget.setChecked(bool(value))
                except (AttributeError, RuntimeError, TypeError):
                    continue
            for name, value in spins.items():
                if value is None:
                    continue
                widget = getattr(tab, name, None)
                if widget is None:
                    continue
                try:
                    widget.setValue(int(value))
                except (AttributeError, RuntimeError, TypeError, ValueError):
                    continue
        finally:
            for widget in blocked:
                try:
                    widget.blockSignals(False)
                except (AttributeError, RuntimeError, TypeError):
                    continue
            try:
                refresh = getattr(tab, "_refresh_filter_feedback", None)
                if callable(refresh):
                    refresh()
            except (AttributeError, RuntimeError, TypeError):
                pass

    def _resolve_scheduled_conditions(self: Any, tab: Any):
        """예약 실행에 쓸 (거래, 면적필터, 가격필터, 전용여부)를 정한다.

        예약 전용이면 저장된 조건을, 기존 방식이면 지금 수동 화면 값을 쓴다.
        """
        from src.core.managers_parts.schedule_normalize import (
            _normalize_engine_area_filter,
            _normalize_engine_price_filter,
            _normalize_schedule_conditions,
        )

        conditions = _normalize_schedule_conditions(
            settings.get("schedule_conditions", {}) or {}
        )
        if str(conditions.get("policy", "manual") or "manual") == "explicit":
            return (
                list(conditions.get("trade_types") or []),
                conditions.get("area_filter", {}),
                conditions.get("price_filter", {}),
                True,
            )
        trades: list[str] = []
        try:
            if tab.check_trade.isChecked():
                trades.append("매매")
            if tab.check_jeonse.isChecked():
                trades.append("전세")
            if tab.check_monthly.isChecked():
                trades.append("월세")
            area = {
                "enabled": bool(tab.check_area_filter.isChecked()),
                "min": int(tab.spin_area_min.value()),
                "max": int(tab.spin_area_max.value()),
            }
            price = {
                "enabled": bool(tab.check_price_filter.isChecked()),
                "매매": {
                    "min": int(tab.spin_trade_min.value()),
                    "max": int(tab.spin_trade_max.value()),
                },
                "전세": {
                    "min": int(tab.spin_jeonse_min.value()),
                    "max": int(tab.spin_jeonse_max.value()),
                },
                "월세": {
                    "deposit_min": int(tab.spin_monthly_deposit_min.value()),
                    "deposit_max": int(tab.spin_monthly_deposit_max.value()),
                    "rent_min": int(tab.spin_monthly_rent_min.value()),
                    "rent_max": int(tab.spin_monthly_rent_max.value()),
                },
            }
        except (AttributeError, RuntimeError, TypeError, ValueError):
            return [], {"enabled": False}, {"enabled": False}, False
        return (
            trades,
            _normalize_engine_area_filter(area),
            _normalize_engine_price_filter(price),
            False,
        )

    def _check_schedule(self: Any):
        if not self.check_schedule.isChecked():
            self.is_scheduled_run = False
            self._schedule_skip_notice_key = None
            return
        config = self._collect_schedule_config()
        mode = str(config.get("mode", "complex") or "complex")
        if mode == "complex" and self.schedule_group_combo.count() == 0:
            self.is_scheduled_run = False
            self._schedule_skip_notice_key = None
            return

        current_dt = datetime.now()
        target_time = QTime.fromString(
            str(config.get("time", "09:00") or "09:00"), "HH:mm"
        )
        if not target_time.isValid():
            target_time = QTime(9, 0)
        target_dt = current_dt.replace(
            hour=target_time.hour(),
            minute=target_time.minute(),
            second=0,
            microsecond=0,
        )
        catchup_deadline = target_dt + timedelta(
            minutes=self.SCHEDULE_CATCHUP_WINDOW_MINUTES
        )
        if current_dt < target_dt or current_dt >= catchup_deadline:
            self.is_scheduled_run = False
            self._schedule_skip_notice_key = None
            return

        slot = self._schedule_slot_for(config, current_dt)
        if str(config.get("last_run_slot", "") or "") == slot:
            self.is_scheduled_run = False
            self._schedule_skip_notice_key = None
            return

        self.is_scheduled_run = bool(self._run_scheduled(slot=slot))

    def _run_scheduled(self: Any, slot: str | None = None) -> bool:
        config = self._collect_schedule_config()
        mode = str(config.get("mode", "complex") or "complex")
        active_slot = slot or self._schedule_slot_for(config)
        from src.core.crawl_lock import get_crawl_lock

        crawler_running = bool(
            hasattr(self, "crawler_tab")
            and getattr(self.crawler_tab, "crawler_thread", None)
            and self.crawler_tab.crawler_thread.isRunning()
        )
        geo_running = bool(
            hasattr(self, "geo_tab")
            and getattr(self.geo_tab, "crawler_thread", None)
            and self.geo_tab.crawler_thread.isRunning()
        )
        lock_held = get_crawl_lock().is_held()
        if crawler_running or geo_running or lock_held:
            # 일시적 busy: 슬롯은 비워 두되 120초 쿨다운으로 재시도를 늦춘다.
            if not self.schedule_busy_retry_due(
                getattr(self, "_last_schedule_busy_attempt", None),
                time.monotonic(),
            ):
                return False
            self._last_schedule_busy_attempt = time.monotonic()
            self._remember_schedule_skip(
                active_slot,
                "busy",
                "다른 수집이 진행 중이라 이번 예약 수집은 건너뛰었습니다.",
            )
            return False

        if mode == "geo_sweep":
            geo = config.get("geo", {}) if isinstance(config.get("geo"), dict) else {}
            raw_asset_types = geo.get("asset_types", None)
            asset_types = self._normalize_geo_asset_types(
                raw_asset_types,
                default_to_all=raw_asset_types is None,
            )
            if not asset_types:
                self._mark_schedule_slot_skipped(
                    config,
                    active_slot,
                    "missing_geo_asset_type",
                    "예약 수집을 시작하지 못했습니다. 「예약 수집」에서 주택 종류를 하나 이상 선택해 주세요.",
                )
                return False
            trade_types, area_filter, price_filter, _explicit = (
                self._resolve_scheduled_conditions(self.geo_tab)
            )
            if not trade_types:
                self._mark_schedule_slot_skipped(
                    config,
                    active_slot,
                    "no_trade_type",
                    "예약 수집을 시작하지 못했습니다. 거래 종류(매매·전세·월세)를 하나 이상 선택해 주세요.",
                )
                return False
            from src.core.managers_parts.schedule_normalize import (
                validate_schedule_conditions,
            )

            range_issues = validate_schedule_conditions(
                {
                    "policy": "explicit",
                    "trade_types": trade_types,
                    "area_filter": area_filter,
                    "price_filter": price_filter,
                }
            )
            if range_issues:
                self._mark_schedule_slot_skipped(
                    config,
                    active_slot,
                    "invalid_filter",
                    "예약 수집을 시작하지 못했습니다. 예약 조건의 범위를 확인해 주세요: "
                    + " ".join(range_issues),
                )
                return False
            manual_snapshot = self._snapshot_tab_conditions(self.geo_tab)
            self.tabs.setCurrentWidget(self.geo_tab)
            self.geo_tab.apply_geo_profile(
                lat=float(geo.get("lat", self.schedule_geo_lat.value())),
                lon=float(geo.get("lon", self.schedule_geo_lon.value())),
                zoom=int(geo.get("zoom", settings.get("geo_default_zoom", 15) or 15)),
                rings=int(geo.get("rings", settings.get("geo_grid_rings", 1) or 1)),
                step_px=int(
                    geo.get("step_px", settings.get("geo_grid_step_px", 480) or 480)
                ),
                dwell_ms=int(
                    geo.get("dwell_ms", settings.get("geo_sweep_dwell_ms", 600) or 600)
                ),
                asset_types=asset_types,
                persist_last=False,
            )
            self._apply_tab_conditions(
                self.geo_tab, trade_types, area_filter, price_filter
            )
            try:
                started = bool(self.geo_tab.start_crawling())
            finally:
                # 거래·필터만 수동 값으로 되돌린다. 지리 위치·범위는 기존처럼
                # 예약 프로필을 그대로 둔다(스레드는 시작할 때 값을 복사한다).
                self._restore_tab_conditions(self.geo_tab, manual_snapshot)
            if started:
                try:
                    self.geo_tab._mark_current_run_scheduled(active_slot)
                except (AttributeError, RuntimeError, TypeError):
                    pass
                self._mark_schedule_run_started(config, active_slot)
                self.status_bar.showMessage("예약한 지도 범위 수집을 시작했습니다.")
                return True
            return False

        gid = config.get("group_id", self.schedule_group_combo.currentData())
        if gid is None:
            self._mark_schedule_slot_skipped(
                config,
                active_slot,
                "missing_group",
                "예약 수집을 시작하지 못했습니다. 「예약 수집」에서 수집할 묶음을 골라 주세요.",
            )
            return False

        trade_types, area_filter, price_filter, _explicit = (
            self._resolve_scheduled_conditions(self.crawler_tab)
        )
        if not trade_types:
            self._mark_schedule_slot_skipped(
                config,
                active_slot,
                "no_trade_type",
                "예약 수집을 시작하지 못했습니다. 거래 종류(매매·전세·월세)를 하나 이상 선택해 주세요.",
            )
            return False
        from src.core.managers_parts.schedule_normalize import (
            validate_schedule_conditions,
        )

        range_issues = validate_schedule_conditions(
            {
                "policy": "explicit",
                "trade_types": trade_types,
                "area_filter": area_filter,
                "price_filter": price_filter,
            }
        )
        if range_issues:
            self._mark_schedule_slot_skipped(
                config,
                active_slot,
                "invalid_filter",
                "예약 수집을 시작하지 못했습니다. 예약 조건의 범위를 확인해 주세요: "
                + " ".join(range_issues),
            )
            return False

        previous_rows, previous_current_row = self._snapshot_crawler_tasks()
        manual_conditions = self._snapshot_tab_conditions(self.crawler_tab)
        self.tabs.setCurrentWidget(self.crawler_tab)
        self.crawler_tab.clear_tasks()
        excluded_vl = 0
        loaded_count = 0
        engine_name = (
            str(settings.get("crawl_engine", "playwright") or "playwright")
            .strip()
            .lower()
            or "playwright"
        )
        for _, name, asset_type, cid, _ in self.db.get_complexes_in_group(gid):
            asset_token = str(asset_type or "APT").strip().upper() or "APT"
            if asset_token not in {"APT", "VL"}:
                asset_token = "APT"
            if engine_name == "selenium" and asset_token != "APT":
                excluded_vl += 1
                continue
            if self.crawler_tab.add_task(name, cid, asset_token):
                loaded_count += 1
        if excluded_vl > 0:
            msg = f"보조 엔진(Selenium)은 아파트만 수집할 수 있어 빌라 {excluded_vl}곳은 건너뛰었습니다."
            self.crawler_tab.append_log(msg, 20)
            self.status_bar.showMessage(msg)
            ui_logger.info(f"예약 작업 필터링: group={gid}, excluded_vl={excluded_vl}")
        if loaded_count <= 0:
            self._restore_crawler_tasks(previous_rows, previous_current_row)
            self._restore_tab_conditions(self.crawler_tab, manual_conditions)
            self._mark_schedule_slot_skipped(
                config,
                active_slot,
                "no_target",
                "예약 수집을 시작하지 못했습니다. 고른 묶음에 수집할 단지가 없습니다.",
            )
            return False
        self._apply_tab_conditions(
            self.crawler_tab, trade_types, area_filter, price_filter
        )
        try:
            started = bool(self.crawler_tab.start_crawling())
        finally:
            # 수동 대기 목록과 조건은 예약 대상과 무관하게 되돌린다.
            # 스레드는 시작할 때 목록·조건을 복사하므로 바로 복원해도 된다.
            self._restore_crawler_tasks(previous_rows, previous_current_row)
            self._restore_tab_conditions(self.crawler_tab, manual_conditions)
        if started:
            try:
                self.crawler_tab._mark_current_run_scheduled(active_slot)
            except (AttributeError, RuntimeError, TypeError):
                pass
            self._mark_schedule_run_started(config, active_slot)
            self.status_bar.showMessage("예약한 단지 묶음 수집을 시작했습니다.")
            return True
        return False
