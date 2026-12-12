from __future__ import annotations

from copy import deepcopy
from typing import Any

from src.core.managers_parts.schedule_defaults import DEFAULT_SETTINGS


def _normalize_schedule_asset_types(asset_types: Any) -> list[str]:
    if asset_types is None:
        return ["APT", "VL"]
    if isinstance(asset_types, str):
        candidates = [asset_types]
    else:
        candidates = list(asset_types or [])
    normalized: list[str] = []
    for asset in candidates:
        token = str(asset or "").strip().upper()
        if token in {"APT", "VL"} and token not in normalized:
            normalized.append(token)
    return normalized


def _normalize_schedule_config(value: Any) -> dict[str, Any]:
    default = deepcopy(DEFAULT_SETTINGS["schedule_config"])
    if not isinstance(value, dict):
        return default

    normalized = deepcopy(default)
    normalized["enabled"] = bool(value.get("enabled", default["enabled"]))
    normalized["mode"] = str(value.get("mode", default["mode"]) or default["mode"])
    normalized["time"] = str(value.get("time", default["time"]) or default["time"])
    normalized["group_id"] = value.get("group_id")
    normalized["last_run_slot"] = str(value.get("last_run_slot", "") or "")
    normalized["last_run_at"] = str(value.get("last_run_at", "") or "")

    geo_value = value.get("geo")
    if isinstance(geo_value, dict):
        geo = normalized["geo"]
        geo["lat"] = geo_value.get("lat", geo["lat"])
        geo["lon"] = geo_value.get("lon", geo["lon"])
        geo["zoom"] = geo_value.get("zoom", geo["zoom"])
        geo["rings"] = geo_value.get("rings", geo["rings"])
        geo["step_px"] = geo_value.get("step_px", geo["step_px"])
        geo["dwell_ms"] = geo_value.get("dwell_ms", geo["dwell_ms"])
        geo["asset_types"] = _normalize_schedule_asset_types(
            geo_value.get("asset_types", geo["asset_types"])
        )
    return normalized


def _clamp_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = int(default)
    return max(minimum, min(maximum, parsed))


#: 예약 거래 종류의 고정 순서(표시·저장 공통).
SCHEDULE_TRADE_ORDER = ("매매", "전세", "월세")


def _normalize_schedule_trade_types(value: Any) -> list[str] | None:
    """예약 거래 종류를 고정 순서로 정리한다. None이면 기존 방식(수동 화면 값)이다."""
    if value is None:
        return None
    if isinstance(value, str):
        candidates = [value]
    elif isinstance(value, (list, tuple, set)):
        candidates = list(value)
    else:
        return []
    normalized: list[str] = []
    for trade in candidates:
        token = str(trade or "").strip()
        if token in SCHEDULE_TRADE_ORDER and token not in normalized:
            normalized.append(token)
    ordered = [trade for trade in SCHEDULE_TRADE_ORDER if trade in normalized]
    return ordered


def _normalize_engine_area_filter(value: Any) -> dict[str, Any]:
    raw = value if isinstance(value, dict) else {}
    try:
        minimum = int(raw.get("min", 0) or 0)
    except (TypeError, ValueError):
        minimum = 0
    try:
        maximum = int(raw.get("max", 0) or 0)
    except (TypeError, ValueError):
        maximum = 0
    return {
        "enabled": bool(raw.get("enabled", False)),
        "min": max(0, minimum),
        "max": max(0, maximum),
    }


def _normalize_engine_price_filter(value: Any) -> dict[str, Any]:
    raw = value if isinstance(value, dict) else {}

    def _pair(section: Any) -> dict[str, int]:
        part = section if isinstance(section, dict) else {}
        try:
            minimum = int(part.get("min", 0) or 0)
        except (TypeError, ValueError):
            minimum = 0
        try:
            maximum = int(part.get("max", 0) or 0)
        except (TypeError, ValueError):
            maximum = 0
        return {"min": max(0, minimum), "max": max(0, maximum)}

    monthly_section = raw.get("월세")
    monthly_raw: dict[str, Any] = (
        monthly_section if isinstance(monthly_section, dict) else {}
    )
    try:
        deposit_min = int(
            monthly_raw.get("deposit_min", monthly_raw.get("min", 0)) or 0
        )
    except (TypeError, ValueError):
        deposit_min = 0
    try:
        deposit_max = int(
            monthly_raw.get("deposit_max", monthly_raw.get("max", 0)) or 0
        )
    except (TypeError, ValueError):
        deposit_max = 0
    try:
        rent_min = int(monthly_raw.get("rent_min", monthly_raw.get("min", 0)) or 0)
    except (TypeError, ValueError):
        rent_min = 0
    try:
        rent_max = int(monthly_raw.get("rent_max", monthly_raw.get("max", 0)) or 0)
    except (TypeError, ValueError):
        rent_max = 0
    return {
        "enabled": bool(raw.get("enabled", False)),
        "매매": _pair(raw.get("매매")),
        "전세": _pair(raw.get("전세")),
        "월세": {
            "deposit_min": max(0, deposit_min),
            "deposit_max": max(0, deposit_max),
            "rent_min": max(0, rent_min),
            "rent_max": max(0, rent_max),
        },
    }


