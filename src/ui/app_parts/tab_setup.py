from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from qfluentwidgets import NavigationInterface

from src.ui.fluent.navigation import (
    ROUTE_CRAWLER,
    ROUTE_DASHBOARD,
    ROUTE_DB,
    ROUTE_FAVORITES,
    ROUTE_GEO,
    ROUTE_GROUP,
    ROUTE_GUIDE,
    ROUTE_HISTORY,
    ROUTE_SCHEDULE,
    ROUTE_STATS,
    prepare_page,
    register_navigation,
    sync_nav_selection,
)
from src.ui.fluent.tab_bridge import TabCompatBridge
from src.utils.ui_labels import (
    TAB_CRAWLER,
    TAB_DASHBOARD,
    TAB_DB,
    TAB_FAVORITES,
    TAB_GEO,
    TAB_GROUP,
    TAB_GUIDE,
    TAB_HISTORY,
    TAB_SCHEDULE,
    TAB_STATS,
)

if TYPE_CHECKING:
    from src.ui.app import *  # noqa: F403


def _secondary_label_qss(theme_name) -> str:
    from src.ui.fluent.design_tokens import secondary_label_qss

    return secondary_label_qss(theme_name)


def _empty_state_qss(theme_name, padding: int = 20) -> str:
    from src.ui.fluent.design_tokens import empty_state_qss

    return empty_state_qss(theme_name, padding=padding)


