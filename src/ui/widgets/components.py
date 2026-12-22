from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSlider,
    QStyledItemDelegate,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.ui.styles import COLORS
from src.utils.constants import CRAWL_SPEED_PRESETS, TRADE_COLORS


class EmptyStateWidget(QWidget):
    """재사용 가능한 빈 상태 위젯 (Fluent IconWidget 기반)"""

    action_clicked = Signal()

    _LEGACY_ICONS = {
        "📭": "DOCUMENT",
        "🔍": "SEARCH",
        "⭐": "HEART",
        "📁": "FOLDER",
        "ℹ": "INFO",
    }

    def __init__(
        self,
        icon=None,
        title: str = "데이터가 없습니다",
        description: str = "",
        action_text: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("emptyStateWidget")
        from src.ui.fluent.design_tokens import SPACE_LG, SPACE_SM, SPACE_XL

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE_LG, SPACE_XL, SPACE_LG, SPACE_XL)
        layout.setSpacing(SPACE_SM)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.icon_widget = self._make_icon(icon)
        layout.addWidget(self.icon_widget, alignment=Qt.AlignmentFlag.AlignCenter)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("emptyStateTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title_label)

        self.desc_label = QLabel(description)
        self.desc_label.setObjectName("emptyStateDesc")
        self.desc_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.desc_label.setWordWrap(True)
        self.desc_label.setMinimumWidth(360)
        self.desc_label.setVisible(bool(description))
        layout.addWidget(self.desc_label)

        self.action_button = None
        if action_text:
            action_btn = QPushButton(action_text)
            action_btn.setObjectName("secondaryBtn")
            action_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            action_btn.clicked.connect(self.action_clicked.emit)
            action_btn.setMinimumWidth(140)
            layout.addWidget(action_btn, alignment=Qt.AlignmentFlag.AlignCenter)
            self.action_button = action_btn

    def set_action_visible(self, visible: bool) -> None:
        if self.action_button is not None:
            self.action_button.setVisible(visible)

    def set_text(self, title: str, description: str = "") -> None:
        self.title_label.setText(title)
        self.desc_label.setText(description)
        self.desc_label.setVisible(bool(description))

    @classmethod
    def _resolve_icon(cls, icon):
        """Accept a FluentIcon member; map legacy emoji strings for compatibility."""
        try:
            from qfluentwidgets import FluentIcon as FIF
        except Exception:
            return None
        if icon is None:
            return FIF.DOCUMENT
        name = cls._LEGACY_ICONS.get(icon, icon) if isinstance(icon, str) else icon
        if isinstance(name, str):
            return getattr(FIF, name, FIF.DOCUMENT)
        return name

    def _make_icon(self, icon):
        resolved = self._resolve_icon(icon)
        try:
            from qfluentwidgets import IconWidget

            widget = IconWidget(resolved)
            widget.setFixedSize(40, 40)
            return widget
        except Exception:
            fallback = QLabel("")
            fallback.setObjectName("emptyStateIcon")
            return fallback


class TokenLabelDelegate(QStyledItemDelegate):
    """셀 값(내부 토큰)은 그대로 두고 화면 표시만 쉬운 말로 바꾼다."""

    def __init__(self, mapper, parent=None):
        super().__init__(parent)
        self._mapper = mapper

    def displayText(self, value, locale):
        try:
            return str(self._mapper(value))
        except Exception:
            return str(value)


def install_token_labels(table, column: int, mapper) -> None:
    """``table``의 한 열에 토큰→표시 이름 delegate를 단다 (데이터는 불변)."""
    table.setItemDelegateForColumn(column, TokenLabelDelegate(mapper, table))


class DataCellDelegate(QStyledItemDelegate):
    """표 셀의 정렬과 가격 움직임 색만 담당한다 (셀 값은 바꾸지 않는다).

    색을 그릴 때 정하므로 테마를 바꿔도 행을 다시 만들 필요가 없다.
    """

    def __init__(self, parent=None, *, numeric=False, signed=False, badge=False):
        super().__init__(parent)
        self._numeric = numeric
        self._signed = signed
        self._badge = badge

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if self._numeric:
            option.displayAlignment = (
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
        elif self._badge:
            option.displayAlignment = Qt.AlignmentFlag.AlignCenter
        if not (self._signed or self._badge):
            return
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        token = ""
        if self._badge and text:
            token = "new_badge"
        elif text.startswith("+"):
            token = "price_up"
        elif text.startswith("-") and len(text) > 1:
            token = "price_down"
        if token:
            from qfluentwidgets import isDarkTheme

            color = QColor(COLORS["dark" if isDarkTheme() else "light"][token])
            option.palette.setColor(QPalette.ColorRole.Text, color)


def configure_data_table(
    table, *, widths=None, stretch=None, numeric=(), signed=(), badge=()
) -> None:
    """데이터 표의 공통 모양: 열 폭, 숫자 오른쪽 정렬, 행 번호 열 숨김.

    ``stretch`` 열이 남는 폭을 갖고, 나머지는 ``widths`` 로 시작해 사용자가 조절한다.
    """
    table.setShowGrid(False)
    table.setWordWrap(False)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    rows = table.verticalHeader()
    if rows is not None:
        rows.setVisible(False)
        rows.setDefaultSectionSize(34)
    header = table.horizontalHeader()
    left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    if header is not None:
        header.setDefaultAlignment(left)
        header.setHighlightSections(False)
        header.setMinimumSectionSize(36)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        if stretch is not None:
            header.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
    for col, width in (widths or {}).items():
        table.setColumnWidth(col, width)
    right_cols = set(numeric) | set(signed)
    for col in right_cols | set(badge):
        table.setItemDelegateForColumn(
            col,
            DataCellDelegate(
                table, numeric=col in right_cols, signed=col in signed, badge=col in badge
            ),
        )
        head = table.horizontalHeaderItem(col)
        if head is not None:
            head.setTextAlignment(
                right if col in right_cols else Qt.AlignmentFlag.AlignCenter
            )


class SearchBar(QWidget):
    search_changed = Signal(str)

    def __init__(self, placeholder="검색...", parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._uses_fluent = False
        try:
            from qfluentwidgets import SearchLineEdit

            self.input = SearchLineEdit(self)
            self.input.setPlaceholderText(placeholder)
            self.input.setClearButtonEnabled(True)
            self._uses_fluent = True
        except Exception:
            self.input = QLineEdit()
            self.input.setPlaceholderText(placeholder)
            self.input.setObjectName("searchInput")
            self.input.setClearButtonEnabled(True)

        self.input.textChanged.connect(lambda t: self.search_changed.emit(t))
        self.input.setAccessibleName(placeholder)
        for attr, name in (("searchButton", "검색"), ("clearButton", "검색어 지우기")):
            button = getattr(self.input, attr, None)
            if button is not None:
                button.setAccessibleName(name)
        layout.addWidget(self.input, 1)

    def text(self):
        return self.input.text()

    def clear(self):
        self.input.clear()

    def setFocus(self, reason: Qt.FocusReason = Qt.FocusReason.OtherFocusReason):
        self.input.setFocus(reason)


class SpeedSlider(QWidget):
    speed_changed = Signal(str)
    SPEEDS = ["빠름", "보통", "느림", "매우 느림"]

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        header = QHBoxLayout()
        header.setSpacing(8)
        self.label = QLabel("보통")
        self.label.setObjectName("speedLabel")
        self.label.setStyleSheet("font-weight: 600;")
        header.addWidget(self.label)
        self.desc_label = QLabel("")
        self.desc_label.setObjectName("fieldLabel")
        header.addWidget(self.desc_label)
        header.addStretch()
        layout.addLayout(header)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 3)
        self.slider.setPageStep(1)
        self.slider.setValue(1)
        self.slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.slider.valueChanged.connect(self._on_change)
        self.slider.setToolTip(
            "천천히 수집할수록 네이버에서 접속이 막힐 위험이 줄어듭니다."
        )
        self.slider.setAccessibleName("수집 속도")
        layout.addWidget(self.slider)
        self._refresh_text(self.SPEEDS[1])

    def _refresh_text(self, speed):
        self.label.setText(speed)
        desc = CRAWL_SPEED_PRESETS.get(speed, {}).get("desc", "")
        self.desc_label.setText(desc)

    def _on_change(self, val):
        speed = self.SPEEDS[val]
        self._refresh_text(speed)
        self.speed_changed.emit(speed)

    def current_speed(self):
        return self.SPEEDS[self.slider.value()]

    def set_speed(self, speed):
        if speed in self.SPEEDS:
            self.slider.setValue(self.SPEEDS.index(speed))


class ProgressWidget(QWidget):
    """진행 상태 위젯 - 예상 시간 표시"""

    IDLE_TEXT = "수집을 시작하면 진행 상황이 여기에 표시됩니다."

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # 상태 표시줄
        status_layout = QHBoxLayout()
        self.status_label = QLabel(self.IDLE_TEXT)
        self.status_label.setObjectName("progressStatus")
        self.status_label.setStyleSheet("font-weight: 600;")
        status_layout.addWidget(self.status_label)

        self.time_label = QLabel("")
        self.time_label.setObjectName("progressTime")
        self.time_label.setObjectName("fieldLabel")
        status_layout.addStretch()
        status_layout.addWidget(self.time_label)
        layout.addLayout(status_layout)

        # 프로그레스바
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedHeight(18)
        layout.addWidget(self.progress_bar)

    def update_progress(self, percent, current_name, remaining_seconds):
        self.progress_bar.setValue(percent)
        self.status_label.setText(str(current_name or "진행 중..."))

        if remaining_seconds > 0:
            mins, secs = divmod(remaining_seconds, 60)
            if mins > 0:
                self.time_label.setText(f"약 {mins}분 {secs}초 남음")
            else:
                self.time_label.setText(f"약 {secs}초 남음")
        else:
            self.time_label.setText("")

    def reset(self):
        self.progress_bar.setValue(0)
        self.status_label.setText(self.IDLE_TEXT)
        self.time_label.setText("")

    def complete(self):
        self.progress_bar.setValue(100)
        self.status_label.setText("수집을 마쳤습니다.")
        self.time_label.setText("")


class ColoredTableWidgetItem(QTableWidgetItem):
    def __init__(self, text, trade_type=None, is_dark=True):
        super().__init__(text)
        if trade_type in TRADE_COLORS:
            colors = TRADE_COLORS[trade_type]
            bg = colors["dark_bg"] if is_dark else colors["bg"]
            fg = colors["dark_fg"] if is_dark else colors["fg"]
            self.setBackground(QColor(bg))
            self.setForeground(QColor(fg))


class SummaryCard(QFrame):
    """수집 결과 건수 요약. 폭이 모자라면 두 줄로 접어 숫자가 잘리지 않게 한다."""

    #: (속성 이름, 제목, 색 토큰, 설명). 색은 가격 움직임·신규에만 쓴다.
    total_widget: QWidget
    trade_widget: QWidget
    jeonse_widget: QWidget
    monthly_widget: QWidget
    filtered_widget: QWidget
    new_widget: QWidget
    price_up_widget: QWidget
    price_down_widget: QWidget

    TILES = (
        ("total_widget", "전체", "text_primary", "이번 수집에서 조건에 맞아 담은 매물 수입니다."),
        ("trade_widget", "매매", "text_primary", ""),
        ("jeonse_widget", "전세", "text_primary", ""),
        ("monthly_widget", "월세", "text_primary", ""),
        ("new_widget", "신규", "new_badge", "지난 수집에는 없다가 이번에 새로 나온 매물 수입니다."),
        ("price_up_widget", "가격 상승", "price_up", "지난 수집보다 가격이 오른 매물 수입니다."),
        ("price_down_widget", "가격 하락", "price_down", "지난 수집보다 가격이 내린 매물 수입니다."),
        (
            "filtered_widget",
            "조건 제외",
            "text_secondary",
            "「조건·속도 설정」에서 정한 면적·가격 범위에 맞지 않아 담지 않은 매물 수입니다.\n"
            "이 숫자가 크면 조건이 너무 좁은지 확인해 보세요.",
        ),
    )

    def __init__(self, parent=None, theme="dark"):
        super().__init__(parent)
        self.setObjectName("summaryCard")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAutoFillBackground(True)
        self._theme = theme if theme in COLORS else "dark"
        self._columns = 0
        self._tiles = []
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(12, 8, 12, 8)
        self._grid.setHorizontalSpacing(8)
        self._grid.setVerticalSpacing(4)
        for attr, title, _token, tip in self.TILES:
            tile = self._create_stat_widget(title)
            tile.setToolTip(tip)
            setattr(self, attr, tile)
            self._tiles.append(tile)
        self._apply_colors()
        self._reflow()

    def _apply_colors(self):
        c = COLORS[self._theme]
        for tile, (_attr, _title, token, _tip) in zip(
            self._tiles, self.TILES, strict=True
        ):
            for label in tile.findChildren(QLabel):
                if label.objectName() == "value":
                    label.setStyleSheet(
                        f"color: {c[token]}; font-size: 18px; font-weight: 700;"
                    )
                else:
                    label.setStyleSheet(
                        f"color: {c['text_secondary']}; font-size: 12px;"
                    )

    def set_theme(self, theme):
        """테마 변경 시 호출"""
        self._theme = theme if theme in COLORS else "dark"
        self._apply_colors()

    def _create_stat_widget(self, title):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(2)
        layout.addWidget(QLabel(title))
        value_label = QLabel("0건")
        value_label.setObjectName("value")
        layout.addWidget(value_label)
        return widget

    def _row_width(self, columns: int) -> int:
        """``columns`` 열로 놓을 때 필요한 폭 (열마다 가장 넓은 타일 기준)."""
        hints = [tile.sizeHint().width() for tile in self._tiles]
        needed = sum(max(hints[col::columns]) for col in range(columns))
        margins = self._grid.contentsMargins()
        gaps = self._grid.horizontalSpacing() * (columns - 1)
        return needed + gaps + margins.left() + margins.right()

    def _reflow(self):
        full = len(self._tiles)
        columns = full if self.width() >= self._row_width(full) else full // 2
        if columns == self._columns:
            return
        self._columns = columns
        for index, tile in enumerate(self._tiles):
            self._grid.addWidget(tile, *divmod(index, columns))
        for col in range(full):
            self._grid.setColumnStretch(col, 1 if col < columns else 0)
        self.updateGeometry()

    def minimumSizeHint(self):
        # 한 줄 배치의 폭이 최소 폭으로 굳으면 창을 줄여도 접히지 않는다.
        return QSize(self._row_width(len(self._tiles) // 2), self.sizeHint().height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reflow()

    def update_stats(
        self,
        total=0,
        trade=0,
        jeonse=0,
        monthly=0,
        filtered=0,
        new_count=0,
        price_up=0,
        price_down=0,
    ):
        """통계 업데이트 (안전하게)"""

        def safe_set(widget, text):
            child = widget.findChild(QLabel, "value")
            if child is not None:
                child.setText(text)

        safe_set(self.total_widget, f"{total}건")
        safe_set(self.trade_widget, f"{trade}건")
        safe_set(self.jeonse_widget, f"{jeonse}건")
        safe_set(self.monthly_widget, f"{monthly}건")
        safe_set(self.filtered_widget, f"{filtered}건")
        safe_set(self.new_widget, f"{new_count}건")
        safe_set(self.price_up_widget, f"{price_up}건")
        safe_set(self.price_down_widget, f"{price_down}건")
        self._reflow()

    def reset(self):
        self.update_stats(0, 0, 0, 0, 0, 0, 0, 0)


class SortableTableWidgetItem(QTableWidgetItem):
    def __init__(self, text):
        super().__init__(text)

    def __lt__(self, other):
        try:
            # 숫자 비교 시도 (가격, 면적 등)
            val1 = float(
                self.text()
                .replace(",", "")
                .replace("만", "")
                .replace("억", "")
                .replace("평", "")
                .split()[0]
            )
            val2 = float(
                other.text()
                .replace(",", "")
                .replace("만", "")
                .replace("억", "")
                .replace("평", "")
                .split()[0]
            )
            return val1 < val2
        except (ValueError, IndexError):
            return super().__lt__(other)


class NumericSortTableWidgetItem(QTableWidgetItem):
    """보이는 글자("3억 5,000만/평")와 상관없이 UserRole에 넣은 숫자로 정렬한다."""

    def __lt__(self, other):
        try:
            return float(self.data(Qt.ItemDataRole.UserRole) or 0) < float(
                other.data(Qt.ItemDataRole.UserRole) or 0
            )
        except (TypeError, ValueError):
            return super().__lt__(other)


def build_page_header(title: str, subtitle: str = "") -> QWidget:
    """모든 화면 상단에 같은 모양으로 쓰는 제목 + 한 줄 설명."""
    header = QWidget()
    box = QVBoxLayout(header)
    box.setContentsMargins(0, 0, 0, 4)
    box.setSpacing(2)
    title_label = QLabel(title)
    title_label.setObjectName("pageTitle")
    box.addWidget(title_label)
    if subtitle:
        sub = QLabel(subtitle)
        sub.setObjectName("pageSubtitle")
        sub.setWordWrap(True)
        box.addWidget(sub)
    return header
