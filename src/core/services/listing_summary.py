"""매물 목록을 거래 종류별·단지별 호가 요약으로 집계한다 (UI·DB 비의존).

금액 단위는 만원이다. 매매·전세·월세는 가격의 뜻이 달라 한데 섞지 않는다.
월세의 기준 금액은 매달 내는 월세다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median
from typing import Any, Iterable

from src.utils.helpers import PriceConverter, PricePerPyeongCalculator

TRADE_TYPES = ("매매", "전세", "월세")


@dataclass
class TradeSummary:
    trade_type: str
    count: int = 0
    prices: list[int] = field(default_factory=list)
    per_pyeong: list[float] = field(default_factory=list)

    @property
    def low(self) -> int:
        return min(self.prices, default=0)

    @property
    def high(self) -> int:
        return max(self.prices, default=0)

    @property
    def mid(self) -> int:
        return int(round(median(self.prices))) if self.prices else 0

    @property
    def mid_per_pyeong(self) -> int:
        return int(round(median(self.per_pyeong))) if self.per_pyeong else 0


@dataclass
class ComplexSummary:
    asset_type: str
    complex_id: str
    name: str
    count: int = 0
    price_down: int = 0
    trades: dict[str, TradeSummary] = field(default_factory=dict)

    def trade(self, trade_type: str) -> TradeSummary:
        return self.trades.get(trade_type) or TradeSummary(trade_type)

    @property
    def jeonse_ratio(self) -> float | None:
        """전세가율(%). 면적 구성이 달라도 비교되게 평당 중간값끼리 나눈다."""
        sale = self.trade("매매").mid_per_pyeong
        jeonse = self.trade("전세").mid_per_pyeong
        return jeonse / sale * 100.0 if sale > 0 and jeonse > 0 else None


def price_change_of(item: dict[str, Any]) -> int:
    raw = item.get("price_change", item.get("가격변동", 0))
    if isinstance(raw, str):
        text = raw.strip()
        value = PriceConverter.to_int(text.lstrip("+-"))
        return -value if text.startswith("-") else value
    try:
        return int(raw or 0)
    except (TypeError, ValueError):
        return 0


def _add(summary: TradeSummary, price: int, area: float) -> None:
    summary.count += 1
    if price > 0:
        summary.prices.append(price)
        if area > 0:
            summary.per_pyeong.append(price / area)


def summarize_listings(
    items: Iterable[dict[str, Any]],
) -> tuple[dict[str, TradeSummary], list[ComplexSummary]]:
    """(거래 종류별 요약, 매물이 많은 순의 단지별 요약)."""
    by_trade = {t: TradeSummary(t) for t in TRADE_TYPES}
    by_complex: dict[tuple[str, str], ComplexSummary] = {}
    for item in items:
        trade = str(item.get("거래유형", "") or "").strip()
        if trade not in by_trade:
            continue
        price = PriceConverter.representative_price_int(item, trade)
        try:
            area = float(item.get("면적(평)", 0) or 0)
        except (TypeError, ValueError):
            area = 0.0
        _add(by_trade[trade], price, area)

        cid = str(item.get("단지ID", "") or "").strip()
        name = str(item.get("단지명", "") or "").strip()
        if not cid and not name:
            continue
        asset = str(item.get("자산유형", "APT") or "APT").strip().upper() or "APT"
        entry = by_complex.setdefault(
            (asset, cid or name), ComplexSummary(asset, cid, name or cid)
        )
        entry.count += 1
        entry.price_down += price_change_of(item) < 0
        _add(entry.trades.setdefault(trade, TradeSummary(trade)), price, area)
    ordered = sorted(by_complex.values(), key=lambda c: (-c.count, c.name))
    return by_trade, ordered


def stored_rows_to_items(rows: Iterable[Any]) -> list[dict[str, Any]]:
    """``article_history`` 행을 화면용 매물 dict로 바꾼다.

    신규는 "같은 단지·거래 종류의 첫 수집 뒤에 나타났고, 가장 최근 관측일에 처음 본 매물"이다.
    """
    records = [dict(row) for row in rows]
    span: dict[tuple[str, str, str], tuple[str, str]] = {}
    for r in records:
        key = (str(r["asset_type"]), str(r["complex_id"]), str(r["trade_type"]))
        first, last = str(r["first_seen"] or ""), str(r["last_seen"] or "")
        lo, hi = span.get(key, (first, last))
        span[key] = (min(lo, first), max(hi, last))
    items = []
    for r in records:
        trade = str(r["trade_type"] or "")
        text = str(r["price_text"] or "")
        deposit, _, rent = text.partition("/") if trade == "월세" else (text, "", "")
        lo, hi = span[(str(r["asset_type"]), str(r["complex_id"]), trade)]
        first = str(r["first_seen"] or "")
        price = int(r.get("price") or 0)
        area = float(r["area_pyeong"] or 0)
        per_pyeong = PricePerPyeongCalculator.calculate(price, area)
        items.append(
            {
                "단지명": str(r["complex_name"] or ""),
                "단지ID": str(r["complex_id"] or ""),
                "매물ID": str(r["article_id"] or ""),
                "자산유형": str(r["asset_type"] or "APT"),
                "거래유형": trade,
                "매매가": text if trade == "매매" else "",
                "보증금": "" if trade == "매매" else deposit,
                "월세": rent,
                "면적(평)": area,
                "평당가": per_pyeong,
                "평당가_표시": PricePerPyeongCalculator.format(per_pyeong),
                "층/방향": str(r.get("floor_info") or ""),
                "타입/특징": str(r.get("feature") or ""),
                "부동산상호": str(r.get("broker_office") or ""),
                "전화1": str(r.get("broker_phone1") or ""),
                "기전세금(원)": int(r.get("prev_jeonse_won") or 0),
                "갭금액(원)": int(r.get("gap_amount_won") or 0),
                "갭비율": float(r.get("gap_ratio") or 0),
                "수집시각": str(r["last_seen"] or ""),
                "price_change": int(r["price_change"] or 0),
                "is_new": bool(first) and first == hi and first > lo,
                "마지막확인": str(r["last_seen"] or ""),
            }
        )
    return items
