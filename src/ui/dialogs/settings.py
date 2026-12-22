"""Settings dialog — basic vs advanced progressive disclosure."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.managers import settings
from src.ui.widgets.accessibility import apply_accessible_names
from src.utils.constants import CRAWL_SPEED_PRESETS, SHORTCUTS
from src.utils.helpers import PriceConverter
from src.utils.result_columns import RESULT_EXTRA_COLUMN_DEFS
from src.utils.ui_labels import SETTINGS_TAB_ADVANCED, SETTINGS_TAB_BASIC, asset_label


def _scroll_wrap(widget: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QScrollArea.Shape.NoFrame)
    area.setWidget(widget)
    # 스크롤 영역이 기본(밝은) 바탕을 칠하지 않도록 한다 — 대화창 테마 색을 그대로 쓴다.
    area.setStyleSheet("QScrollArea { background: transparent; }")
    viewport = area.viewport()
    if viewport is not None:
        viewport.setAutoFillBackground(False)
    widget.setAutoFillBackground(False)
    return area


def _foldable(title: str, group: QGroupBox, layout) -> QPushButton:
    """고급 탭 밀도 줄이기: 잘 안 쓰는 묶음은 제목 한 줄로 접어 둔다."""
    button = QPushButton()
    button.setObjectName("disclosureBtn")
    button.setCheckable(True)
    button.setCursor(Qt.CursorShape.PointingHandCursor)

    def _sync(checked: bool):
        button.setText(("▾  " if checked else "▸  ") + title)
        group.setVisible(bool(checked))

    # 제목은 접는 버튼이 대신하므로 그룹 상단의 제목 자리를 줄인다.
    group.setStyleSheet("QGroupBox { padding-top: 12px; }")
    button.toggled.connect(_sync)
    _sync(False)
    layout.addWidget(button)
    layout.addWidget(group)
    return button


def _hint(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setWordWrap(True)
    lbl.setObjectName("hintLabel")
    return lbl


class SettingsDialog(QDialog):
    settings_changed = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._extra_column_checks: dict[str, QCheckBox] = {}
        self._setup_ui()
        apply_accessible_names(self)
        self._load()

    def _setup_ui(self):
        self.setWindowTitle("설정")
        self.setMinimumSize(620, 600)
        root = QVBoxLayout(self)
        root.setSpacing(10)

        tabs = QTabWidget()
        tabs.addTab(_scroll_wrap(self._build_basic_tab()), SETTINGS_TAB_BASIC)
        tabs.addTab(_scroll_wrap(self._build_advanced_tab()), SETTINGS_TAB_ADVANCED)
        root.addWidget(tabs)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_button is not None:
            ok_button.setText("저장")
            ok_button.setObjectName("primaryBtn")
        cancel_button = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        if cancel_button is not None:
            cancel_button.setText("취소")
            cancel_button.setObjectName("secondaryBtn")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    # ── Basic ────────────────────────────────────────────────────────

    def _build_basic_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        theme_group = QGroupBox("화면 테마")
        theme_layout = QHBoxLayout()
        self.combo_theme = QComboBox()
        self.combo_theme.addItem("어두운 테마", "dark")
        self.combo_theme.addItem("밝은 테마", "light")
        self.combo_theme.addItem("윈도우 설정 따르기", "auto")
        theme_layout.addWidget(QLabel("테마"))
        theme_layout.addWidget(self.combo_theme)
        theme_layout.addStretch()
        theme_group.setLayout(theme_layout)
        layout.addWidget(theme_group)

        system_group = QGroupBox("앱 동작")
        system_layout = QVBoxLayout()
        self.check_tray = QCheckBox(
            "창을 닫아도 끄지 않고 작업 표시줄 알림 영역(트레이)에 두기"
        )
        self.check_notify = QCheckBox("가격 알림을 윈도우 알림으로 받기")
        self.check_confirm = QCheckBox("종료 전 확인 창 띄우기")
        self.check_sound = QCheckBox("수집이 끝나면 소리로 알리기")
        for w in (
            self.check_tray,
            self.check_notify,
            self.check_confirm,
            self.check_sound,
        ):
            system_layout.addWidget(w)
        system_group.setLayout(system_layout)
        layout.addWidget(system_group)

        crawl_group = QGroupBox("수집")
        crawl_layout = QGridLayout()
        self.combo_speed = QComboBox()
        self.combo_speed.addItems(list(CRAWL_SPEED_PRESETS.keys()))
        crawl_layout.addWidget(QLabel("수집 속도"), 0, 0)
        crawl_layout.addWidget(self.combo_speed, 0, 1)
        crawl_layout.addWidget(
            _hint(
                "너무 빠르면 네이버에서 잠시 접속을 막을 수 있습니다. 보통을 권장합니다."
            ),
            1,
            0,
            1,
            2,
        )

        self.check_include_pre = QCheckBox("분양권 매물도 함께 수집")
        self.check_include_pre.setToolTip("켜면 목록 건수가 늘 수 있습니다.")
        crawl_layout.addWidget(self.check_include_pre, 2, 0, 1, 2)

        self.check_detail_enrichment = QCheckBox(
            "중개소·기존 전세금 등 상세 정보도 가져오기"
        )
        self.check_detail_enrichment.setToolTip(
            "끄면 수집이 훨씬 빨라지지만 중개소·전화·기존 전세금 칸이 비게 됩니다."
        )
        crawl_layout.addWidget(self.check_detail_enrichment, 3, 0, 1, 2)

        self.check_compact_duplicates = QCheckBox("같은 매물은 하나로 묶어 보기")
        crawl_layout.addWidget(self.check_compact_duplicates, 4, 0, 1, 2)
        crawl_group.setLayout(crawl_layout)
        layout.addWidget(crawl_group)

        display_group = QGroupBox("결과 화면")
        display_layout = QVBoxLayout()
        sort_row = QHBoxLayout()
        self.combo_sort_col = QComboBox()
        self.combo_sort_col.addItems(["가격", "면적", "단지명", "거래유형"])
        self.combo_sort_order = QComboBox()
        self.combo_sort_order.addItems(["낮은 순 / 가나다 순", "높은 순 / 역순"])
        sort_row.addWidget(QLabel("기본 정렬"))
        sort_row.addWidget(self.combo_sort_col)
        sort_row.addWidget(self.combo_sort_order)
        sort_row.addStretch()
        display_layout.addLayout(sort_row)
        self.check_show_new_badge = QCheckBox("새로 나온 매물 표시")
        self.check_show_price_change = QCheckBox("가격 변동 표시")
        self.check_card_extra_meta = QCheckBox("카드에 동·타입 한 줄 보여 주기")
        for w in (
            self.check_show_new_badge,
            self.check_show_price_change,
            self.check_card_extra_meta,
        ):
            display_layout.addWidget(w)
        display_group.setLayout(display_layout)
        layout.addWidget(display_group)

        geo_group = QGroupBox("지도로 찾기 기본값")
        geo_layout = QGridLayout()
        self.spin_geo_zoom = QSpinBox()
        self.spin_geo_zoom.setRange(12, 18)
        self.spin_geo_rings = QSpinBox()
        self.spin_geo_rings.setRange(0, 6)
        self.spin_geo_rings.setToolTip(
            "0이면 현재 위치만, 숫자가 클수록 주변을 더 넓게 훑습니다."
        )
        geo_layout.addWidget(QLabel("지도 확대 단계"), 0, 0)
        geo_layout.addWidget(self.spin_geo_zoom, 0, 1)
        geo_layout.addWidget(QLabel("주변까지 넓히기(단계)"), 1, 0)
        geo_layout.addWidget(self.spin_geo_rings, 1, 1)
        self.check_geo_asset_apt = QCheckBox("아파트")
        self.check_geo_asset_vl = QCheckBox("빌라·연립")
        asset_row = QHBoxLayout()
        asset_row.addWidget(self.check_geo_asset_apt)
        asset_row.addWidget(self.check_geo_asset_vl)
        asset_row.addStretch()
        geo_layout.addWidget(QLabel("찾을 주택 종류"), 2, 0)
        geo_layout.addLayout(asset_row, 2, 1)
        geo_group.setLayout(geo_layout)
        layout.addWidget(geo_group)

        layout.addWidget(
            _hint(
                "수집이 자주 실패할 때 조정하는 세부 항목은 「고급」 탭에 있습니다. 평소에는 건드리지 않아도 됩니다."
            )
        )
        layout.addStretch()
        return page

    # ── Advanced ─────────────────────────────────────────────────────

    def _build_advanced_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)
        layout.addWidget(
            _hint(
                "수집이 자주 실패하거나 느릴 때만 조정하세요. 잘 모르겠다면 그대로 두는 것이 가장 안전합니다."
            )
        )

        engine_group = QGroupBox("수집 엔진 · 다시 시도")
        engine_layout = QGridLayout()
        self.combo_engine = QComboBox()
        self.combo_engine.addItem("기본 엔진 (Playwright, 권장)", "playwright")
        self.combo_engine.addItem("보조 엔진 (Selenium, 아파트만)", "selenium")
        engine_layout.addWidget(QLabel("수집 엔진"), 0, 0)
        engine_layout.addWidget(self.combo_engine, 0, 1)

        self.check_retry_on_error = QCheckBox("실패 시 자동으로 다시 시도")
        self.check_retry_on_error.toggled.connect(
            lambda checked: self.spin_max_retry_count.setEnabled(bool(checked))
        )
        engine_layout.addWidget(self.check_retry_on_error, 1, 0, 1, 2)
        engine_layout.addWidget(QLabel("다시 시도 횟수"), 2, 0)
        self.spin_max_retry_count = QSpinBox()
        self.spin_max_retry_count.setRange(0, 10)
        engine_layout.addWidget(self.spin_max_retry_count, 2, 1)
        self.check_fallback_engine = QCheckBox(
            "기본 엔진이 실패하면 보조 엔진으로 이어서 수집"
        )
        engine_layout.addWidget(self.check_fallback_engine, 3, 0, 1, 2)
        engine_group.setLayout(engine_layout)
        layout.addWidget(engine_group)

        detail_group = QGroupBox("")
        detail_layout = QGridLayout()
        self.check_detail_front_api = QCheckBox(
            "중개 정보를 빠른 경로로 먼저 가져오기 (권장)"
        )
        self.check_detail_front_api.setToolTip(
            "매물 상세 화면을 열기 전에 네이버 API로 중개소·중개사·전화를 먼저 가져옵니다.\n"
            "같은 정보를 약 7배 빠르게 받고, 못 받은 매물만 상세 화면을 엽니다."
        )
        detail_layout.addWidget(self.check_detail_front_api, 0, 0, 1, 2)
        self.check_detail_front_api_only = QCheckBox(
            "빠른 경로로 못 받아도 상세 화면은 열지 않기"
        )
        self.check_detail_front_api_only.setToolTip(
            "상세 화면이 열리지 않거나 너무 느릴 때 켜 보세요.\n"
            "빠른 경로로 받지 못한 매물은 중개 정보가 빈 채로 남습니다."
        )
        detail_layout.addWidget(self.check_detail_front_api_only, 1, 0, 1, 2)
        detail_layout.addWidget(QLabel("단지마다 상세 정보를 가져올 매물 수"), 2, 0)
        self.spin_detail_max = QSpinBox()
        self.spin_detail_max.setRange(0, 500)
        self.spin_detail_max.setSpecialValueText("제한 없음")
        self.spin_detail_max.setToolTip(
            "큰 단지(매물 수천 건)는 상세 정보를 모두 받는 데 오래 걸립니다.\n"
            "필요한 만큼만 정해 두면 수집이 빨라지고 네이버 접속 제한 위험도 줄어듭니다."
        )
        detail_layout.addWidget(self.spin_detail_max, 2, 1)
        detail_layout.addWidget(QLabel("목록 한 장 넘길 때마다 대기 (ms)"), 3, 0)
        self.spin_article_page_delay = QSpinBox()
        self.spin_article_page_delay.setRange(0, 2000)
        self.spin_article_page_delay.setSingleStep(50)
        self.spin_article_page_delay.setToolTip(
            "매물 목록을 다음 장으로 넘길 때 쉬는 시간입니다. 새 네이버 목록은 최소 400ms를 지킵니다."
        )
        detail_layout.addWidget(self.spin_article_page_delay, 3, 1)
        self.check_article_api_fast_path = QCheckBox(
            "예전 목록 경로에서도 빠른 조회 사용 (권장)"
        )
        self.check_article_api_fast_path.setToolTip(
            "매물 목록은 새 네이버(fin.land)에서 먼저 받습니다.\n"
            "그게 안 될 때 쓰는 예전 경로(new.land)에서 화면 대신 빠른 조회를 씁니다."
        )
        detail_layout.addWidget(self.check_article_api_fast_path, 4, 0, 1, 2)
        detail_group.setLayout(detail_layout)
        _foldable("상세 정보 가져오는 방식", detail_group, layout)

        perf_group = QGroupBox("")
        perf_layout = QGridLayout()
        self.spin_history_batch = QSpinBox()
        self.spin_history_batch.setRange(20, 5000)
        self.spin_history_batch.setSingleStep(20)
        self.spin_filter_debounce = QSpinBox()
        self.spin_filter_debounce.setRange(80, 1000)
        self.spin_filter_debounce.setSingleStep(20)
        self.spin_max_log_lines = QSpinBox()
        self.spin_max_log_lines.setRange(200, 20000)
        self.spin_max_log_lines.setSingleStep(100)
        self.spin_playwright_workers = QSpinBox()
        self.spin_playwright_workers.setRange(1, 16)
        self.spin_playwright_workers.setToolTip(
            "동시에 띄우는 상세 페이지 수입니다. 낮을수록 가볍습니다 (권장 2~4)."
        )
        self.check_playwright_headless = QCheckBox(
            "수집용 브라우저 창을 화면에 띄우지 않기"
        )
        self.check_block_heavy_resources = QCheckBox(
            "이미지·글꼴은 불러오지 않아 더 빠르게 수집"
        )
        self.spin_playwright_drain_timeout = QSpinBox()
        self.spin_playwright_drain_timeout.setRange(100, 20000)
        self.spin_playwright_drain_timeout.setSingleStep(100)
        self.spin_playwright_navigation_timeout = QSpinBox()
        self.spin_playwright_navigation_timeout.setRange(1000, 60000)
        self.spin_playwright_navigation_timeout.setSingleStep(1000)
        self.spin_article_api_timeout = QSpinBox()
        self.spin_article_api_timeout.setRange(300, 20000)
        self.spin_article_api_timeout.setSingleStep(100)
        self.spin_article_response_wait = QSpinBox()
        self.spin_article_response_wait.setRange(100, 20000)
        self.spin_article_response_wait.setSingleStep(100)

        rows = [
            (0, "가격 기록을 한 번에 저장하는 건수", self.spin_history_batch),
            (1, "결과 검색이 반응하기까지 대기 (ms)", self.spin_filter_debounce),
            (2, "진행 기록 최대 줄 수", self.spin_max_log_lines),
            (3, "상세 정보를 동시에 가져오는 수", self.spin_playwright_workers),
            (6, "응답을 기다리는 최대 시간 (ms)", self.spin_playwright_drain_timeout),
            (
                7,
                "페이지가 열리기를 기다리는 최대 시간 (ms)",
                self.spin_playwright_navigation_timeout,
            ),
            (
                8,
                "빠른 목록 조회를 기다리는 최대 시간 (ms)",
                self.spin_article_api_timeout,
            ),
            (
                9,
                "목록 응답이 없을 때 넘어가기까지 대기 (ms)",
                self.spin_article_response_wait,
            ),
        ]
        for row, label, widget in rows:
            perf_layout.addWidget(QLabel(label), row, 0)
            perf_layout.addWidget(widget, row, 1)
        perf_layout.addWidget(self.check_playwright_headless, 4, 0, 1, 2)
        perf_layout.addWidget(self.check_block_heavy_resources, 5, 0, 1, 2)
        perf_group.setLayout(perf_layout)
        _foldable("속도와 안정성 세부값 (문제 해결용)", perf_group, layout)

        geo_adv = QGroupBox("")
        geo_layout = QGridLayout()
        self.spin_geo_step = QSpinBox()
        self.spin_geo_step.setRange(120, 1600)
        self.spin_geo_step.setSingleStep(40)
        self.spin_geo_dwell = QSpinBox()
        self.spin_geo_dwell.setRange(100, 5000)
        self.spin_geo_dwell.setSingleStep(100)
        self.check_geo_incomplete_safety_mode = QCheckBox(
            "탐색이 중간에 끊기면 그 결과를 가격 기록에 반영하지 않기 (권장)"
        )
        self.spin_geo_step.setSuffix(" px")
        self.spin_geo_step.setToolTip(
            "주변 구역을 나눌 때 구역 사이 거리(지도 화면 픽셀 기준)입니다. 기본값을 권장합니다."
        )
        self.spin_geo_dwell.setSuffix(" ms")
        self.spin_geo_dwell.setToolTip(
            "한 구역의 단지 목록을 받은 뒤 다음 구역으로 넘어가기 전에 쉬는 시간입니다.\n너무 짧으면 네이버가 잠시 접속을 막을 수 있습니다. (1000ms = 1초)"
        )
        geo_layout.addWidget(QLabel("지도 탐색 구역 간격"), 0, 0)
        geo_layout.addWidget(self.spin_geo_step, 0, 1)
        geo_layout.addWidget(QLabel("구역마다 쉬는 시간"), 1, 0)
        geo_layout.addWidget(self.spin_geo_dwell, 1, 1)
        geo_layout.addWidget(self.check_geo_incomplete_safety_mode, 2, 0, 1, 2)
        geo_layout.addWidget(
            _hint("오피스텔은 아직 지원하지 않습니다."),
            3,
            0,
            1,
            2,
        )
        geo_adv.setLayout(geo_layout)
        _foldable("지도로 찾기 세부값", geo_adv, layout)

        extra_group = QGroupBox("결과 표에 더 보여 줄 항목")
        extra_layout = QVBoxLayout()
        extra_layout.addWidget(_hint("체크한 항목이 결과 표에 추가로 나타납니다."))
        self._extra_column_checks = {}
        for defn in RESULT_EXTRA_COLUMN_DEFS:
            cb = QCheckBox(str(defn["header"]))
            self._extra_column_checks[defn["id"]] = cb
            extra_layout.addWidget(cb)
        extra_group.setLayout(extra_layout)
        layout.addWidget(extra_group)
        layout.addStretch()
        return page

    # ── load / save (settings keys unchanged) ─────────────────────────

    def _load(self):
        def _int_setting(key, default):
            raw = settings.get(key, default)
            if raw is None:
                return int(default)
            try:
                return int(raw)
            except (TypeError, ValueError):
                return int(default)

        theme_token = str(settings.get("theme", "dark") or "dark")
        theme_idx = self.combo_theme.findData(theme_token)
        self.combo_theme.setCurrentIndex(theme_idx if theme_idx >= 0 else 0)
        self.check_tray.setChecked(settings.get("minimize_to_tray", True))
        self.check_notify.setChecked(settings.get("show_notifications", True))
        self.check_confirm.setChecked(settings.get("confirm_before_close", True))
        self.check_sound.setChecked(settings.get("play_sound_on_complete", True))
        self.combo_speed.setCurrentText(settings.get("crawl_speed", "보통"))
        engine_token = str(settings.get("crawl_engine", "playwright") or "playwright")
        engine_idx = self.combo_engine.findData(engine_token)
        self.combo_engine.setCurrentIndex(engine_idx if engine_idx >= 0 else 0)
        self.check_retry_on_error.setChecked(bool(settings.get("retry_on_error", True)))
        self.spin_max_retry_count.setValue(max(0, _int_setting("max_retry_count", 3)))
        self.spin_max_retry_count.setEnabled(self.check_retry_on_error.isChecked())
        self.check_fallback_engine.setChecked(
            bool(settings.get("fallback_engine_enabled", True))
        )
        self.check_include_pre.setChecked(
            bool(settings.get("include_pre_sale_rights", False))
        )
        self.check_detail_enrichment.setChecked(
            bool(settings.get("detail_enrichment_enabled", True))
        )
        self.check_detail_front_api.setChecked(
            bool(settings.get("detail_front_api_enabled", True))
        )
        self.check_detail_front_api_only.setChecked(
            bool(settings.get("detail_front_api_only", False))
        )
        self.spin_detail_max.setValue(
            max(0, _int_setting("detail_enrichment_max_per_complex", 0))
        )
        self.spin_article_page_delay.setValue(
            max(0, _int_setting("article_api_page_delay_ms", 150))
        )
        self.combo_sort_col.setCurrentText(settings.get("default_sort_column", "가격"))
        self.combo_sort_order.setCurrentIndex(
            0 if settings.get("default_sort_order", "asc") == "asc" else 1
        )
        self.spin_history_batch.setValue(
            int(settings.get("history_batch_size", 200) or 200)
        )
        self.spin_filter_debounce.setValue(
            int(settings.get("result_filter_debounce_ms", 220) or 220)
        )
        self.spin_max_log_lines.setValue(
            int(settings.get("max_log_lines", 1500) or 1500)
        )
        self.check_compact_duplicates.setChecked(
            bool(settings.get("compact_duplicate_listings", True))
        )
        self.spin_playwright_workers.setValue(
            int(settings.get("playwright_detail_workers", 4) or 4)
        )
        self.check_playwright_headless.setChecked(
            bool(settings.get("playwright_headless", True))
        )
        self.check_block_heavy_resources.setChecked(
            bool(settings.get("playwright_block_heavy_resources", True))
        )
        self.spin_playwright_drain_timeout.setValue(
            int(settings.get("playwright_response_drain_timeout_ms", 3000) or 3000)
        )
        self.spin_playwright_navigation_timeout.setValue(
            int(settings.get("playwright_navigation_timeout_ms", 15000) or 15000)
        )
        self.check_article_api_fast_path.setChecked(
            bool(settings.get("playwright_article_api_fast_path", True))
        )
        self.spin_article_api_timeout.setValue(
            int(settings.get("playwright_article_api_timeout_ms", 2500) or 2500)
        )
        self.spin_article_response_wait.setValue(
            int(settings.get("playwright_article_response_wait_ms", 1200) or 1200)
        )
        self.spin_geo_zoom.setValue(int(settings.get("geo_default_zoom", 15) or 15))
        self.spin_geo_rings.setValue(max(0, _int_setting("geo_grid_rings", 1)))
        self.spin_geo_step.setValue(int(settings.get("geo_grid_step_px", 480) or 480))
        self.spin_geo_dwell.setValue(
            int(settings.get("geo_sweep_dwell_ms", 600) or 600)
        )
        asset_types = settings.get("geo_asset_types", ["APT", "VL"]) or ["APT", "VL"]
        self.check_geo_asset_apt.setChecked("APT" in asset_types)
        self.check_geo_asset_vl.setChecked("VL" in asset_types)
        self.check_geo_incomplete_safety_mode.setChecked(
            bool(settings.get("geo_incomplete_safety_mode", True))
        )
        self.check_show_new_badge.setChecked(bool(settings.get("show_new_badge", True)))
        self.check_show_price_change.setChecked(
            bool(settings.get("show_price_change", True))
        )
        self.check_card_extra_meta.setChecked(
            bool(settings.get("card_show_extra_meta", True))
        )
        enabled_extra = set(settings.get("result_extra_columns", []) or [])
        for col_id, cb in self._extra_column_checks.items():
            cb.setChecked(col_id in enabled_extra)

    def _save(self):
        asset_types = []
        if self.check_geo_asset_apt.isChecked():
            asset_types.append("APT")
        if self.check_geo_asset_vl.isChecked():
            asset_types.append("VL")
        if not asset_types:
            QMessageBox.warning(
                self,
                "주택 종류를 선택해 주세요",
                "아파트 또는 빌라·연립 중 하나 이상 선택해 주세요.",
            )
            return

        extra_cols = [
            col_id for col_id, cb in self._extra_column_checks.items() if cb.isChecked()
        ]
        theme_data = self.combo_theme.currentData()
        engine_data = self.combo_engine.currentData()
        new = {
            "theme": str(theme_data or "dark"),
            "minimize_to_tray": self.check_tray.isChecked(),
            "show_notifications": self.check_notify.isChecked(),
            "confirm_before_close": self.check_confirm.isChecked(),
            "play_sound_on_complete": self.check_sound.isChecked(),
            "crawl_speed": self.combo_speed.currentText(),
            "crawl_engine": str(engine_data or "playwright"),
            "retry_on_error": self.check_retry_on_error.isChecked(),
            "max_retry_count": self.spin_max_retry_count.value(),
            "fallback_engine_enabled": self.check_fallback_engine.isChecked(),
            "include_pre_sale_rights": self.check_include_pre.isChecked(),
            "detail_enrichment_enabled": self.check_detail_enrichment.isChecked(),
            "detail_front_api_enabled": self.check_detail_front_api.isChecked(),
            "detail_front_api_only": self.check_detail_front_api_only.isChecked(),
            "detail_enrichment_max_per_complex": self.spin_detail_max.value(),
            "article_api_page_delay_ms": self.spin_article_page_delay.value(),
            "default_sort_column": self.combo_sort_col.currentText(),
            "default_sort_order": "asc"
            if self.combo_sort_order.currentIndex() == 0
            else "desc",
            "history_batch_size": self.spin_history_batch.value(),
            "result_filter_debounce_ms": self.spin_filter_debounce.value(),
            "max_log_lines": self.spin_max_log_lines.value(),
            "startup_lazy_noncritical_tabs": False,
            "compact_duplicate_listings": self.check_compact_duplicates.isChecked(),
            "playwright_detail_workers": self.spin_playwright_workers.value(),
            "playwright_headless": self.check_playwright_headless.isChecked(),
            "playwright_block_heavy_resources": self.check_block_heavy_resources.isChecked(),
            "playwright_response_drain_timeout_ms": self.spin_playwright_drain_timeout.value(),
            "playwright_navigation_timeout_ms": self.spin_playwright_navigation_timeout.value(),
            "playwright_article_api_fast_path": self.check_article_api_fast_path.isChecked(),
            "playwright_article_api_timeout_ms": self.spin_article_api_timeout.value(),
            "playwright_article_response_wait_ms": self.spin_article_response_wait.value(),
            "geo_default_zoom": self.spin_geo_zoom.value(),
            "geo_grid_rings": self.spin_geo_rings.value(),
            "geo_grid_step_px": self.spin_geo_step.value(),
            "geo_sweep_dwell_ms": self.spin_geo_dwell.value(),
            "geo_asset_types": asset_types,
            "geo_incomplete_safety_mode": self.check_geo_incomplete_safety_mode.isChecked(),
            "show_new_badge": self.check_show_new_badge.isChecked(),
            "show_price_change": self.check_show_price_change.isChecked(),
            "result_extra_columns": extra_cols,
            "card_show_extra_meta": self.check_card_extra_meta.isChecked(),
        }
        settings.update(new)
        self.settings_changed.emit(new)
        self.accept()


class AlertSettingDialog(QDialog):
    PRICE_LIMIT = 9_999_999  # 만원 단위, 약 1,000억
    DEFAULT_PRICE_MAX = {"매매": 100_000, "전세": 100_000, "월세": 300}

    def __init__(self, parent=None, db=None):
        super().__init__(parent)
        self.db = db
        self._setup_ui()
        apply_accessible_names(self)

    @staticmethod
    def _format_alert_scope(asset_type):
        scope = str(asset_type or "ALL").strip().upper() or "ALL"
        if scope == "ALL":
            return "전체"
        return asset_label(scope)

    def _setup_ui(self):
        self.setWindowTitle("가격 알림 설정")
        self.setMinimumSize(650, 550)
        layout = QVBoxLayout(self)

        add_group = QGroupBox("새 알림 만들기")
        add_layout = QGridLayout()
        add_layout.addWidget(QLabel("단지"), 0, 0)
        self.combo_complex = QComboBox()
        for _, name, asset_type, cid, _ in (
            self.db.get_all_complexes() if self.db else []
        ):
            asset_token = str(asset_type or "APT").strip().upper() or "APT"
            self.combo_complex.addItem(
                f"{name}  ·  {asset_label(asset_token)}",
                {
                    "cid": str(cid or ""),
                    "name": str(name or ""),
                    "asset_type": asset_token,
                },
            )
        add_layout.addWidget(self.combo_complex, 0, 1, 1, 3)

        add_layout.addWidget(QLabel("거래 종류"), 1, 0)
        self.combo_type = QComboBox()
        self.combo_type.addItems(["매매", "전세", "월세"])
        add_layout.addWidget(self.combo_type, 1, 1)
        self.check_common_scope = QCheckBox("주택 종류와 상관없이 알림")
        add_layout.addWidget(self.check_common_scope, 1, 2, 1, 2)

        add_layout.addWidget(QLabel("면적 (평)"), 2, 0)
        self.spin_area_min = QDoubleSpinBox()
        self.spin_area_min.setRange(0, 200)
        add_layout.addWidget(self.spin_area_min, 2, 1)
        add_layout.addWidget(QLabel("~"), 2, 2)
        self.spin_area_max = QDoubleSpinBox()
        self.spin_area_max.setRange(0, 200)
        self.spin_area_max.setValue(100)
        add_layout.addWidget(self.spin_area_max, 2, 3)

        add_layout.addWidget(QLabel("가격 (만원)"), 3, 0)
        self.spin_price_min = QSpinBox()
        self.spin_price_min.setRange(0, self.PRICE_LIMIT)
        self.spin_price_min.setGroupSeparatorShown(True)
        self.spin_price_min.setSingleStep(1000)
        add_layout.addWidget(self.spin_price_min, 3, 1)
        add_layout.addWidget(QLabel("~"), 3, 2)
        self.spin_price_max = QSpinBox()
        self.spin_price_max.setRange(0, self.PRICE_LIMIT)
        self.spin_price_max.setGroupSeparatorShown(True)
        self.spin_price_max.setSingleStep(1000)
        add_layout.addWidget(self.spin_price_max, 3, 3)
        self.lbl_price_preview = QLabel("")
        self.lbl_price_preview.setObjectName("hintLabel")
        add_layout.addWidget(self.lbl_price_preview, 4, 1, 1, 3)
        self.spin_price_min.valueChanged.connect(self._update_price_preview)
        self.spin_price_max.valueChanged.connect(self._update_price_preview)
        self.combo_type.currentTextChanged.connect(self._reset_price_range)
        self._reset_price_range(self.combo_type.currentText())

        btn_add = QPushButton("이 조건으로 알림 만들기")
        btn_add.setObjectName("primaryBtn")
        btn_add.clicked.connect(self._add)
        add_layout.addWidget(btn_add, 5, 0, 1, 4)
        add_group.setLayout(add_layout)
        layout.addWidget(add_group)

        layout.addWidget(
            QLabel("만들어 둔 알림 (수집할 때 조건에 맞는 매물이 나오면 알려 줍니다)")
        )
        self.table = QTableWidget()
        self.table.setAccessibleName("가격 알림 목록")
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ["단지", "주택 종류", "거래 종류", "면적", "가격", "켜기", "삭제"]
        )
        from src.ui.widgets.components import configure_data_table

        configure_data_table(
            self.table,
            widths={1: 72, 2: 72, 3: 96, 4: 170, 5: 52, 6: 64},
            stretch=0,
        )
        alert_rows = self.table.verticalHeader()
        if alert_rows is not None:
            alert_rows.setDefaultSectionSize(44)  # 행 안의 버튼 높이
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        btn_close = QPushButton("닫기")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)
        self._load()

    @staticmethod
    def _format_price_range(low, high) -> str:
        def text(value):
            return PriceConverter.to_string(int(value)) if int(value or 0) else "0원"

        return f"{text(low)} ~ {text(high)}"

    def _reset_price_range(self, trade_type: str):
        """월세는 매달 내는 금액이라 매매·전세와 자릿수가 다르다."""
        monthly = trade_type == "월세"
        for spin in (self.spin_price_min, self.spin_price_max):
            spin.setSingleStep(10 if monthly else 1000)
        self.spin_price_min.setValue(0)
        self.spin_price_max.setValue(self.DEFAULT_PRICE_MAX.get(trade_type, 100000))
        self._update_price_preview()

    def _update_price_preview(self, *_args):
        low, high = self.spin_price_min.value(), self.spin_price_max.value()
        if low > high:
            self.lbl_price_preview.setText("최저 가격이 최고 가격보다 높습니다.")
            return
        basis = (
            "매달 내는 월세 기준"
            if self.combo_type.currentText() == "월세"
            else "호가 기준"
        )
        self.lbl_price_preview.setText(
            f"{self._format_price_range(low, high)} ({basis})"
        )

    def _add(self):
        if not self.db:
            return
        if self.combo_complex.count() == 0:
            return
        if self.spin_price_min.value() > self.spin_price_max.value():
            QMessageBox.warning(
                self,
                "가격 범위를 확인해 주세요",
                "최저 가격이 최고 가격보다 높으면 알림이 울리지 않습니다.",
            )
            return
        data = self.combo_complex.currentData()
        if not data:
            return
        cid = str(data.get("cid", "") or "")
        name = str(data.get("name", "") or "")
        asset_type = (
            "ALL"
            if self.check_common_scope.isChecked()
            else str(data.get("asset_type", "APT") or "APT")
        )
        if self.db.add_alert_setting(
            cid,
            name,
            self.combo_type.currentText(),
            self.spin_area_min.value(),
            self.spin_area_max.value(),
            self.spin_price_min.value(),
            self.spin_price_max.value(),
            asset_type=asset_type,
        ):
            self._load()

    def _load(self):
        self.table.setRowCount(0)
        if not self.db:
            return
        for (
            aid,
            cid,
            name,
            asset_type,
            tt,
            amin,
            amax,
            pmin,
            pmax,
            enabled,
        ) in self.db.get_all_alert_settings():
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(name or cid)))
            self.table.setItem(
                row, 1, QTableWidgetItem(self._format_alert_scope(asset_type))
            )
            self.table.setItem(row, 2, QTableWidgetItem(tt))
            self.table.setItem(row, 3, QTableWidgetItem(f"{amin}~{amax}평"))
            self.table.setItem(row, 4, QTableWidgetItem(self._format_price_range(pmin, pmax)))
            check = QCheckBox()
            check.setChecked(enabled == 1)
            if self.db:
                check.stateChanged.connect(
                    lambda s, a=aid, db=self.db: db.toggle_alert_setting(
                        a, s == Qt.CheckState.Checked.value
                    )
                )
            self.table.setCellWidget(row, 5, check)
            btn = QPushButton("삭제")
            btn.clicked.connect(lambda _, a=aid: self._delete(a))
            self.table.setCellWidget(row, 6, btn)

    def _delete(self, aid):
        if self.db:
            self.db.delete_alert_setting(aid)
            self._load()


class ShortcutsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("단축키")
        self.setMinimumSize(450, 400)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        table = QTableWidget()
        table.setColumnCount(2)
        table.setHorizontalHeaderLabels(["기능", "단축키"])
        from src.ui.widgets.components import configure_data_table

        configure_data_table(
            table,
            widths={1: 160},
            stretch=0,
        )
        table.setAlternatingRowColors(True)
        shortcuts_vheader = table.verticalHeader()
        if shortcuts_vheader is not None:
            shortcuts_vheader.setDefaultSectionSize(38)

        shortcuts = [
            ("수집 시작", SHORTCUTS["start_crawl"]),
            ("수집 중지", SHORTCUTS["stop_crawl"]),
            ("엑셀로 저장", SHORTCUTS["save_excel"]),
            ("CSV로 저장", SHORTCUTS["save_csv"]),
            ("새로고침", SHORTCUTS["refresh"]),
            ("결과에서 찾기", SHORTCUTS["search"]),
            ("설정", SHORTCUTS["settings"]),
            ("어두운/밝은 테마 바꾸기", SHORTCUTS["toggle_theme"]),
            ("트레이로 숨기기", SHORTCUTS["minimize_tray"]),
            ("종료", SHORTCUTS["quit"]),
        ]
        table.setRowCount(len(shortcuts))
        for i, (desc, key) in enumerate(shortcuts):
            table.setItem(i, 0, QTableWidgetItem(desc))
            table.setItem(i, 1, QTableWidgetItem(key))

        layout.addWidget(table)
        btn = QPushButton("닫기")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn)
