from __future__ import annotations

import re

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.core.services.listing_summary import price_change_of
from src.ui.fluent.design_tokens import tint as _tint
from src.ui.styles import COLORS
from src.ui.widgets.components import EmptyStateWidget
from src.utils.constants import TRADE_COLORS
from src.utils.helpers import PriceConverter

CARD_MIN_WIDTH = 244
CARD_MAX_WIDTH = 360


def _theme_key(is_dark: bool) -> str:
    return "dark" if is_dark else "light"


def _is_dark_theme(theme: str | None) -> bool:
    return str(theme or "dark").strip().lower() != "light"


class _ElidedLabel(QLabel):
    """칸보다 길면 줄임표로 줄이고, 전체 글은 툴팁으로 보여 주는 한 줄 라벨."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._full_text = text
        self.setToolTip(text)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def resizeEvent(self, a0):
        super().resizeEvent(a0)
        self.setText(
            self.fontMetrics().elidedText(
                self._full_text, Qt.TextElideMode.ElideRight, self.width()
            )
        )


class ArticleCard(QFrame):
    """매물 카드 위젯 (v13.0)"""

    clicked = Signal(dict)
    favorite_toggled = Signal(str, str, str, bool)
    _CARD_STYLE_CACHE = {}
    _TYPE_STYLE_CACHE = {}
    _FAVORITE_STYLE_CACHE = {}

    def __init__(self, data: dict, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.data = data
        self.is_dark = is_dark
        self.setObjectName("articleCard")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAutoFillBackground(True)
        self._setup_ui()

    def _apply_card_chrome(self):
        colors = TRADE_COLORS.get(self.data.get("거래유형", "매매"), TRADE_COLORS["매매"])
        fg_color = colors["dark_fg"] if self.is_dark else colors["fg"]
        palette = COLORS[_theme_key(self.is_dark)]
        text_primary = palette["text_primary"]
        card_style = self._CARD_STYLE_CACHE.get(text_primary)
        if card_style is None:
            # 배경과 테두리는 paintEvent가 그린다 (hover·포커스 포함).
            card_style = (
                "QFrame#articleCard { background: transparent; border: none; padding: 0; }"
                "QFrame#articleCard QLabel {"
                f"color: {text_primary}; background: transparent; }}"
            )
            self._CARD_STYLE_CACHE[text_primary] = card_style
        self.setStyleSheet(card_style)
        fill = QColor(palette["card_bg"])
        widget_palette = self.palette()
        widget_palette.setColor(QPalette.ColorRole.Window, fill)
        widget_palette.setColor(QPalette.ColorRole.Base, fill)
        self.setPalette(widget_palette)
        return fg_color, palette

    def paintEvent(self, a0):
        palette = COLORS[_theme_key(self.is_dark)]
        hovered, focused = self.underMouse(), self.hasFocus()
        surface = QColor(palette["card_bg_hover" if hovered else "card_bg"])
        border = QColor(
            palette["border_focus"]
            if focused
            else palette["card_border_hover" if hovered else "card_border"]
        )
        width = 2 if focused else 1
        inset = width / 2
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(
            QRectF(self.rect()).adjusted(inset, inset, -inset, -inset), 8, 8
        )
        painter.fillPath(path, surface)
        painter.setPen(QPen(border, width))
        painter.drawPath(path)
        painter.end()

    def _add_line(self, layout, text: str, style: str) -> QLabel:
        label = _ElidedLabel(text)
        label.setStyleSheet(style)
        layout.addWidget(label)
        return label

    def _setup_ui(self):
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMinimumWidth(CARD_MIN_WIDTH)
        self.setFixedHeight(166)

        fg_color, palette = self._apply_card_chrome()
        trade_type = self.data.get("거래유형", "매매")
        secondary = palette["text_secondary"]
        name = str(self.data.get("단지명", "") or "")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(4)

        top_layout = QHBoxLayout()
        type_label = QLabel(trade_type)
        type_style = self._TYPE_STYLE_CACHE.get(fg_color)
        if type_style is None:
            type_style = (
                f"color: {fg_color}; background-color: {_tint(fg_color, 0.14)}; "
                "padding: 2px 8px; border-radius: 4px; font-weight: 600; font-size: 12px;"
            )
            self._TYPE_STYLE_CACHE[fg_color] = type_style
        type_label.setStyleSheet(type_style)
        top_layout.addWidget(type_label)

        if self.data.get("is_new") or self.data.get("신규여부"):
            new_badge = QLabel("신규")
            new_badge.setStyleSheet(
                f"color: {palette['new_badge']}; font-weight: 700; font-size: 12px;"
            )
            top_layout.addWidget(new_badge)
        duplicate_count = int(self.data.get("duplicate_count", 1) or 1)
        if duplicate_count > 1:
            dup_badge = QLabel(f"같은 매물 {duplicate_count}건")
            dup_badge.setStyleSheet(f"color: {secondary}; font-size: 12px;")
            top_layout.addWidget(dup_badge)
        top_layout.addStretch()

        accent = palette["accent"]
        self.fav_btn = QPushButton("")
        self.fav_btn.setFixedSize(28, 28)
        self.fav_btn.setToolTip("즐겨찾기")
        fav_style = self._FAVORITE_STYLE_CACHE.get(accent)
        if fav_style is None:
            fav_style = (
                "QPushButton { border: 1px solid transparent; border-radius: 4px; "
                f"padding: 0; font-size: 16px; background: transparent; color: {accent}; }}"
                f"QPushButton:hover {{ background: {_tint(accent, 0.14)}; }}"
                f"QPushButton:focus {{ border-color: {palette['border_focus']}; }}"
            )
            self._FAVORITE_STYLE_CACHE[accent] = fav_style
        self.fav_btn.setStyleSheet(fav_style)
        self.set_favorite_state(bool(self.data.get("is_favorite")))
        self.fav_btn.clicked.connect(self._toggle_favorite)
        top_layout.addWidget(self.fav_btn)
        layout.addLayout(top_layout)

        self._add_line(layout, name, "font-size: 14px; font-weight: 600;")

        price_text = str(self.data.get("매매가") or self.data.get("보증금") or "")
        if self.data.get("월세"):
            price_text += f" / {self.data.get('월세')}"
        price_row = QHBoxLayout()
        price_row.setSpacing(8)
        price_label = QLabel(price_text or "가격 정보 없음")
        price_label.setStyleSheet("font-size: 18px; font-weight: 700;")
        price_row.addWidget(price_label)
        change = price_change_of(self.data)
        if change:
            change_label = QLabel(PriceConverter.to_signed_string(change))
            change_label.setToolTip("지난번 수집한 가격과의 차이입니다.")
            change_color = palette["price_up" if change > 0 else "price_down"]
            change_label.setStyleSheet(
                f"font-size: 12px; color: {change_color}; font-weight: 600;"
            )
            price_row.addWidget(change_label)
        price_row.addStretch()
        layout.addLayout(price_row)

        info_bits = []
        area = self.data.get("면적(평)", 0)
        if area not in (None, "", 0):
            sqm = self.data.get("면적(㎡)")
            info_bits.append(f"{area}평 ({sqm}㎡)" if sqm else f"{area}평")
        if self.data.get("층/방향"):
            info_bits.append(f"{self.data['층/방향']}")
        if self.data.get("평당가_표시"):
            info_bits.append(f"{self.data['평당가_표시']}")
        if info_bits:
            self._add_line(
                layout, " · ".join(info_bits), f"font-size: 12px; color: {secondary};"
            )

        # Lightweight one-line meta (동/타입명) — no broker phones on cards
        try:
            from src.core.managers import settings as _settings

            show_extra = bool(_settings.get("card_show_extra_meta", True))
        except Exception:
            show_extra = True
        if show_extra:
            meta_bits = [
                str(self.data.get(key, "") or "").strip()
                for key in ("동", "타입명", "확인일", "부동산상호")
            ]
            meta_line = " · ".join(bit for bit in meta_bits if bit)
            if meta_line:
                self._add_line(
                    layout, meta_line, f"font-size: 12px; color: {secondary};"
                )

        feature = str(self.data.get("타입/특징", "") or "")
        if feature:
            self._add_line(layout, feature, f"font-size: 12px; color: {secondary};")
        layout.addStretch()
        self.setAccessibleName(f"{name} {trade_type} {price_text}".strip())

    def set_favorite_state(self, is_favorite: bool):
        self.data["is_favorite"] = bool(is_favorite)
        self.fav_btn.setText("★" if is_favorite else "☆")
        self.fav_btn.setAccessibleName(
            "즐겨찾기에서 빼기" if is_favorite else "즐겨찾기에 담기"
        )

    def _toggle_favorite(self):
        article_id = self.data.get("매물ID", "")
        complex_id = self.data.get("단지ID", "")
        asset_type = (
            str(self.data.get("자산유형", "APT") or "APT").strip().upper() or "APT"
        )
        is_fav = self.fav_btn.text() == "☆"
        self.set_favorite_state(is_fav)
        self.favorite_toggled.emit(article_id, complex_id, asset_type, is_fav)

    def mousePressEvent(self, a0):
        if a0 is not None and a0.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.data)
        if a0 is not None:
            super().mousePressEvent(a0)

    def keyPressEvent(self, a0):
        if a0 is not None and a0.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit(self.data)
            return
        super().keyPressEvent(a0)


class CardViewWidget(QScrollArea):
    """카드 뷰 위젯 (v13.0)"""

    article_clicked = Signal(dict)
    favorite_toggled = Signal(str, str, str, bool)

    def __init__(self, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setObjectName("cardView")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAutoFillBackground(True)
        self._cards = []
        self._all_data = []
        self._search_text_cache = []
        self._search_text_norm_cache = []
        self._filtered_data = []
        self._filter_text = ""
        self._card_width = CARD_MIN_WIDTH
        self._card_spacing = 12
        self._page_size = 120
        self._render_cursor = 0
        self._last_columns = None
        self._setup_ui()

    def _setup_ui(self):
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.container = QWidget()
        self.grid_layout = QGridLayout(self.container)
        self.grid_layout.setSpacing(self._card_spacing)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        self.grid_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )

        self.setWidget(self.container)

        self.empty_label = EmptyStateWidget(
            icon="SEARCH",
            title="조건에 맞는 매물이 없습니다",
            description="검색어·필터를 바꾸거나 수집을 다시 실행해 보세요.",
        )
        self.grid_layout.addWidget(self.empty_label, 0, 0)
        self.empty_label.hide()
        scroll_bar = self.verticalScrollBar()
        if scroll_bar is not None:
            scroll_bar.valueChanged.connect(self._on_scroll)
        self._apply_surface_style()

    def _apply_surface_style(self):
        palette = COLORS[_theme_key(self.is_dark)]
        bg = palette.get("bg_primary", "#0f0f1a" if self.is_dark else "#f8fafc")
        self.setStyleSheet(
            f"QScrollArea#cardView {{ background-color: {bg}; border: none; }}"
            f"QScrollArea#cardView > QWidget {{ background-color: {bg}; }}"
        )
        if hasattr(self, "container"):
            self.container.setStyleSheet(f"background-color: {bg};")
        fill = QColor(bg)
        if fill.isValid():
            widget_palette = self.palette()
            widget_palette.setColor(QPalette.ColorRole.Window, fill)
            widget_palette.setColor(QPalette.ColorRole.Base, fill)
            self.setPalette(widget_palette)
            self.setAutoFillBackground(True)
            if hasattr(self, "container"):
                self.container.setAutoFillBackground(True)
                self.container.setPalette(widget_palette)

    def set_theme(self, theme: str) -> None:
        self.is_dark = _is_dark_theme(theme)
        self._apply_surface_style()
        if self._all_data:
            self._apply_filter(reset_view=True)

    @staticmethod
    def _normalize_search_text(text: str) -> str:
        return re.sub(r"\s+", "", str(text or "").lower())

    @staticmethod
    def _build_search_text(article: dict) -> str:
        if not isinstance(article, dict):
            return ""
        return " ".join(
            [
                str(article.get("단지명", "")),
                str(article.get("타입/특징", "")),
                str(article.get("거래유형", "")),
                str(article.get("매매가", "")),
                str(article.get("보증금", "")),
                str(article.get("월세", "")),
            ]
        ).lower()

    def set_data(self, articles: list):
        self._all_data = list(articles) if articles else []
        self._search_text_cache = [self._build_search_text(a) for a in self._all_data]
        self._search_text_norm_cache = [
            self._normalize_search_text(t) for t in self._search_text_cache
        ]
        self._apply_filter(reset_view=True)

    def append_data(self, articles: list):
        if not articles:
            return
        new_items = list(articles)
        self._all_data.extend(new_items)
        self._search_text_cache.extend(self._build_search_text(a) for a in new_items)
        self._search_text_norm_cache.extend(
            self._normalize_search_text(t)
            for t in self._search_text_cache[-len(new_items) :]
        )

        if self._filter_text:
            self._apply_filter(reset_view=True)
            return

        had_count = len(self._filtered_data)
        self._filtered_data.extend(new_items)
        self.empty_label.setVisible(False)

        if self._render_cursor >= had_count:
            self._render_next_page()

    def update_favorite_state(self, predicate, state_provider):
        if not callable(predicate) or not callable(state_provider):
            return

        changed = False
        for article in self._all_data:
            try:
                if not predicate(article):
                    continue
            except Exception:
                continue
            article["is_favorite"] = bool(state_provider(article))
            changed = True

        if not changed:
            return

        for card in self._cards:
            try:
                if predicate(card.data):
                    card.set_favorite_state(bool(state_provider(card.data)))
            except Exception:
                continue

    def _calc_columns(self) -> int:
        viewport = self.viewport()
        available = max(1, viewport.width() if viewport is not None else self.width())
        gap = self._card_spacing
        return max(1, (available + gap) // (self._card_width + gap))

    def _fit_card_widths(self, cards) -> None:
        """남는 폭을 카드가 나눠 갖게 한다 (너무 넓어지지는 않게)."""
        viewport = self.viewport()
        available = viewport.width() if viewport is not None else self.width()
        cols = self._calc_columns()
        width = (available - self._card_spacing * (cols - 1)) // cols
        width = max(self._card_width, min(CARD_MAX_WIDTH, width))
        for card in cards:
            card.setFixedWidth(width)

    def _clear_cards(self):
        self.container.setUpdatesEnabled(False)
        try:
            for card in self._cards:
                card.deleteLater()
            self._cards.clear()
            self.grid_layout.setSpacing(self._card_spacing)
            self._render_cursor = 0
            self._last_columns = self._calc_columns()
        finally:
            self.container.setUpdatesEnabled(True)

    def _apply_filter(self, reset_view=False):
        text = (self._filter_text or "").lower()
        text_norm = self._normalize_search_text(self._filter_text or "")
        norm_cache = list(getattr(self, "_search_text_norm_cache", None) or [])
        if len(norm_cache) != len(self._search_text_cache):
            norm_cache = [
                self._normalize_search_text(t) for t in self._search_text_cache
            ]
            self._search_text_norm_cache = norm_cache
        if text:
            self._filtered_data = [
                d
                for d, searchable, searchable_norm in zip(
                    self._all_data, self._search_text_cache, norm_cache, strict=True
                )
                if text in searchable
                or (bool(text_norm) and text_norm in searchable_norm)
            ]
        else:
            self._filtered_data = list(self._all_data)

        if reset_view:
            self._clear_cards()

        if not self._filtered_data:
            self._last_columns = None
            self.empty_label.show()
            return
        self.empty_label.hide()
        if reset_view:
            self._render_next_page()
        else:
            self._relayout_rendered_cards()

    def _on_scroll(self, value: int):
        scroll_bar = self.verticalScrollBar()
        if scroll_bar is None or scroll_bar.maximum() <= 0:
            return
        if value >= (scroll_bar.maximum() - 220):
            self._render_next_page()

    def _relayout_rendered_cards(self):
        cols = self._calc_columns()
        if not self._cards:
            self._last_columns = cols
            return
        for i, card in enumerate(self._cards):
            row, col = divmod(i, cols)
            self.grid_layout.addWidget(card, row, col)
        self._fit_card_widths(self._cards)
        self._last_columns = cols

    def _render_next_page(self):
        if self._render_cursor >= len(self._filtered_data):
            return
        cols = self._calc_columns()
        end = min(len(self._filtered_data), self._render_cursor + self._page_size)
        self.container.setUpdatesEnabled(False)
        try:
            for i in range(self._render_cursor, end):
                article = self._filtered_data[i]
                card = ArticleCard(article, self.is_dark)
                card.clicked.connect(self.article_clicked.emit)
                card.favorite_toggled.connect(self.favorite_toggled.emit)

                row, col = divmod(i, cols)
                self.grid_layout.addWidget(card, row, col)
                self._cards.append(card)
            self._fit_card_widths(self._cards[self._render_cursor : end])
        finally:
            self.container.setUpdatesEnabled(True)
        self._render_cursor = end
        self._last_columns = cols

    def resizeEvent(self, a0):
        super().resizeEvent(a0)
        if self._filtered_data:
            cols = self._calc_columns()
            if cols != self._last_columns:
                self._relayout_rendered_cards()
            else:
                self._fit_card_widths(self._cards)

    def filter_cards(self, text: str):
        self._filter_text = text or ""
        self._apply_filter(reset_view=True)