class AppTabSetupMixin:
    # Stable page indices (tests + legacy mixins). Order must match addTab sequence.
    TAB_CRAWLER = 0
    TAB_GEO = 1
    TAB_DB = 2
    TAB_GROUP = 3
    TAB_SCHEDULE = 4
    TAB_HISTORY = 5
    TAB_STATS = 6
    TAB_DASHBOARD = 7
    TAB_FAVORITES = 8
    TAB_GUIDE = 9

    if TYPE_CHECKING:

        def __getattr__(self: Any, name: str) -> Any: ...

    def _init_ui(self: Any):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        root = QHBoxLayout(main_widget)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.navigationInterface = NavigationInterface(
            self, showMenuButton=True, showReturnButton=False
        )
        try:
            from src.ui.fluent.design_tokens import NAV_EXPAND_MIN_WINDOW
            from src.ui.fluent.design_tokens import NAV_EXPAND_WIDTH as _NAV_W

            self.navigationInterface.setExpandWidth(_NAV_W)
            # 좁은 창에서는 아이콘만 남겨 표가 들어갈 폭을 지킨다.
            self.navigationInterface.setMinimumExpandWidth(NAV_EXPAND_MIN_WINDOW)
        except Exception:
            pass

        content = QWidget()
        content_layout = QVBoxLayout(content)
        from src.ui.fluent.design_tokens import GROUP_GAP as _GG
        from src.ui.fluent.design_tokens import PAGE_MARGIN as _PM

        content_layout.setContentsMargins(_PM, _GG, _PM, _GG)
        from src.ui.fluent.design_tokens import GROUP_GAP as _GG2

        content_layout.setSpacing(_GG2)

        self.stackedWidget = QStackedWidget(content)
        content_layout.addWidget(self.stackedWidget, 1)

        def _on_switch(widget):
            sync_nav_selection(self.navigationInterface, widget)

        self.tabs = TabCompatBridge(
            self.stackedWidget, on_switch=_on_switch, parent=self
        )
        self.status_bar = self.statusBar()

        self.crawler_tab = prepare_page(self._create_crawler_tab(), ROUTE_CRAWLER)
        self.tabs.addTab(self.crawler_tab, TAB_CRAWLER)

        self.geo_tab = prepare_page(self._create_geo_tab(), ROUTE_GEO)
        self.tabs.addTab(self.geo_tab, TAB_GEO)

        self.db_tab = prepare_page(self._create_db_tab(), ROUTE_DB)
        self.tabs.addTab(self.db_tab, TAB_DB)

        self.group_tab = prepare_page(self._create_group_tab(), ROUTE_GROUP)
        self.tabs.addTab(self.group_tab, TAB_GROUP)

        self._setup_schedule_tab()
        self._setup_history_tab()
        self._setup_stats_tab()
        self._setup_dashboard_tab()
        self._setup_favorites_tab()
        self._setup_guide_tab()

        pages = {
            ROUTE_CRAWLER: self.crawler_tab,
            ROUTE_GEO: self.geo_tab,
            ROUTE_DB: self.db_tab,
            ROUTE_GROUP: self.group_tab,
            ROUTE_SCHEDULE: self.schedule_tab,
            ROUTE_HISTORY: self.history_tab,
            ROUTE_STATS: self.stats_tab,
            ROUTE_DASHBOARD: self.dashboard_tab,
            ROUTE_FAVORITES: self.favorites_tab,
            ROUTE_GUIDE: self.guide_tab,
        }
        register_navigation(
            self.navigationInterface,
            pages=pages,
            on_select=self.tabs.setCurrentWidget,
            on_settings=getattr(self, "_show_settings", None),
        )

        # Panel starts COMPACT (48px icons); expand for labeled nav after the
        # window is shown so item animations/opacity settle (srtgo parity).
        try:
            from PySide6.QtCore import QTimer

            QTimer.singleShot(0, self._expand_navigation_if_wide)
        except Exception:
            pass
        root.addWidget(self.navigationInterface)
        root.addWidget(content, 1)

        self.tabs.currentChanged.connect(self._refresh_tab)
        self.tabs.setCurrentWidget(self.crawler_tab)

    def _expand_navigation_if_wide(self: Any):
        from src.ui.fluent.design_tokens import NAV_EXPAND_MIN_WINDOW

        if self.width() >= NAV_EXPAND_MIN_WINDOW:
            self.navigationInterface.expand(useAni=False)

    # Obsolete setup methods removed (replaced by modular widgets)
    # _setup_crawler_tab, _setup_db_tab, _setup_groups_tab removed

    def _create_crawler_tab(self: Any):
        from src.ui.widgets.crawler_tab import CrawlerTab

        tab = CrawlerTab(
            self.db,
            history_manager=self.history_manager,
            theme=self.current_theme,
            maintenance_guard=lambda: self._maintenance_mode,
            article_open_handler=self._open_article_and_track,
            region_open_handler=self._open_geo_region,
        )
        tab.card_view.favorite_toggled.connect(self._on_favorite_toggled)
        tab.favorite_keys_provider = lambda: set(self.favorite_keys)
        tab.data_collected.connect(self._on_crawl_data_collected)
        tab.status_message.connect(self.status_bar.showMessage)
        tab.alert_triggered.connect(self._on_alert_triggered)
        tab.trend_requested.connect(self._open_stats_for_complex)
        return tab

    def _create_geo_tab(self: Any):
        from src.ui.widgets.geo_crawler_tab import GeoCrawlerTab

        tab = GeoCrawlerTab(
            self.db,
            history_manager=self.history_manager,
            theme=self.current_theme,
            maintenance_guard=lambda: self._maintenance_mode,
            article_open_handler=self._open_article_and_track,
        )
        tab.card_view.favorite_toggled.connect(self._on_favorite_toggled)
        tab.favorite_keys_provider = lambda: set(self.favorite_keys)
        tab.data_collected.connect(self._on_crawl_data_collected)
        tab.status_message.connect(self.status_bar.showMessage)
        tab.alert_triggered.connect(self._on_alert_triggered)
        tab.trend_requested.connect(self._open_stats_for_complex)
        # N1: 지도 탭에서 묶음에 단지를 넣어도 예약 대상 목록을 갱신한다.
        tab.groups_updated.connect(self._load_schedule_groups)
        return tab

    def _create_db_tab(self: Any):
        from src.ui.widgets.database_tab import DatabaseTab

        tab = DatabaseTab(self.db)
        tab.trend_requested.connect(self._open_stats_for_complex)
        return tab

    def _create_group_tab(self: Any):
        from src.ui.widgets.group_tab import GroupTab

        tab = GroupTab(self.db)
        tab.groups_updated.connect(self._load_schedule_groups)
        return tab

    def _ensure_db_tab(self: Any):
        tab = getattr(self, "db_tab", None)
        if tab is None:
            tab = self._create_db_tab()
            self.db_tab = tab
        return tab

    def _ensure_group_tab(self: Any):
        tab = getattr(self, "group_tab", None)
        if tab is not None:
            return tab
        tab = self._create_group_tab()
        self.group_tab = tab
        return tab

    def _ensure_favorites_tab(self: Any):
        tab = getattr(self, "favorites_tab", None)
        if tab is None:
            from src.ui.widgets.tabs import FavoritesTab

            tab = FavoritesTab(
                self.db,
                theme=self.current_theme,
                favorite_toggled=self._on_favorite_toggled,
                article_open_handler=self._open_article_and_track,
            )
            self.favorites_tab = tab
        return tab

    def _setup_schedule_tab(self: Any):
        from src.ui.fluent.design_tokens import SPACE_SM as _SM
        from src.ui.fluent.design_tokens import SPACE_XS as _XS
        from src.ui.widgets.components import build_page_header
        from src.utils.ui_labels import SCHEDULE_MODE_LABELS

        self.schedule_tab = QWidget()
        layout = QVBoxLayout(self.schedule_tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(_SM)
        layout.addWidget(
            build_page_header(
                "예약 수집",
                "매일 정한 시간에 자동으로 수집합니다. 앱이 켜져 있어야 하며, 창을 닫아 트레이에 두어도 됩니다.",
            )
        )

        def _label(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setObjectName("fieldLabel")
            return lbl

        sg = QGroupBox("자동 수집 설정")
        form = QGridLayout()
        form.setHorizontalSpacing(_SM)
        form.setVerticalSpacing(_SM)
        form.setColumnStretch(2, 1)
        label_width = 108  # 안쪽 묶음까지 입력란 시작 위치를 맞춘다
        form.setColumnMinimumWidth(0, label_width)

        self.check_schedule = QCheckBox("매일 자동으로 수집하기")
        self.check_schedule.setToolTip(
            "켜 두면 아래에 정한 시간마다 자동으로 수집을 시작합니다."
        )
        form.addWidget(self.check_schedule, 0, 0, 1, 3)

        form.addWidget(_label("시작 시간"), 1, 0)
        self.time_edit = QTimeEdit()
        self.time_edit.setTime(QTime(9, 0))
        self.time_edit.setMinimumWidth(140)
        self.time_edit.setToolTip("매일 이 시간에 수집을 시작합니다.")
        form.addWidget(self.time_edit, 1, 1)

        form.addWidget(_label("수집 방법"), 2, 0)
        self.schedule_mode_combo = QComboBox()
        self.schedule_mode_combo.addItem(SCHEDULE_MODE_LABELS["complex"], "complex")
        self.schedule_mode_combo.addItem(SCHEDULE_MODE_LABELS["geo_sweep"], "geo_sweep")
        self.schedule_mode_combo.setMinimumWidth(200)
        self.schedule_mode_combo.setToolTip(
            "단지 묶음 수집: 미리 묶어 둔 단지들을 수집합니다.\n"
            "지도 범위 수집: 정한 위치 주변을 지도로 훑어 수집합니다."
        )
        form.addWidget(self.schedule_mode_combo, 2, 1)
        sg.setLayout(form)

        self.schedule_group_widget = QWidget()
        gl = QHBoxLayout(self.schedule_group_widget)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(_SM)
        group_label = _label("수집할 묶음")
        group_label.setFixedWidth(label_width)
        gl.addWidget(group_label)
        self.schedule_group_combo = QComboBox()
        self.schedule_group_combo.setMinimumWidth(200)
        self.schedule_group_combo.setToolTip("예약 시간에 수집할 단지 묶음을 고릅니다.")
        gl.addWidget(self.schedule_group_combo)
        gl.addStretch(1)
        form.addWidget(self.schedule_group_widget, 3, 0, 1, 3)

        self.schedule_geo_widget = QWidget()
        geo_layout = QGridLayout(self.schedule_geo_widget)
        geo_layout.setContentsMargins(0, 0, 0, 0)
        geo_layout.setHorizontalSpacing(_SM)
        geo_layout.setVerticalSpacing(_XS)
        geo_layout.setColumnStretch(4, 1)
        geo_layout.setColumnMinimumWidth(0, label_width)

        self.btn_schedule_geo_copy = QPushButton(
            "「지도로 찾기」에서 정한 위치 가져오기"
        )
        self.btn_schedule_geo_copy.setObjectName("secondaryBtn")
        self.btn_schedule_geo_copy.setToolTip(
            "「지도로 찾기」 화면에서 지역을 고른 뒤 누르면 그 위치와 범위를 그대로 가져옵니다."
        )
        self.btn_schedule_geo_copy.clicked.connect(self._copy_geo_tab_to_schedule)
        geo_layout.addWidget(self.btn_schedule_geo_copy, 0, 0, 1, 4)

        geo_layout.addWidget(_label("위도"), 1, 0)
        self.schedule_geo_lat = QDoubleSpinBox()
        self.schedule_geo_lat.setRange(33.0, 39.5)
        self.schedule_geo_lat.setDecimals(6)
        self.schedule_geo_lat.setValue(37.5608)
        geo_layout.addWidget(self.schedule_geo_lat, 1, 1)
        geo_layout.addWidget(_label("경도"), 1, 2)
        self.schedule_geo_lon = QDoubleSpinBox()
        self.schedule_geo_lon.setRange(124.0, 132.1)
        self.schedule_geo_lon.setDecimals(6)
        self.schedule_geo_lon.setValue(126.9888)
        geo_layout.addWidget(self.schedule_geo_lon, 1, 3)

        geo_layout.addWidget(_label("주변까지 넓히기"), 2, 0)
        self.schedule_geo_rings = QSpinBox()
        self.schedule_geo_rings.setRange(0, 6)
        self.schedule_geo_rings.setValue(1)
        self.schedule_geo_rings.setSuffix(" 단계")
        self.schedule_geo_rings.setToolTip(
            "0단계는 정한 위치만, 숫자가 클수록 주변을 더 넓게 훑습니다."
        )
        geo_layout.addWidget(self.schedule_geo_rings, 2, 1)
        geo_layout.addWidget(_label("지도 확대 단계"), 2, 2)
        self.schedule_geo_zoom = QSpinBox()
        self.schedule_geo_zoom.setRange(12, 18)
        self.schedule_geo_zoom.setValue(15)
        geo_layout.addWidget(self.schedule_geo_zoom, 2, 3)

        geo_layout.addWidget(_label("구역 간격"), 3, 0)
        self.schedule_geo_step = QSpinBox()
        self.schedule_geo_step.setRange(120, 1600)
        self.schedule_geo_step.setSingleStep(40)
        self.schedule_geo_step.setValue(480)
        self.schedule_geo_step.setSuffix(" px")
        self.schedule_geo_step.setToolTip(
            "주변 구역을 나눌 때 구역 사이 거리(지도 화면 픽셀 기준)입니다. 기본값을 권장합니다."
        )
        geo_layout.addWidget(self.schedule_geo_step, 3, 1)
        geo_layout.addWidget(_label("구역마다 쉬는 시간"), 3, 2)
        self.schedule_geo_dwell = QSpinBox()
        self.schedule_geo_dwell.setRange(100, 5000)
        self.schedule_geo_dwell.setSingleStep(100)
        self.schedule_geo_dwell.setValue(600)
        self.schedule_geo_dwell.setSuffix(" ms")
        self.schedule_geo_dwell.setToolTip(
            "한 구역의 단지 목록을 받은 뒤 다음 구역으로 넘어가기 전에 쉬는 시간입니다.\n너무 짧으면 네이버가 잠시 접속을 막을 수 있습니다. (1000ms = 1초)"
        )
        geo_layout.addWidget(self.schedule_geo_dwell, 3, 3)

        geo_layout.addWidget(_label("주택 종류"), 4, 0)
        asset_row = QHBoxLayout()
        self.schedule_geo_asset_apt = QCheckBox("아파트")
        self.schedule_geo_asset_vl = QCheckBox("빌라·연립")
        self.schedule_geo_asset_apt.setChecked(True)
        self.schedule_geo_asset_vl.setChecked(True)
        asset_row.addWidget(self.schedule_geo_asset_apt)
        asset_row.addWidget(self.schedule_geo_asset_vl)
        asset_row.addStretch()
        geo_layout.addLayout(asset_row, 4, 1, 1, 3)
        form.addWidget(self.schedule_geo_widget, 4, 0, 1, 3)

        form.addWidget(_label("수집 조건"), 5, 0)
        self.schedule_filter_policy_combo = QComboBox()
        self.schedule_filter_policy_combo.addItem(
            "수동 화면 조건 그대로 사용 (기존 방식)", "manual"
        )
        self.schedule_filter_policy_combo.addItem("예약 전용 조건 사용", "explicit")
        self.schedule_filter_policy_combo.setMinimumWidth(240)
        self.schedule_filter_policy_combo.setToolTip(
            "기존 방식: 실행할 때 수동 화면의 거래·필터를 그대로 씁니다.\n"
            "예약 전용: 여기에 저장한 거래·필터로 밤에도 같은 조건으로 수집합니다."
        )
        form.addWidget(self.schedule_filter_policy_combo, 5, 1)

        self.schedule_explicit_panel = QWidget()
        explicit_layout = QVBoxLayout(self.schedule_explicit_panel)
        explicit_layout.setContentsMargins(label_width + _SM, 0, 0, 0)
        explicit_layout.setSpacing(_XS)
        trade_row = QHBoxLayout()
        trade_row.setSpacing(_SM)
        self.schedule_trade_trade = QCheckBox("매매")
        self.schedule_trade_jeonse = QCheckBox("전세")
        self.schedule_trade_monthly = QCheckBox("월세")
        self.schedule_trade_trade.setChecked(True)
        self.schedule_trade_jeonse.setChecked(True)
        trade_row.addWidget(self.schedule_trade_trade)
        trade_row.addWidget(self.schedule_trade_jeonse)
        trade_row.addWidget(self.schedule_trade_monthly)
        trade_row.addStretch()
        explicit_layout.addLayout(trade_row)
        self.btn_schedule_conditions_copy = QPushButton(
            "수동 화면의 조건 가져오기"
        )
        self.btn_schedule_conditions_copy.setObjectName("secondaryBtn")
        self.btn_schedule_conditions_copy.setToolTip(
            "지금 모드(묶음/지도)의 수동 화면에 정해 둔 거래·필터를 예약 조건으로 복사합니다."
        )
        self.btn_schedule_conditions_copy.clicked.connect(
            self._copy_manual_conditions_to_schedule
        )
        explicit_layout.addWidget(
            self.btn_schedule_conditions_copy, 0, Qt.AlignmentFlag.AlignLeft
        )
        form.addWidget(self.schedule_explicit_panel, 6, 0, 1, 3)

        self.schedule_conditions_summary = QLabel("")
        self.schedule_conditions_summary.setObjectName("hintLabel")
        self.schedule_conditions_summary.setWordWrap(True)
        form.addWidget(self.schedule_conditions_summary, 7, 0, 1, 3)

        self.schedule_legacy_notice = QLabel(
            "기존 예약은 실행할 때 수동 화면의 거래·필터 값을 그대로 씁니다. "
            "수동 조건을 바꾸면 밤 수집 결과도 바뀝니다. 같은 조건을 고정하려면 "
            "「예약 전용 조건」을 고르세요."
        )
        self.schedule_legacy_notice.setObjectName("hintLabel")
        self.schedule_legacy_notice.setWordWrap(True)
        form.addWidget(self.schedule_legacy_notice, 8, 0, 1, 3)

        layout.addWidget(sg)

        self.schedule_empty_label = QLabel(
            "아직 단지 묶음이 없어 예약할 수 없습니다.\n"
            "왼쪽 메뉴 「단지 묶음」에서 자주 보는 단지를 먼저 묶어 주세요."
        )
        self.schedule_empty_label.setObjectName("listPlaceholder")
        self.schedule_empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.schedule_empty_label.hide()
        layout.addWidget(self.schedule_empty_label)
        self.schedule_skip_label = QLabel("")
        self.schedule_skip_label.setObjectName("hintLabel")
        self.schedule_skip_label.setWordWrap(True)
        self.schedule_skip_label.hide()
        layout.addWidget(self.schedule_skip_label)
        layout.addStretch()
        prepare_page(self.schedule_tab, ROUTE_SCHEDULE)
        self.tabs.addTab(self.schedule_tab, TAB_SCHEDULE)

        self.check_schedule.toggled.connect(self._save_schedule_config)
        self.time_edit.timeChanged.connect(self._save_schedule_config)
        self.schedule_mode_combo.currentIndexChanged.connect(
            self._on_schedule_mode_changed
        )
        self.schedule_group_combo.currentIndexChanged.connect(
            self._save_schedule_config
        )
        self.schedule_geo_lat.valueChanged.connect(self._save_schedule_config)
        self.schedule_geo_lon.valueChanged.connect(self._save_schedule_config)
        self.schedule_geo_zoom.valueChanged.connect(self._save_schedule_config)
        self.schedule_geo_rings.valueChanged.connect(self._save_schedule_config)
        self.schedule_geo_step.valueChanged.connect(self._save_schedule_config)
        self.schedule_geo_dwell.valueChanged.connect(self._save_schedule_config)
        self.schedule_geo_asset_apt.toggled.connect(self._save_schedule_config)
        self.schedule_geo_asset_vl.toggled.connect(self._save_schedule_config)
        self.schedule_filter_policy_combo.currentIndexChanged.connect(
            self._on_schedule_policy_changed
        )
        self.schedule_trade_trade.toggled.connect(self._save_schedule_config)
        self.schedule_trade_jeonse.toggled.connect(self._save_schedule_config)
        self.schedule_trade_monthly.toggled.connect(self._save_schedule_config)

    def _copy_geo_tab_to_schedule(self: Any):
        """「지도로 찾기」에서 정한 위치·범위를 예약 설정으로 한 번에 옮긴다."""
        geo_tab = getattr(self, "geo_tab", None)
        if geo_tab is None:
            return
        previous_hydrating = bool(getattr(self, "_schedule_hydrating", False))
        self._schedule_hydrating = True
        try:
            self.schedule_geo_lat.setValue(float(geo_tab.spin_lat.value()))
            self.schedule_geo_lon.setValue(float(geo_tab.spin_lon.value()))
            self.schedule_geo_zoom.setValue(int(geo_tab.spin_zoom.value()))
            self.schedule_geo_rings.setValue(int(geo_tab.spin_rings.value()))
            self.schedule_geo_step.setValue(int(geo_tab.spin_step.value()))
            self.schedule_geo_dwell.setValue(int(geo_tab.spin_dwell.value()))
            apt = bool(geo_tab.check_asset_apt.isChecked())
            vl = bool(geo_tab.check_asset_vl.isChecked())
            if apt or vl:
                self.schedule_geo_asset_apt.setChecked(apt)
                self.schedule_geo_asset_vl.setChecked(vl)
        finally:
            self._schedule_hydrating = previous_hydrating
        self._save_schedule_config()
        place = str(getattr(geo_tab, "_geo_place_name", "") or "").strip()
        self.show_toast(
            f"'{place}' 위치를 예약 설정으로 가져왔습니다."
            if place
            else "지도 위치를 예약 설정으로 가져왔습니다.",
            toast_type="success",
        )

    def _setup_history_tab(self: Any):
        from PySide6.QtWidgets import QTabWidget

        from src.ui.fluent.design_tokens import SPACE_SM as _SM
        from src.ui.widgets.components import (
            EmptyStateWidget,
            build_page_header,
            configure_data_table,
            install_token_labels,
        )
        from src.utils.ui_labels import (
            asset_label,
            crawl_mode_label,
            history_status_label,
        )

        self.history_tab = QWidget()
        layout = QVBoxLayout(self.history_tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(_SM)

        bl = QHBoxLayout()
        bl.addWidget(
            build_page_header(
                "수집 기록",
                "언제 어떤 단지를 수집했고 매물이 몇 건이었는지, 실행마다 어떻게 끝났는지 보여 줍니다.",
            ),
            1,
        )
        btn_rf = QPushButton("새로고침")
        btn_rf.setObjectName("secondaryBtn")
        btn_rf.setToolTip("수집 기록을 다시 불러옵니다. (F5)")
        btn_rf.clicked.connect(self._load_history)
        bl.addWidget(btn_rf, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(bl)

        self.history_views = QTabWidget()
        by_complex = QWidget()
        complex_layout = QVBoxLayout(by_complex)
        complex_layout.setContentsMargins(0, _SM, 0, 0)
        by_run = QWidget()
        run_layout = QVBoxLayout(by_run)
        run_layout.setContentsMargins(0, _SM, 0, 0)
        self.history_views.addTab(by_complex, "단지별 기록")
        self.history_views.addTab(by_run, "실행별 기록")
        layout.addWidget(self.history_views, 1)

        self.history_table = QTableWidget()
        self.history_table.setAccessibleName("단지별 수집 기록")
        self.history_table.setColumnCount(9)
        self.history_table.setHorizontalHeaderLabels(
            [
                "단지 이름",
                "단지 번호",
                "종류",
                "엔진",
                "수집 방식",
                "결과",
                "거래 종류",
                "매물 수",
                "수집 시각",
            ]
        )
        configure_data_table(
            self.history_table,
            widths={1: 90, 2: 90, 4: 100, 5: 100, 6: 130, 7: 80, 8: 140},
            stretch=0,
            numeric=(7,),
        )
        self.history_table.setAlternatingRowColors(True)
        self.history_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.history_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        # 내부 값(APT, complex, success …)은 그대로 두고 화면에만 쉬운 말로 보여 준다.
        install_token_labels(self.history_table, 2, asset_label)
        install_token_labels(self.history_table, 4, crawl_mode_label)
        install_token_labels(self.history_table, 5, history_status_label)
        self.history_table.setColumnHidden(3, True)  # 엔진은 문제 진단용이라 숨긴다
        self.history_table.setToolTip("두 번 누르면 그 단지의 「시세 흐름」을 엽니다.")
        self.history_table.cellDoubleClicked.connect(self._open_stats_from_history_row)
        complex_layout.addWidget(self.history_table, 1)

        self.run_history_table = QTableWidget()
        self.run_history_table.setAccessibleName("실행별 수집 기록")
        self.run_history_table.setColumnCount(8)
        self.run_history_table.setHorizontalHeaderLabels(
            [
                "시작",
                "출처",
                "방식",
                "상태",
                "대상",
                "매물 수",
                "가격 통계",
                "사유",
            ]
        )
        configure_data_table(
            self.run_history_table,
            widths={0: 140, 1: 64, 2: 64, 3: 100, 4: 220, 5: 80, 6: 80},
            stretch=7,
            numeric=(5,),
        )
        self.run_history_table.setAlternatingRowColors(True)
        self.run_history_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.run_history_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.run_history_table.setToolTip(
            "「종료 미확인」은 앱이 끝나기 전 실행이 끝나지 않은 기록입니다. "
            "행을 두 번 누르면 연결된 수집 기록 건수를 보여 줍니다."
        )
        self.run_history_table.cellDoubleClicked.connect(self._open_run_history_detail)
        run_layout.addWidget(self.run_history_table, 1)
        self.run_history_empty_label = EmptyStateWidget(
            icon="HISTORY",
            title="아직 실행 기록이 없습니다",
            description="수동 수집이나 예약 수집을 한 번 실행할 때마다 한 줄씩 쌓입니다.",
        )
        run_layout.addWidget(self.run_history_empty_label, 1)
        self.run_history_table.hide()

        self.history_empty_label = EmptyStateWidget(
            icon="HISTORY",
            title="아직 수집 기록이 없습니다",
            description="「매물 수집」이나 「지도로 찾기」에서 수집하면 여기에 기록이 쌓입니다.",
        )
        complex_layout.addWidget(self.history_empty_label, 1)
        self.history_empty_label.hide()
        history_model = self.history_table.model()
        if history_model is not None:
            history_model.rowsInserted.connect(
                lambda *_: self._update_history_empty_state()
            )
            history_model.rowsRemoved.connect(
                lambda *_: self._update_history_empty_state()
            )
            history_model.modelReset.connect(
                lambda *_: self._update_history_empty_state()
            )
        self._update_history_empty_state()

        prepare_page(self.history_tab, ROUTE_HISTORY)
        self.tabs.addTab(self.history_tab, TAB_HISTORY)

    def _update_history_empty_state(self: Any):
        table = getattr(self, "history_table", None)
        empty = getattr(self, "history_empty_label", None)
        if table is None or empty is None:
            return
        has_rows = int(table.rowCount() or 0) > 0
        empty.setVisible(not has_rows)
        table.setVisible(has_rows)

    def _setup_stats_tab(self: Any):
        from src.core.services.price_trend import PERIOD_OPTIONS
        from src.ui.fluent.design_tokens import SPACE_SM as _SM
        from src.ui.fluent.design_tokens import SPACE_XS as _XS
        from src.ui.widgets.components import (
            EmptyStateWidget,
            build_page_header,
            configure_data_table,
        )
        from src.ui.widgets.trend_summary import TrendSummaryStrip

        self.stats_tab = QWidget()
        layout = QVBoxLayout(self.stats_tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(_SM)

        header_row = QHBoxLayout()
        header_row.addWidget(
            build_page_header(
                TAB_STATS,
                "같은 단지를 여러 날 수집할수록 쌓이는 기록으로 평균·최저·최고 가격이 어떻게 움직였는지 봅니다.",
            ),
            1,
        )
        btn_load = QPushButton("새로고침")
        btn_load.setObjectName("secondaryBtn")
        btn_load.setToolTip(
            "단지 목록과 가격 기록을 다시 불러옵니다. 조건을 바꾸면 자동으로 다시 그립니다."
        )
        btn_load.clicked.connect(lambda *_: self._reload_stats_page())
        header_row.addWidget(btn_load, 0, Qt.AlignmentFlag.AlignBottom)
        self.btn_stats_reload = btn_load
        layout.addLayout(header_row)

        def _label(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setObjectName("fieldLabel")
            return lbl

        self.stats_filter_bar = QWidget()
        fl = QHBoxLayout(self.stats_filter_bar)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(_XS)
        fl.addWidget(_label("단지"))
        self.stats_complex_combo = QComboBox()
        self.stats_complex_combo.setMinimumWidth(240)
        self.stats_complex_combo.setToolTip("시세 흐름을 볼 단지를 고릅니다.")
        fl.addWidget(self.stats_complex_combo, 1)
        fl.addSpacing(_XS)
        fl.addWidget(_label("거래 종류"))
        self.stats_type_combo = QComboBox()
        self.stats_type_combo.addItems(["전체", "매매", "전세", "월세"])
        # 매매·전세·월세는 가격 기준이 달라 한 그래프에 겹치지 않으므로 하나를 기본으로 고른다.
        self.stats_type_combo.setCurrentText("매매")
        self.stats_type_combo.setToolTip(
            "단지를 바꿨을 때 고른 거래 종류의 기록이 없으면 기록이 있는 종류로 바꿔 보여 줍니다."
        )
        fl.addWidget(self.stats_type_combo)
        self.stats_metric_label = _label("기준")
        fl.addWidget(self.stats_metric_label)
        self.stats_metric_combo = QComboBox()
        self.stats_metric_combo.addItem("월세 금액", "rent")
        self.stats_metric_combo.addItem("보증금", "deposit")
        self.stats_metric_combo.setToolTip(
            "월세는 매달 내는 금액과 보증금 중 무엇을 기준으로 볼지 고릅니다."
        )
        fl.addWidget(self.stats_metric_combo)
        fl.addSpacing(_XS)
        fl.addWidget(_label("면적"))
        self.stats_pyeong_combo = QComboBox()
        self.stats_pyeong_combo.addItem("전체")
        self.stats_pyeong_combo.setToolTip(
            "면적을 하나 고르면 변화 요약과 최저~최고 범위가 함께 나타납니다."
        )
        fl.addWidget(self.stats_pyeong_combo)
        fl.addSpacing(_XS)
        fl.addWidget(_label("기간"))
        self.stats_period_combo = QComboBox()
        for period_label, days in PERIOD_OPTIONS:
            self.stats_period_combo.addItem(period_label, days)
        self.stats_period_combo.setToolTip("변화 요약과 그래프를 계산할 기간입니다.")
        fl.addWidget(self.stats_period_combo)
        layout.addWidget(self.stats_filter_bar)

        self.stats_compare_bar = QWidget()
        cmp_row = QHBoxLayout(self.stats_compare_bar)
        cmp_row.setContentsMargins(0, 0, 0, 0)
        cmp_row.setSpacing(_XS)
        self.btn_stats_compare = QPushButton("다른 단지와 비교…")
        self.btn_stats_compare.setObjectName("secondaryBtn")
        self.btn_stats_compare.setToolTip(
            "다른 단지를 골라 같은 거래 종류의 평당 평균가 흐름을 한 그래프에 겹쳐 봅니다.\n"
            "면적이 달라도 비교할 수 있도록 평당가(만원/평)로 맞춥니다."
        )
        self.btn_stats_compare.clicked.connect(lambda *_: self._choose_stats_compare())
        cmp_row.addWidget(self.btn_stats_compare)
        self.stats_compare_label = QLabel("")
        self.stats_compare_label.setObjectName("hintLabel")
        self.stats_compare_label.hide()
        cmp_row.addWidget(self.stats_compare_label, 1)
        self.btn_stats_compare_clear = QPushButton("비교 끄기")
        self.btn_stats_compare_clear.setObjectName("secondaryBtn")
        self.btn_stats_compare_clear.setToolTip(
            "비교를 끄고 고른 단지 하나의 흐름만 봅니다."
        )
        self.btn_stats_compare_clear.clicked.connect(
            lambda *_: self._clear_stats_compare()
        )
        self.btn_stats_compare_clear.hide()
        cmp_row.addWidget(self.btn_stats_compare_clear)
        cmp_row.addStretch(0)
        self._stats_compare_keys = []
        layout.addWidget(self.stats_compare_bar)
        self.stats_metric_label.hide()
        self.stats_metric_combo.hide()

        self.stats_type_combo.currentIndexChanged.connect(self._on_stats_type_changed)
        self.stats_metric_combo.currentIndexChanged.connect(self._on_stats_type_changed)
        self.stats_pyeong_combo.currentIndexChanged.connect(
            lambda *_: self._load_stats()
        )
        self.stats_period_combo.currentIndexChanged.connect(
            lambda *_: self._load_stats()
        )

        self.stats_summary = TrendSummaryStrip(
            theme=str(getattr(self, "current_theme", "dark") or "dark")
        )
        self.stats_summary.clear("단지를 고르면 최근 평균과 변화가 여기에 나타납니다.")
        layout.addWidget(self.stats_summary)

        self.stats_table = QTableWidget()
        self.stats_table.setAccessibleName("시세 기록")
        self.stats_table.setColumnCount(8)
        self.stats_table.setHorizontalHeaderLabels(
            [
                "날짜",
                "거래 종류",
                "평형",
                "최저가",
                "최고가",
                "평균가",
                "매물 수",
                "직전 대비",
            ]
        )
        configure_data_table(
            self.stats_table,
            widths={0: 104, 1: 80, 2: 80, 3: 124, 4: 124, 5: 124, 6: 80},
            stretch=7,
            numeric=(2, 3, 4, 5, 6),
            signed=(7,),
        )
        self.stats_table.setMinimumHeight(110)
        self.stats_table.setAlternatingRowColors(True)
        self.stats_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.stats_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.stats_table.setSortingEnabled(True)

        # 그래프가 핵심이므로 위에, 날짜별 상세 표는 아래에 둔다.
        self.stats_splitter = QSplitter(Qt.Orientation.Vertical)
        self.chart_widget = None
        self.chart_placeholder = QLabel(
            "단지를 고르면 시세 흐름 그래프가 여기에 나타납니다.\n"
            "같은 단지를 여러 날 수집할수록 흐름이 또렷해집니다."
        )
        self.chart_placeholder.setObjectName("listPlaceholder")
        self.chart_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stats_splitter.addWidget(self.chart_placeholder)
        self.stats_splitter.addWidget(self.stats_table)
        self.stats_splitter.setSizes([340, 240])
        layout.addWidget(self.stats_splitter, 1)

        self.stats_empty_state = EmptyStateWidget(
            icon="MARKET",
            title="아직 쌓인 가격 기록이 없습니다",
            description=(
                "「매물 수집」이나 「지도로 찾기」로 단지를 수집하면 날짜별 가격이 기록됩니다.\n"
                "같은 단지를 며칠에 걸쳐 수집하거나 「예약 수집」을 켜 두면 시세 흐름을 볼 수 있습니다."
            ),
        )
        self.stats_empty_state.hide()
        layout.addWidget(self.stats_empty_state, 1)
        prepare_page(self.stats_tab, ROUTE_STATS)
        self.tabs.addTab(self.stats_tab, TAB_STATS)

    def _setup_dashboard_tab(self: Any):
        self.dashboard_tab = QWidget()
        self.dashboard_layout = QVBoxLayout(self.dashboard_tab)
        self.dashboard_layout.setContentsMargins(0, 0, 0, 0)
        self.dashboard_widget = None
        self.dashboard_placeholder = QLabel("요약 화면을 준비하고 있습니다…")
        self.dashboard_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.dashboard_placeholder.setObjectName("hintLabel")
        self.dashboard_layout.addWidget(self.dashboard_placeholder)
        prepare_page(self.dashboard_tab, ROUTE_DASHBOARD)
        self.tabs.addTab(self.dashboard_tab, TAB_DASHBOARD)

    def _setup_favorites_tab(self: Any):
        self.favorites_tab = prepare_page(self._ensure_favorites_tab(), ROUTE_FAVORITES)
        self.tabs.addTab(self.favorites_tab, TAB_FAVORITES)

    def _setup_guide_tab(self: Any):
        from src.ui.guide_content import build_guide_html

        tab = QWidget()
        self.guide_tab = tab
        from src.ui.fluent.design_tokens import SPACE_SM as _SM
        from src.ui.widgets.components import build_page_header

        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(_SM)
        layout.addWidget(
            build_page_header(
                "가이드", "처음 쓰는 분을 위한 사용 방법과 화면 안내입니다."
            )
        )
        browser = QTextBrowser()
        browser.setObjectName("guideBrowser")
        browser.setFrameShape(QFrame.Shape.NoFrame)
        guide_doc = browser.document()
        if guide_doc is not None:
            guide_doc.setDocumentMargin(0)
        browser.setOpenExternalLinks(True)
        self.guide_browser = browser
        theme = str(getattr(self, "current_theme", "dark") or "dark")
        browser.setHtml(build_guide_html(theme))
        layout.addWidget(browser)
        prepare_page(tab, ROUTE_GUIDE)
        self.tabs.addTab(tab, TAB_GUIDE)

    def _refresh_guide_theme(self: Any, theme: str | None = None):
        """Re-render guide HTML for dark/light so text stays readable."""
        browser = getattr(self, "guide_browser", None)
        if browser is None:
            return
        try:
            from src.ui.guide_content import build_guide_html

            theme_name = str(theme or getattr(self, "current_theme", "dark") or "dark")
            browser.setHtml(build_guide_html(theme_name))
        except Exception:
            pass

    def _ensure_chart_widget(self: Any):
        if self.chart_widget is not None:
            return
        from src.ui.widgets.chart import ChartWidget

        self.chart_widget = ChartWidget(
            theme=str(getattr(self, "current_theme", "dark") or "dark")
        )
        idx = self.stats_splitter.indexOf(self.chart_placeholder)
        if idx >= 0:
            self.stats_splitter.insertWidget(idx, self.chart_widget)
        else:
            self.stats_splitter.addWidget(self.chart_widget)
        self.chart_placeholder.hide()
        self.chart_placeholder.deleteLater()
        self.chart_widget.setMinimumHeight(200)
        self.stats_splitter.setChildrenCollapsible(False)
        # 끼워 넣은 그래프가 최소 높이로 눌리지 않게 처음 비율을 다시 준다.
        self.stats_splitter.setStretchFactor(0, 3)
        self.stats_splitter.setStretchFactor(1, 2)
        self.stats_splitter.setSizes([360, 0, 240])

    def _ensure_dashboard_widget(self: Any):
        if self.dashboard_widget is not None:
            return
        from src.ui.widgets.dashboard import DashboardWidget

        self.dashboard_widget = DashboardWidget(self.db, theme=self.current_theme)
        if hasattr(self.dashboard_widget, "warning_signal"):
            self.dashboard_widget.warning_signal.connect(self._on_dashboard_warning)
        if hasattr(self.dashboard_widget, "complex_activated"):
            self.dashboard_widget.complex_activated.connect(self._open_stats_for_complex)
        placeholder = getattr(self, "dashboard_placeholder", None)
        if placeholder is not None:
            placeholder.hide()
            placeholder.deleteLater()
            self.dashboard_placeholder = None
        self.dashboard_layout.addWidget(self.dashboard_widget)
        if self.collected_data:
            self.dashboard_widget.set_data(self.collected_data)

    def _refresh_tab(self: Any, index=None):
        force = index is None
        if index is None:
            index = self.tabs.currentIndex()
        # ISSUE-018: currentChanged 연발 시 동기 DB 조회를 때리지 않도록
        # 0.5s 디바운스. 명시적 새로고침(force)은 항상 통과.
        if not force:
            try:
                _last_map = getattr(self, "_last_tab_refresh_at", None)
                if not isinstance(_last_map, dict):
                    _last_map = {}
                    self._last_tab_refresh_at = _last_map
                _now = time.monotonic()
                if _now - float(_last_map.get(index, 0.0)) < 0.5:
                    return
                _last_map[index] = _now
            except Exception:
                pass
        if index == self.TAB_GEO:
            return
        if index == self.TAB_DB:
            self.db_tab.load_data()
        elif index == self.TAB_GROUP:
            try:
                self._ensure_group_tab().load_groups()
            except Exception as e:
                ui_logger.exception(f"그룹 탭 로드 실패: {e}")
                self.status_bar.showMessage("단지 묶음을 불러오지 못했습니다.")
        elif index == self.TAB_HISTORY:
            if not force and self._noncritical_loaded.get("history", False):
                return
            self._load_history()
            self._mark_noncritical_loaded("history")
        elif index == self.TAB_STATS:
            if not force and self._noncritical_loaded.get("stats", False):
                return
            try:
                self._reload_stats_page()
                self._mark_noncritical_loaded("stats")
            except Exception as e:
                ui_logger.exception(f"통계 탭 로드 실패: {e}")
                self.status_bar.showMessage("시세 흐름을 불러오지 못했습니다.")
        elif index == self.TAB_DASHBOARD:
            if not force and self._noncritical_loaded.get("dashboard", False):
                return
            self._ensure_dashboard_widget()
            if self.dashboard_widget is not None:
                self.dashboard_widget.set_data(self.collected_data)
                self._mark_noncritical_loaded("dashboard")
        elif index == self.TAB_FAVORITES:
            if not force and self._noncritical_loaded.get("favorites", False):
                return
            self.favorites_tab.refresh()
            self._mark_noncritical_loaded("favorites")
