import time
from typing import Any, cast

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

try:
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    MATPLOTLIB_AVAILABLE = True
except ImportError:
    FigureCanvas = None
    Figure = None
    MaxNLocator = None
    MATPLOTLIB_AVAILABLE = False

from src.core.managers import settings
from src.core.services.listing_summary import (
    TRADE_TYPES,
    price_change_of,
    stored_rows_to_items,
    summarize_listings,
)
from src.ui.styles import COLORS
from src.ui.widgets.components import (
    EmptyStateWidget,
    NumericSortTableWidgetItem,
    build_page_header,
    configure_data_table,
)
from src.ui.widgets.dashboard_parts.cards import StatCard
from src.utils.helpers import PriceConverter
from src.utils.logger import get_logger

logger = get_logger("Dashboard")

SUBTITLE_LIVE = "방금 수집한 매물의 요약입니다. 가격은 실거래가가 아니라 광고에 올라온 호가입니다."
SUBTITLE_STORED = (
    "저장된 기록에서 최근 확인된 매물의 요약입니다 (마지막 확인 {date}). "
    "가격은 실거래가가 아니라 광고에 올라온 호가입니다."
)


class DashboardWidget(QWidget):
    """거래 종류별·단지별 호가를 비교하는 요약 화면.

    이번에 수집한 결과가 없으면 DB에 저장된 최근 매물로 채운다.
    """

    warning_signal = Signal(str)
    complex_activated = Signal(str, str)  # asset_type, complex_id

    def __init__(self, db, theme="dark", parent=None):
        super().__init__(parent)
        self.db = db
        self._theme = theme if theme in COLORS else "dark"
        self._data = []
        self._from_db = False
        self._data_revision = 0
        self._last_trade_chart_sig = None
        self._last_price_chart_sig = None
        self._stats_cache_revision = -1
        self._stats_cache = None
        self._disappeared_cache_value = 0
        self._disappeared_cache_revision = -1
        self._disappeared_cache_loaded_at = 0.0
        self._disappeared_cache_ttl = 10.0
        self._warning_cache = {}
        self._warning_throttle_seconds = 3.0
        self.price_figure: Any = None
        self.price_canvas: Any = None
        self._setup_ui()

    def _emit_warning(self, message: str):
        text = str(message or "").strip()
        if not text:
            return
        now = time.monotonic()
        last = float(self._warning_cache.get(text, 0.0) or 0.0)
        if now - last < self._warning_throttle_seconds:
            return
        self._warning_cache[text] = now
        if len(self._warning_cache) > 32:
            oldest = sorted(self._warning_cache.items(), key=lambda x: x[1])[:8]
            for key, _ in oldest:
                self._warning_cache.pop(key, None)
        self.warning_signal.emit(text)

    # --- 화면 구성 --------------------------------------------------------
    def _setup_ui(self):
        from src.ui.fluent.design_tokens import SPACE_SM

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_SM)

        header = build_page_header("대시보드", SUBTITLE_LIVE)
        self._subtitle = cast(QLabel, header.findChild(QLabel, "pageSubtitle"))
        layout.addWidget(header)

        self.cards_container = QWidget()
        self.cards_layout = QGridLayout(self.cards_container)
        self.cards_layout.setSpacing(SPACE_SM)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.total_card = StatCard("전체 매물", "0", "text_primary", self._theme)
        self.new_card = StatCard("신규", "0", "new_badge", self._theme)
        self.up_card = StatCard("가격 상승", "0", "price_up", self._theme)
        self.down_card = StatCard("가격 하락", "0", "price_down", self._theme)
        self.disappeared_card = StatCard(
            "사라진 매물", "0", "text_secondary", self._theme
        )
        self.new_card.setToolTip("이전 수집에는 없다가 가장 최근 수집에서 처음 본 매물입니다.")
        self.disappeared_card.setToolTip(
            "최근 수집에서 다시 보이지 않은 매물입니다. 거래 완료를 뜻하지는 않습니다."
        )
        self._stat_cards = [
            self.total_card,
            self.new_card,
            self.up_card,
            self.down_card,
            self.disappeared_card,
        ]
        for col, card in enumerate(self._stat_cards):
            self.cards_layout.addWidget(card, 0, col)
            self.cards_layout.setColumnStretch(col, 1)
        layout.addWidget(self.cards_container)

        middle = QHBoxLayout()
        middle.setSpacing(SPACE_SM)
        self.trade_chart_frame = QGroupBox("거래 종류별 호가")
        trade_layout = QVBoxLayout(self.trade_chart_frame)
        self.trade_table = self._make_table(
            ["거래", "매물", "최저", "중간", "최고", "평당 중간"], len(TRADE_TYPES)
        )
        configure_data_table(
            self.trade_table,
            widths={0: 46, 1: 46},
            numeric=(1, 2, 3, 4, 5),
        )
        trade_header = self.trade_table.horizontalHeader()
        for col in range(2, 6):
            trade_header.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        self.trade_table.setMinimumHeight(148)  # 머리글과 세 줄이 스크롤 없이 보이게
        self.trade_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.trade_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.trade_table.setToolTip("월세 줄의 금액은 보증금이 아니라 매달 내는 월세입니다.")
        trade_layout.addWidget(self.trade_table)
        middle.addWidget(self.trade_chart_frame, 2)

        self.price_chart_frame = QGroupBox("가격대별 매물 수")
        self._price_chart_layout = QVBoxLayout(self.price_chart_frame)
        picker = QHBoxLayout()
        self.price_trade_combo = QComboBox()
        self.price_trade_combo.setAccessibleName("가격대를 볼 거래 종류")
        self.price_trade_combo.setToolTip("가격대를 볼 거래 종류를 고릅니다.")
        self.price_trade_combo.currentIndexChanged.connect(
            lambda *_: self._update_price_chart()
        )
        picker.addWidget(self.price_trade_combo)
        self.price_unit_label = QLabel("")
        self.price_unit_label.setObjectName("hintLabel")
        picker.addWidget(self.price_unit_label)
        picker.addStretch(1)
        self._price_chart_layout.addLayout(picker)
        middle.addWidget(self.price_chart_frame, 1)
        layout.addLayout(middle, 2)

        self.trend_frame = QGroupBox("단지별 비교")
        trend_layout = QVBoxLayout(self.trend_frame)
        self.complex_table = self._make_table(
            [
                "단지 이름",
                "매물",
                "매매 중간",
                "매매 평당",
                "전세 중간",
                "전세가율",
                "가격 하락",
            ],
            0,
        )
        configure_data_table(
            self.complex_table,
            widths={1: 60, 2: 116, 3: 116, 4: 116, 5: 80, 6: 80},
            stretch=0,
            numeric=(1, 2, 3, 4, 5, 6),
        )
        self.complex_table.setToolTip(
            "전세가율은 전세 평당 중간값 ÷ 매매 평당 중간값입니다.\n"
            "두 번 누르면 그 단지의 「시세 흐름」을 엽니다."
        )
        self.complex_table.cellDoubleClicked.connect(self._activate_complex)
        self.complex_table.setMinimumHeight(110)
        trend_layout.addWidget(self.complex_table, 1)
        self.trend_label = QLabel("")
        self.trend_label.setObjectName("hintLabel")
        self.trend_label.setWordWrap(True)
        trend_layout.addWidget(self.trend_label)
        layout.addWidget(self.trend_frame, 3)
        self.trend_frame.setVisible(bool(settings.get("show_trend_analysis", True)))

        self.empty_label = EmptyStateWidget(
            icon="PIE_SINGLE",
            title="아직 요약할 매물이 없습니다",
            description="「매물 수집」이나 「지도로 찾기」에서 수집하면 이 화면에 요약이 나타납니다.",
        )
        layout.addWidget(self.empty_label, 1)
        self.empty_label.hide()

    @staticmethod
    def _make_table(headers: list[str], rows: int) -> QTableWidget:
        table = QTableWidget(rows, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        return table

    def _activate_complex(self, row: int, _column: int):
        item = self.complex_table.item(row, 0)
        key = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if key and key[1]:
            self.complex_activated.emit(str(key[0]), str(key[1]))

    # --- 데이터 -----------------------------------------------------------
    def _load_stored_items(self) -> list[dict]:
        loader = getattr(self.db, "get_stored_listings", None)
        if not callable(loader):
            return []
        try:
            return stored_rows_to_items(loader())
        except Exception as e:
            logger.warning(f"저장된 매물 요약 실패: {e}")
            self._emit_warning("저장된 매물을 불러오지 못했습니다.")
            return []

    def set_data(self, data: list):
        """이번에 수집한 결과를 요약한다. 비어 있으면 저장된 매물을 쓴다."""
        self._data = list(data) if data else []
        self._from_db = False
        if not self._data:
            self._data = self._load_stored_items()
            self._from_db = bool(self._data)
        self._data_revision += 1
        self._stats_cache_revision = -1
        self._stats_cache = None
        self._disappeared_cache_revision = -1
        self.refresh()

    def _build_stats_snapshot(self):
        if (
            self._stats_cache_revision == self._data_revision
            and self._stats_cache is not None
        ):
            return self._stats_cache

        by_trade, complexes = summarize_listings(self._data)
        changes = [price_change_of(item) for item in self._data]
        prices = [PriceConverter.representative_price_int(i) for i in self._data]
        self._stats_cache = {
            "total": len(self._data),
            "trade_counts": {t: s.count for t, s in by_trade.items()},
            "by_trade": by_trade,
            "complexes": complexes,
            "new_count": sum(
                bool(i.get("is_new") or i.get("신규여부")) for i in self._data
            ),
            "price_up": sum(c > 0 for c in changes),
            "price_down": sum(c < 0 for c in changes),
            "prices": [p / 10000 for p in prices if p > 0],
        }
        self._stats_cache_revision = self._data_revision
        return self._stats_cache

    def _get_disappeared_count(self) -> int:
        now = time.monotonic()
        if (
            self._disappeared_cache_revision == self._data_revision
            and (now - self._disappeared_cache_loaded_at) < self._disappeared_cache_ttl
        ):
            return self._disappeared_cache_value

        scoped_targets = []
        seen_targets = set()
        for item in self._data or []:
            if not isinstance(item, dict):
                continue
            asset_type = (
                str(item.get("자산유형", item.get("asset_type", "APT")) or "APT")
                .strip()
                .upper()
                or "APT"
            )
            if asset_type not in {"APT", "VL"}:
                asset_type = "APT"
            complex_id = str(
                item.get("단지ID", item.get("complex_id", "")) or ""
            ).strip()
            trade_type = str(
                item.get("거래유형", item.get("trade_type", "")) or ""
            ).strip()
            key = (asset_type, complex_id, trade_type)
            if not complex_id or not trade_type or key in seen_targets:
                continue
            seen_targets.add(key)
            scoped_targets.append(key)

        try:
            if scoped_targets and hasattr(
                self.db, "count_disappeared_articles_for_targets"
            ):
                disappeared = int(
                    self.db.count_disappeared_articles_for_targets(scoped_targets) or 0
                )
            else:
                disappeared = 0
        except Exception as e:
            logger.debug(f"소멸 매물 개수 조회 실패 (무시): {e}")
            disappeared = 0
            self._emit_warning("사라진 매물 수를 불러오지 못했습니다.")

        self._disappeared_cache_value = disappeared
        self._disappeared_cache_revision = self._data_revision
        self._disappeared_cache_loaded_at = now
        return disappeared

    # --- 표시 -------------------------------------------------------------
    def set_theme(self, theme: str):
        """테마 변경"""
        self._theme = theme if theme in COLORS else "dark"
        self._last_price_chart_sig = None
        for card in self._stat_cards:
            card.set_theme(self._theme)
        self.refresh()

    def _clear_dashboard(self):
        for card in self._stat_cards:
            card.set_value("0")
        self._last_trade_chart_sig = None
        self._last_price_chart_sig = None
        self.complex_table.setRowCount(0)
        self.trend_label.setText("총 매물 0건")

    @staticmethod
    def _dominant_trade_type(trade_counts: dict) -> str:
        best = max(trade_counts, key=lambda t: trade_counts[t], default="")
        count = int(trade_counts.get(best, 0) or 0)
        return f"{best} ({count}건)" if count > 0 else "없음"

    def refresh(self):
        """대시보드 새로고침"""
        show_trend = bool(settings.get("show_trend_analysis", True))
        has_data = bool(self._data)
        # 비어 있을 때는 0으로 가득한 카드 대신 안내만 보여 준다.
        for body in (
            self.cards_container,
            self.trade_chart_frame,
            self.price_chart_frame,
        ):
            body.setVisible(has_data)
        self.trend_frame.setVisible(show_trend and has_data)
        if self._from_db:
            last_seen = max(str(i.get("마지막확인", "")) for i in self._data)
            self._subtitle.setText(SUBTITLE_STORED.format(date=last_seen[:10] or "-"))
        else:
            self._subtitle.setText(SUBTITLE_LIVE)
        if not has_data:
            self._clear_dashboard()
            self.empty_label.show()
            return
        self.empty_label.hide()

        stats = self._build_stats_snapshot()
        self.total_card.set_value(f"{stats['total']:,}")
        self.new_card.set_value(f"{stats['new_count']:,}")
        self.up_card.set_value(f"{stats['price_up']:,}")
        self.down_card.set_value(f"{stats['price_down']:,}")
        self.disappeared_card.set_value(f"{self._get_disappeared_count():,}")
        self.trend_label.setText(
            f"총 매물 {stats['total']}건 · 가장 많은 거래 종류: "
            f"{self._dominant_trade_type(stats['trade_counts'])}"
        )

        if self._last_trade_chart_sig != self._data_revision:
            self._fill_trade_table(stats["by_trade"])
            self._fill_complex_table(stats["complexes"])
            self._fill_trade_combo(stats["trade_counts"])
            self._last_trade_chart_sig = self._data_revision
        self._update_price_chart()

    @staticmethod
    def _money_item(value) -> NumericSortTableWidgetItem:
        amount = int(value or 0)
        item = NumericSortTableWidgetItem(
            PriceConverter.to_string(amount) if amount > 0 else "-"
        )
        item.setData(Qt.ItemDataRole.UserRole, amount)
        return item

    @staticmethod
    def _number_item(value, text: str) -> NumericSortTableWidgetItem:
        item = NumericSortTableWidgetItem(text)
        item.setData(Qt.ItemDataRole.UserRole, float(value or 0))
        return item

    def _fill_trade_table(self, by_trade: dict):
        for row, trade in enumerate(TRADE_TYPES):
            s = by_trade[trade]
            self.trade_table.setItem(row, 0, QTableWidgetItem(trade))
            self.trade_table.setItem(row, 1, self._number_item(s.count, f"{s.count:,}"))
            for col, value in ((2, s.low), (3, s.mid), (4, s.high)):
                self.trade_table.setItem(row, col, self._money_item(value))
            # 월세의 평당 금액은 비교 기준으로 쓰지 않으므로 비워 둔다.
            per_pyeong = 0 if trade == "월세" else s.mid_per_pyeong
            self.trade_table.setItem(row, 5, self._money_item(per_pyeong))

    def _fill_complex_table(self, complexes: list):
        table = self.complex_table
        table.setSortingEnabled(False)
        table.setRowCount(len(complexes))
        for row, entry in enumerate(complexes):
            sale, jeonse = entry.trade("매매"), entry.trade("전세")
            name = QTableWidgetItem(entry.name)
            name.setToolTip(entry.name)
            name.setData(
                Qt.ItemDataRole.UserRole, (entry.asset_type, entry.complex_id)
            )
            table.setItem(row, 0, name)
            table.setItem(row, 1, self._number_item(entry.count, f"{entry.count:,}"))
            table.setItem(row, 2, self._money_item(sale.mid))
            table.setItem(row, 3, self._money_item(sale.mid_per_pyeong))
            table.setItem(row, 4, self._money_item(jeonse.mid))
            ratio = entry.jeonse_ratio
            table.setItem(
                row,
                5,
                self._number_item(ratio, f"{ratio:.0f}%" if ratio is not None else "-"),
            )
            table.setItem(
                row,
                6,
                self._number_item(
                    entry.price_down, f"{entry.price_down}건" if entry.price_down else "-"
                ),
            )
        table.horizontalHeader().setSortIndicator(1, Qt.SortOrder.DescendingOrder)
        table.setSortingEnabled(True)

    def _fill_trade_combo(self, trade_counts: dict):
        current = self.price_trade_combo.currentText()
        available = [t for t in TRADE_TYPES if trade_counts.get(t)]
        self.price_trade_combo.blockSignals(True)
        self.price_trade_combo.clear()
        self.price_trade_combo.addItems(available)
        if current in available:
            self.price_trade_combo.setCurrentText(current)
        self.price_trade_combo.blockSignals(False)

    def _ensure_price_canvas(self) -> bool:
        if self.price_canvas is not None:
            return True
        if not MATPLOTLIB_AVAILABLE or Figure is None or FigureCanvas is None:
            return False
        self.price_figure = Figure(figsize=(4, 2), dpi=100, layout="constrained")
        self.price_canvas = FigureCanvas(self.price_figure)
        self.price_canvas.setMinimumSize(200, 110)
        self._price_chart_layout.addWidget(self.price_canvas, 1)
        return True

    def _update_price_chart(self):
        """고른 거래 종류 하나의 가격대별 매물 수."""
        if not self._data or not self._ensure_price_canvas():
            return
        trade = self.price_trade_combo.currentText()
        signature = (self._data_revision, self._theme, trade)
        if signature == self._last_price_chart_sig:
            return
        summary = self._build_stats_snapshot()["by_trade"].get(trade)
        prices = list(summary.prices) if summary is not None else []
        c = COLORS[self._theme]
        try:
            self.price_figure.clear()
            self.price_figure.set_facecolor(c["bg_card"])
            ax = self.price_figure.add_subplot(111)
            ax.set_facecolor(c["bg_card"])
            muted = "#b6b6c6" if self._theme == "dark" else "#55637a"
            if prices:
                in_eok = trade != "월세"
                values = [p / 10000 for p in prices] if in_eok else prices
                ax.hist(
                    values,
                    bins=min(12, max(4, len(set(values)))),
                    color=c["accent"],
                    edgecolor=c["bg_card"],
                    linewidth=1.5,
                )
                unit = "억원" if in_eok else "만원"
                self.price_unit_label.setText(f"가로 {unit} · 세로 매물 수")
                if MaxNLocator is not None:
                    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
            ax.tick_params(colors=muted, labelsize=9, length=0)
            for name, spine in ax.spines.items():
                spine.set_visible(name == "bottom")
                spine.set_color(muted)
            self.price_canvas.draw_idle()
            self._last_price_chart_sig = signature
        except Exception as e:
            logger.debug(f"가격 차트 그리기 실패 (무시): {e}")
            self._emit_warning("가격대 차트 렌더링에 실패했습니다.")
