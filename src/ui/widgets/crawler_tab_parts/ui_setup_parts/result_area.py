from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from src.ui.widgets.crawler_tab import *  # noqa: F403


FavoriteKey = tuple[str, str, str]
FavoriteKeyProvider = Callable[[], set[FavoriteKey]]
CompactRowKey = tuple[str, str, str, str, str, float, str]
RowPayload = dict[str, Any]
ResultRow = dict[str, Any]


class CrawlerTabResultAreaSetupMixin:
    if TYPE_CHECKING:

        def __getattr__(self: Any, name: str) -> Any: ...

    def _open_card_article(self: Any, data) -> None:
        """SEC-001: 카드 클릭으로 매물 페이지를 연다(빈 URL이면 열지 않음)."""
        payload = dict(data or {})
        url = get_article_url(
            payload.get("단지ID"), payload.get("매물ID"), payload.get("자산유형", "APT")
        )
        if url:
            webbrowser.open(url)

    #: 메뉴에 보이는 쉬운 이름 → combo_sort 내부 기준 문자열
    SORT_MENU_LABELS = (
        ("가격 낮은 순", "가격 ↑"),
        ("가격 높은 순", "가격 ↓"),
        ("면적 좁은 순", "면적 ↑"),
        ("면적 넓은 순", "면적 ↓"),
        ("단지 이름순", "단지명 ↑"),
        ("단지 이름 역순", "단지명 ↓"),
        ("거래 종류순", "거래유형 ↑"),
        ("거래 종류 역순", "거래유형 ↓"),
        ("평당가 낮은 순", "평당가 ↑"),
        ("평당가 높은 순", "평당가 ↓"),
        ("새로 나온 매물 먼저", "신규 ↓"),
    )

    def _setup_result_area(self: Any, layout):
        # ── 결과 툴바 ──
        toolbar_widget = QWidget()
        toolbar_widget.setObjectName("resultToolbar")
        search_sort = QHBoxLayout(toolbar_widget)
        search_sort.setContentsMargins(8, 8, 8, 8)
        search_sort.setSpacing(8)

        self.result_search = SearchBar("결과에서 찾기 (단지 이름, 가격, 층 등)")
        self.result_search.search_changed.connect(self._on_search_text_changed)
        search_sort.addWidget(self.result_search, 3)

        self.view_mode = settings.get("view_mode", "table")
        # Label shows the mode you can switch *to*.
        self.btn_view_mode = QPushButton(
            "카드로 보기" if self.view_mode != "card" else "표로 보기"
        )
        self.btn_view_mode.setObjectName("secondaryBtn")
        self.btn_view_mode.setToolTip("결과를 표 또는 카드 모양으로 바꿔 봅니다.")
        self.btn_view_mode.setCheckable(True)
        self.btn_view_mode.setChecked(self.view_mode == "card")
        self.btn_view_mode.clicked.connect(self._toggle_view_mode)
        search_sort.addWidget(self.btn_view_mode)

        # Secondary actions live in one menu to keep the toolbar slim.
        self.btn_result_more = QPushButton("정렬·필터")
        self.btn_result_more.setIcon(FIF.FILTER.qicon())
        self.btn_result_more.setToolTip(
            "정렬, 상세 필터, 같은 매물 묶기, 표에 보일 항목을 바꿉니다."
        )
        self.btn_result_more.setObjectName("secondaryBtn")
        search_sort.addWidget(self.btn_result_more)

        self.check_compact_duplicates = QCheckBox("묶기")
        self.check_compact_duplicates.setChecked(self._compact_duplicates)
        self.check_compact_duplicates.setToolTip(
            "여러 중개소가 올린 같은 매물을 한 줄로 묶어 보여 줍니다."
        )
        self.check_compact_duplicates.toggled.connect(self._toggle_compact_duplicates)

        self.btn_advanced_filter = QPushButton("상세 필터")
        self.btn_advanced_filter.setToolTip(
            "가격·면적·층·키워드 등 조건으로 결과를 좁혀 봅니다."
        )
        self.btn_advanced_filter.clicked.connect(self.open_advanced_filter_dialog)

        self.btn_clear_advanced_filter = QPushButton("필터 해제")
        self.btn_clear_advanced_filter.setToolTip("적용한 상세 필터를 모두 풉니다.")
        self.btn_clear_advanced_filter.clicked.connect(self.clear_advanced_filters)
        self.btn_clear_advanced_filter.setEnabled(False)

        self.lbl_advanced_filter = QLabel("")
        self.lbl_advanced_filter.setObjectName("fieldLabel")

        self.combo_sort = QComboBox()
        self.combo_sort.addItems(
            [criterion for _label, criterion in self.SORT_MENU_LABELS]
        )
        self.combo_sort.setToolTip("결과 정렬 기준을 선택합니다.")
        self.combo_sort.currentTextChanged.connect(self._sort_results)

        from src.utils.ui_labels import BTN_EXTRA_COLUMNS

        self.btn_columns = QPushButton(BTN_EXTRA_COLUMNS)
        self.btn_columns.setToolTip("표에 더 보여 줄 항목을 고릅니다.")
        self.btn_columns.clicked.connect(self._open_extra_columns_menu)

        more_menu = QMenu(self.btn_result_more)
        sort_menu = more_menu.addMenu("정렬")
        # 지금 어떤 순서로 보고 있는지 메뉴에 체크로 표시한다.
        self._sort_menu_actions = {}
        if sort_menu is not None:
            for label, criterion in self.SORT_MENU_LABELS:
                act = sort_menu.addAction(label)
                if act is not None:
                    act.setCheckable(True)
                    act.triggered.connect(
                        lambda _=False, t=criterion: self.combo_sort.setCurrentText(t)
                    )
                    self._sort_menu_actions[criterion] = act
            sort_menu.aboutToShow.connect(self._sync_sort_menu_checks)
        self.combo_sort.currentTextChanged.connect(self._sync_sort_menu_checks)
        self._sync_sort_menu_checks()

        more_menu.addAction("상세 필터…", self.open_advanced_filter_dialog)
        self._clear_filter_menu_action = more_menu.addAction(
            "상세 필터 풀기", self.clear_advanced_filters
        )
        if self._clear_filter_menu_action is not None:
            self._clear_filter_menu_action.setEnabled(False)
        more_menu.addSeparator()
        compact_action = more_menu.addAction("같은 매물 묶어 보기")
        if compact_action is not None:
            compact_action.setCheckable(True)
            compact_action.setChecked(self.check_compact_duplicates.isChecked())
            compact_action.toggled.connect(self.check_compact_duplicates.setChecked)
            self.check_compact_duplicates.toggled.connect(compact_action.setChecked)
        more_menu.addAction("표에 보일 항목…", self._open_extra_columns_menu)
        # Kept as an attribute for the badge updater; no separate status row in the menu.
        self._result_more_filter_status_action = None
        self.btn_result_more.setMenu(more_menu)

        # Keep legacy widgets in layout but hidden (signal/slot compatibility).
        for w in (
            self.check_compact_duplicates,
            self.btn_advanced_filter,
            self.btn_clear_advanced_filter,
            self.combo_sort,
            self.btn_columns,
        ):
            w.setVisible(False)
            search_sort.addWidget(w)

        layout.addWidget(toolbar_widget)

        # 상세 필터가 켜져 있으면 결과 위에 한 줄로 알려 준다.
        self.filter_notice = QWidget()
        notice_layout = QHBoxLayout(self.filter_notice)
        notice_layout.setContentsMargins(4, 0, 4, 0)
        notice_layout.setSpacing(8)
        notice_layout.addWidget(self.lbl_advanced_filter)
        notice_layout.addStretch()
        self.btn_filter_notice_clear = QPushButton("필터 풀기")
        self.btn_filter_notice_clear.setObjectName("secondaryBtn")
        self.btn_filter_notice_clear.clicked.connect(self.clear_advanced_filters)
        notice_layout.addWidget(self.btn_filter_notice_clear)
        self.filter_notice.setVisible(False)
        layout.addWidget(self.filter_notice)

        # 수집이 끝나면 결과 위에 한눈에 보는 요약을 띄운다.
        self.run_summary = QFrame()
        self.run_summary.setObjectName("runSummary")
        self.run_summary.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        summary_layout = QHBoxLayout(self.run_summary)
        summary_layout.setContentsMargins(12, 8, 8, 8)
        summary_layout.setSpacing(8)
        summary_text = QVBoxLayout()
        summary_text.setSpacing(2)
        self.lbl_run_summary = QLabel("")
        self.lbl_run_summary.setObjectName("runSummaryTitle")
        self.lbl_run_summary.setWordWrap(True)
        self.lbl_run_summary_notes = QLabel("")
        self.lbl_run_summary_notes.setObjectName("hintLabel")
        self.lbl_run_summary_notes.setWordWrap(True)
        summary_text.addWidget(self.lbl_run_summary)
        summary_text.addWidget(self.lbl_run_summary_notes)
        summary_layout.addLayout(summary_text, 1)
        btn_summary_close = QPushButton("닫기")
        btn_summary_close.setObjectName("secondaryBtn")
        btn_summary_close.clicked.connect(self._hide_run_summary)
        summary_layout.addWidget(btn_summary_close, 0, Qt.AlignmentFlag.AlignTop)
        self.run_summary.setVisible(False)
        layout.addWidget(self.run_summary)

        # Result Tabs
        result_tabs = QTabWidget()
        self.result_tabs = result_tabs
        result_tab = QWidget()
        rl = QVBoxLayout(result_tab)
        rl.setContentsMargins(0, 4, 0, 0)

        # Table View
        self.result_table = QTableWidget()
        self.result_table.setAccessibleName("수집 결과")
        self.result_table.setColumnCount(int(getattr(self, "RESULT_COLUMN_COUNT", 31)))
        self.result_table.setHorizontalHeaderLabels(
            [
                "단지 이름",
                "거래 종류",
                "가격",
                "면적",
                "평당가",
                "층/방향",
                "특징",
                "같은 매물",
                "신규",
                "가격 변동",
                "종류",
                "기존 전세금",
                "갭 금액",
                "갭 비율",
                "수집 시각",
                "링크",
                "URL",
                "가격(숫자)",
                "확인일",
                "동",
                "타입명",
                "동일주소",
                "정보제공",
                "중개소",
                "전화",
                "동일주소 최고가",
                "동일주소 최저가",
                "확인 유형",
                "상세 주소",
                "직거래",
                "★",
            ]
        )
        self._configure_result_columns()
        favorite_header = self.result_table.horizontalHeaderItem(self.COL_FAVORITE)
        if favorite_header is not None:
            favorite_header.setToolTip("별을 누르면 즐겨찾기에 담거나 뺍니다.")
        self.result_table.setColumnHidden(self.COL_URL, True)
        self.result_table.setColumnHidden(self.COL_PRICE_SORT, True)
        self.result_table.setAlternatingRowColors(True)
        self.result_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.result_table.setToolTip(
            "두 번 누르면 네이버 부동산 매물 페이지를 엽니다.\n오른쪽 클릭으로 그 단지의 시세 흐름을 볼 수 있습니다."
        )
        self.result_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.result_table.doubleClicked.connect(self._on_result_double_clicked)
        self.result_table.cellClicked.connect(self._on_result_cell_clicked)
        self.result_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.result_table.customContextMenuRequested.connect(
            self._show_result_context_menu
        )
        from src.ui.widgets.components import EmptyStateWidget, install_token_labels
        from src.utils.ui_labels import asset_label

        install_token_labels(self.result_table, self.COL_ASSET_TYPE, asset_label)
        if hasattr(self, "_apply_extra_column_visibility"):
            self._apply_extra_column_visibility()

        # Card View
        self.view_stack = QStackedWidget()
        self.view_stack.addWidget(self.result_table)

        self.card_view = CardViewWidget(is_dark=(self.current_theme == "dark"))
        if callable(self.article_open_handler):
            self.card_view.article_clicked.connect(self.article_open_handler)
        else:
            self.card_view.article_clicked.connect(self._open_card_article)
        self.view_stack.addWidget(self.card_view)

        if self.view_mode == "card":
            self.view_stack.setCurrentWidget(self.card_view)

        self.result_empty = EmptyStateWidget(
            icon="SEARCH", action_text="저장된 매물 보기"
        )
        self.result_empty.action_clicked.connect(self._load_stored_results)
        rl.addWidget(self.result_empty, 1)
        rl.addWidget(self.view_stack, 1)
        result_tabs.addTab(result_tab, "매물 결과")

        # Log Tab
        log_tab = QWidget()
        ll = QVBoxLayout(log_tab)
        ll.setContentsMargins(0, 4, 0, 0)
        # log_browser = 전체 기록(진단 줄 포함), log_summary = 사용자용 요약.
        # 평소에는 요약만 보여 주고, 「자세히 보기」를 켜면 전체 기록으로 바뀐다.
        self.log_browser = QTextBrowser()
        self.log_browser.setMinimumHeight(150)
        self.log_summary = QTextBrowser()
        self.log_summary.setMinimumHeight(150)
        self.log_summary.setPlaceholderText(
            "수집을 시작하면 진행 과정이 여기에 기록됩니다."
        )
        self.log_stack = QStackedWidget()
        self.log_stack.addWidget(self.log_summary)
        self.log_stack.addWidget(self.log_browser)
        ll.addWidget(self.log_stack, 1)
        self.check_log_details = QCheckBox("자세히 보기 (문제 진단용 기록 포함)")
        self.check_log_details.setToolTip(
            "수집이 잘 안 될 때 원인을 찾기 위한 세부 기록까지 보여 줍니다. 문의할 때 이 내용을 함께 보내 주세요."
        )
        self.check_log_details.toggled.connect(
            lambda on: self.log_stack.setCurrentWidget(
                self.log_browser if on else self.log_summary
            )
        )
        ll.addWidget(self.check_log_details)
        result_tabs.addTab(log_tab, "진행 기록")

        layout.addWidget(result_tabs, 1)

        # Progress
        self.progress_widget = ProgressWidget()
        layout.addWidget(self.progress_widget)

        result_model = self.result_table.model()
        if result_model is not None:
            result_model.rowsInserted.connect(
                lambda *_: self._update_result_empty_state()
            )
            result_model.rowsRemoved.connect(
                lambda *_: self._update_result_empty_state()
            )
            result_model.modelReset.connect(
                lambda *_: self._update_result_empty_state()
            )
        self._update_result_empty_state()

    def _configure_result_columns(self: Any):
        """가격이 잘리지 않는 열 폭과, 매물을 비교하는 순서대로의 열 배치."""
        from src.ui.widgets.components import configure_data_table

        table = self.result_table
        configure_data_table(
            table,
            widths={
                self.COL_COMPLEX: 108,
                self.COL_TRADE: 66,
                self.COL_PRICE: 146,
                self.COL_AREA: 58,
                self.COL_PYEONG_PRICE: 124,
                self.COL_FLOOR: 116,
                self.COL_FEATURE: 240,
                self.COL_DUP_COUNT: 76,
                self.COL_NEW: 40,
                self.COL_FAVORITE: 36,
                self.COL_PRICE_CHANGE: 94,
                self.COL_ASSET_TYPE: 64,
                self.COL_PREV_JEONSE: 116,
                self.COL_GAP_AMOUNT: 120,
                self.COL_GAP_RATIO: 76,
                self.COL_COLLECTED_AT: 148,
                self.COL_LINK: 56,
                self.COL_BROKER_OFFICE: 160,
                self.COL_BROKER_PHONE: 112,
                self.COL_SAME_ADDR_MAX: 124,
                self.COL_SAME_ADDR_MIN: 124,
                self.COL_DETAIL_ADDRESS: 200,
            },
            numeric=(
                self.COL_PRICE,
                self.COL_AREA,
                self.COL_PYEONG_PRICE,
                self.COL_DUP_COUNT,
                self.COL_PREV_JEONSE,
                self.COL_GAP_AMOUNT,
                self.COL_GAP_RATIO,
                self.COL_SAME_ADDR,
                self.COL_SAME_ADDR_MAX,
                self.COL_SAME_ADDR_MIN,
            ),
            signed=(self.COL_PRICE_CHANGE,),
            badge=(self.COL_NEW, self.COL_FAVORITE),
        )
        # 열 번호(내부 계약)는 그대로 두고 보이는 순서만 바꾼다.
        header = table.horizontalHeader()
        if header is None:
            return
        for visual, logical in enumerate(
            (
                self.COL_FAVORITE,
                self.COL_COMPLEX,
                self.COL_TRADE,
                self.COL_NEW,
                self.COL_PRICE,
                self.COL_PRICE_CHANGE,
                self.COL_AREA,
                self.COL_PYEONG_PRICE,
                self.COL_FLOOR,
                self.COL_FEATURE,
                self.COL_DUP_COUNT,
            )
        ):
            header.moveSection(header.visualIndex(logical), visual)

    def _on_result_cell_clicked(self: Any, _row: int, column: int):
        if column == self.COL_LINK:
            self._open_article_url()
        elif column == self.COL_FAVORITE:
            self._toggle_result_favorite(_row)

    def _toggle_result_favorite(self: Any, row: int):
        """카드의 별과 같은 경로로 즐겨찾기를 저장한다 (표시는 저장 뒤 갱신)."""
        item = self.result_table.item(row, self.COL_FAVORITE)
        key = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if item is None or not key:
            return
        asset_type, article_id, complex_id = key
        self.card_view.favorite_toggled.emit(
            article_id, complex_id, asset_type, item.text() != "★"
        )

    def _load_stored_results(self: Any):
        """DB에 저장된 최근 매물을 결과 표에 불러온다 (수집·통계 저장은 하지 않는다).

        목록에 담은 단지가 있으면 그 단지만, 없으면 전체를 보여 준다.
        사라진 매물은 빼고, 불러온 뒤 정렬·필터·저장은 수집 결과와 똑같이 동작한다.
        """
        from src.core.services.listing_summary import (
            price_change_of,
            stored_rows_to_items,
        )

        if self._is_crawl_running() or self.collected_data:
            return
        items = stored_rows_to_items(self.db.get_stored_listings())
        wanted = set()
        for row in range(self.table_list.rowCount()):
            cid_item = self.table_list.item(row, 1)
            asset_item = self.table_list.item(row, 2)
            if cid_item is not None:
                asset = asset_item.text() if asset_item is not None else "APT"
                wanted.add((asset.strip().upper() or "APT", cid_item.text().strip()))
        if wanted:
            items = [i for i in items if (i["자산유형"], i["단지ID"]) in wanted]
        if not items:
            self.status_message.emit("목록에 담은 단지에는 저장된 매물이 없습니다.")
            show_toast = getattr(self.window(), "show_toast", None)
            if callable(show_toast):
                show_toast("목록에 담은 단지에는 저장된 매물이 없습니다.")
            return
        found = len(items)
        items = items[: self.STORED_RESULT_LIMIT]
        self.collected_data = items
        # 이미 DB에 있는 매물이므로 다시 수집할 때 "저장하지 않았다"고 묻지 않는다.
        self._results_exported = True
        self._rebuild_result_views_from_collected_data()
        self._sort_results(self.combo_sort.currentText())
        trades = [str(i["거래유형"]) for i in items]
        changes = [price_change_of(i) for i in items]
        self.summary_card.update_stats(
            len(items),
            trades.count("매매"),
            trades.count("전세"),
            trades.count("월세"),
            0,
            sum(bool(i["is_new"]) for i in items),
            sum(c > 0 for c in changes),
            sum(c < 0 for c in changes),
        )
        self.btn_save.setEnabled(True)
        scope = "목록에 담은 단지의 " if wanted else ""
        latest = max(str(i["마지막확인"]) for i in items)[:10]
        self.lbl_run_summary.setText(f"{scope}저장된 매물 {len(items):,}건")
        note = f"지금 수집한 결과가 아니라 저장된 기록입니다 (마지막 확인 {latest})."
        if found > len(items):
            note += f" 전체 {found:,}건 중 최근에 확인한 매물만 보여 줍니다."
        self.lbl_run_summary_notes.setText(note)
        self.lbl_run_summary_notes.setVisible(True)
        self.run_summary.setVisible(True)
        self._update_result_empty_state()

    def _on_result_double_clicked(self: Any, index):
        # 「열기」와 별 칸은 한 번 클릭으로 이미 처리했다.
        if index.column() not in (self.COL_LINK, self.COL_FAVORITE):
            self._open_article_url()

    def _sync_sort_menu_checks(self: Any, *_args):
        current = str(self.combo_sort.currentText() or "")
        for criterion, action in (
            getattr(self, "_sort_menu_actions", None) or {}
        ).items():
            action.setChecked(criterion == current)

    #: 저장된 매물 보기: 표가 느려지지 않는 선에서 최근 확인 순으로 보여 준다.
    STORED_RESULT_LIMIT = 3000
    SHOW_STORED_ACTION = True

    def _can_show_stored_results(self: Any) -> bool:
        if not self.SHOW_STORED_ACTION or getattr(self, "collected_data", None):
            return False
        checker = getattr(self.db, "has_stored_listings", None)
        return bool(callable(checker) and checker() is True)

    #: (제목, 설명) — 서브클래스(지도 탐색)가 첫 안내 문구를 바꿀 수 있다.
    RESULT_EMPTY_INITIAL = (
        "아직 수집한 매물이 없습니다",
        "왼쪽에서 단지를 추가한 뒤 「수집 시작」을 눌러 주세요.",
    )

    def _update_result_empty_state(self: Any):
        """결과가 비었을 때 빈 표 대신 상황에 맞는 안내를 보여 준다."""
        empty = getattr(self, "result_empty", None)
        stack = getattr(self, "view_stack", None)
        if empty is None or stack is None:
            return
        row_count = int(self.result_table.rowCount() or 0)
        has_rows = row_count > 0
        search_text = str(getattr(self, "_pending_search_text", "") or "").strip()
        if (
            has_rows
            and search_text
            and getattr(self, "view_mode", "table") != "card"
            and all(self.result_table.isRowHidden(r) for r in range(row_count))
        ):
            empty.set_text(
                "찾는 매물이 없습니다",
                f"「{search_text}」에 맞는 결과가 없습니다. 검색어를 줄이거나 지워 보세요.",
            )
            empty.set_action_visible(False)
            empty.setVisible(True)
            stack.setVisible(False)
            return
        if not has_rows:
            thread = getattr(self, "crawler_thread", None)
            try:
                running = bool(thread is not None and thread.isRunning())
            except Exception:
                running = False
            if running:
                empty.set_text(
                    "매물을 수집하고 있습니다", "찾는 대로 여기에 바로 표시됩니다."
                )
            elif getattr(self, "collected_data", None):
                empty.set_text(
                    "조건에 맞는 매물이 없습니다",
                    "「정렬·필터」에서 상세 필터를 풀면 전체 결과를 볼 수 있습니다.",
                )
            elif getattr(self, "_crawl_finished_once", False):
                empty.set_text(
                    "수집된 매물이 없습니다",
                    "거래 종류나 조건을 넓히거나 다른 단지로 다시 시도해 보세요.",
                )
            else:
                empty.set_text(*self.RESULT_EMPTY_INITIAL)
            empty.set_action_visible(not running and self._can_show_stored_results())
        empty.setVisible(not has_rows)
        stack.setVisible(has_rows)