def _normalize_schedule_conditions(value: Any) -> dict[str, Any]:
    """예약 전용 수집 조건을 정리한다. 낡은 설정(키 없음)은 수동 방식을 유지한다."""
    default = deepcopy(DEFAULT_SETTINGS["schedule_conditions"])
    if not isinstance(value, dict):
        return default
    normalized = deepcopy(default)
    policy = str(value.get("policy", "manual") or "manual").strip().lower()
    normalized["policy"] = "explicit" if policy == "explicit" else "manual"
    if "trade_types" in value:
        normalized["trade_types"] = _normalize_schedule_trade_types(
            value.get("trade_types")
        )
    else:
        normalized["trade_types"] = None
    normalized["area_filter"] = _normalize_engine_area_filter(
        value.get("area_filter")
    )
    normalized["price_filter"] = _normalize_engine_price_filter(
        value.get("price_filter")
    )
    return normalized


def validate_schedule_conditions(conditions: Any) -> list[str]:
    """예약 전용 조건의 문제를 사람이 읽을 수 있는 문장으로 돌려준다.

    수동 화면의 입력 검증과 같은 기준(거래 1개 이상·최소≤최대)을 쓴다.
    빈 목록이면 실행해도 된다.
    """
    issues: list[str] = []
    config = conditions if isinstance(conditions, dict) else {}
    if str(config.get("policy", "manual") or "manual") != "explicit":
        return issues
    trades = _normalize_schedule_trade_types(config.get("trade_types")) or []
    if not trades:
        issues.append("거래 종류를 하나 이상 선택해 주세요 (매매·전세·월세).")
        return issues
    area = _normalize_engine_area_filter(config.get("area_filter"))
    if area["enabled"] and area["min"] > area["max"]:
        issues.append(f"면적 범위가 뒤바뀌었습니다 ({area['min']} > {area['max']}).")
    price = _normalize_engine_price_filter(config.get("price_filter"))
    if price["enabled"]:
        for trade in trades:
            section = price.get(trade, {})
            if not isinstance(section, dict):
                continue
            if trade == "월세":
                if section["deposit_min"] > section["deposit_max"]:
                    issues.append(
                        "월세 보증금 범위가 뒤바뀌었습니다 "
                        f"({section['deposit_min']} > {section['deposit_max']})."
                    )
                if section["rent_min"] > section["rent_max"]:
                    issues.append(
                        "월세 월납 범위가 뒤바뀌었습니다 "
                        f"({section['rent_min']} > {section['rent_max']})."
                    )
            elif section.get("min", 0) > section.get("max", 0):
                issues.append(
                    f"{trade} 가격 범위가 뒤바뀌었습니다 "
                    f"({section.get('min', 0)} > {section.get('max', 0)})."
                )
    return issues


def ui_filter_state_to_engine(area_ui: Any, price_ui: Any) -> tuple[dict, dict]:
    """수동 화면의 필터 상태(UI 모양)를 엔진이 쓰는 모양으로 바꾼다."""
    area_raw = area_ui if isinstance(area_ui, dict) else {}
    price_raw = price_ui if isinstance(price_ui, dict) else {}
    area = _normalize_engine_area_filter(area_raw)
    price = {
        "enabled": bool(price_raw.get("enabled", False)),
        "매매": {
            "min": price_raw.get("trade_min", 0),
            "max": price_raw.get("trade_max", 0),
        },
        "전세": {
            "min": price_raw.get("jeonse_min", 0),
            "max": price_raw.get("jeonse_max", 0),
        },
        "월세": {
            "deposit_min": price_raw.get(
                "monthly_deposit_min", price_raw.get("monthly_min", 0)
            ),
            "deposit_max": price_raw.get(
                "monthly_deposit_max", price_raw.get("monthly_max", 0)
            ),
            "rent_min": price_raw.get(
                "monthly_rent_min", price_raw.get("monthly_min", 0)
            ),
            "rent_max": price_raw.get(
                "monthly_rent_max", price_raw.get("monthly_max", 0)
            ),
        },
    }
    return area, _normalize_engine_price_filter(price)


def summarize_schedule_conditions(conditions: Any) -> str:
    """예약 화면에 보여 줄 한 줄 요약(전체 수집이면 통계 갱신 안내 포함)."""
    config = conditions if isinstance(conditions, dict) else {}
    if str(config.get("policy", "manual") or "manual") != "explicit":
        return (
            "기존 방식: 실행할 때 수동 화면의 거래·필터 값을 그대로 씁니다. "
            "밤에도 같은 조건으로 수집하려면 「예약 전용 조건」을 고르세요."
        )
    trades = _normalize_schedule_trade_types(config.get("trade_types")) or []
    trade_text = "·".join(trades) if trades else "거래 미선택"
    area = _normalize_engine_area_filter(config.get("area_filter"))
    price = _normalize_engine_price_filter(config.get("price_filter"))
    parts = [f"거래 {trade_text}"]
    if area["enabled"]:
        parts.append(f"면적 {area['min']}~{area['max']}㎡")
    if price["enabled"]:
        parts.append("가격 범위 지정")
    if not area["enabled"] and not price["enabled"]:
        parts.append("조건 없음 · 전체 수집하며 가격 통계를 갱신합니다")
    else:
        parts.append("필터가 켜져 있어 전체 가격 통계는 유지됩니다")
    return " / ".join(parts)
