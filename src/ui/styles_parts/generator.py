from src.ui.styles_parts.colors import COLORS

_CHECK_ICON_CACHE: dict[str, str] = {}

_CHECK_PATH = "M4.5 10.5l3.5 3.5 7.5-8"
_CHEVRON_PATH = "M5 7.5l5 5 5-5"
_CHEVRON_UP_PATH = "M5 12.5l5-5 5 5"


def _check_icon_path(color: str) -> str:
    return _line_icon_path("check", _CHECK_PATH, color)


def _chevron_icon_path(color: str) -> str:
    return _line_icon_path("chevron", _CHEVRON_PATH, color)


def _line_icon_path(name: str, d: str, color: str) -> str:
    """선 아이콘 SVG를 임시 폴더에 만들어 QSS ``url()``로 쓸 경로를 돌려준다.

    QSS는 indicator 안에 글리프를 직접 그릴 수 없어 이미지 파일이 필요하다.
    만들지 못하면 빈 문자열을 돌려준다(체크는 색 채움으로만, 화살표는 생략).
    """
    cache_key = f"{name}_{color}"
    cached = _CHECK_ICON_CACHE.get(cache_key)
    if cached is not None:
        return cached
    path = ""
    try:
        import tempfile
        from pathlib import Path

        folder = Path(tempfile.gettempdir()) / "naverland-scrapper-ui"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"{name}_{color.lstrip('#')}.svg"
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 20 20">'
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.4"'
            ' stroke-linecap="round" stroke-linejoin="round"/></svg>'
        )
        if not target.exists() or target.read_text(encoding="utf-8") != svg:
            target.write_text(svg, encoding="utf-8")
        path = target.as_posix()
    except Exception:
        path = ""
    _CHECK_ICON_CACHE[cache_key] = path
    return path


def _generate_stylesheet(theme: str = "dark") -> str:
    """색상 토큰 기반 동적 스타일시트 생성"""
    c = COLORS[theme]

    # 테마별 분기 값
    is_dark = theme == "dark"
    focus_border_width = "1px" if is_dark else "2px"
    checked_text = c["bg_primary"] if is_dark else "#0c4a6e"
    checked_bg = c["accent_bg_strong"] if is_dark else "#e0f2fe"
    select_text = "#ffffff" if is_dark else "#0c4a6e"
    progress_text = "#fff" if is_dark else c["text_primary"]
    tab_selected_bg = c["accent_bg"] if is_dark else "#e0f2fe"
    list_selected_text = c["text_primary"] if is_dark else "#0c4a6e"
    menubar_bg = "transparent" if is_dark else c["bg_primary"]
    menubar_selected = c["accent_bg"] if is_dark else "#e0f2fe"
    dialog_label = "#e0e0e0" if is_dark else "#334155"
    checkbox_border = "rgba(255, 255, 255, 0.2)" if is_dark else "#cbd5e1"
    checkbox_bg = "transparent" if is_dark else "#ffffff"
    # 어두운 테마의 강조색(호박색) 위에는 짙은 체크, 밝은 테마의 파란색 위에는 흰 체크.
    check_icon = _check_icon_path("#1a1a26" if is_dark else "#ffffff")
    chevron_color = "#b6b6c6" if is_dark else "#55637a"
    chevron_icon = _chevron_icon_path(chevron_color)
    chevron_up_icon = _line_icon_path("chevron-up", _CHEVRON_UP_PATH, chevron_color)
    start_gradient = c["accent"]
    start_hover = c["accent_hover"]
    progress_gradient = c["accent"]
    start_text = c["bg_primary"] if is_dark else "#ffffff"
    statusbar_border = "rgba(245, 158, 11, 0.15)" if is_dark else c["border"]

    return f"""
/* ========================================
   v15.0 {theme.title()} Theme — Token-driven Stylesheet
   ======================================== */

/* === Base (scoped for domain pages; avoid painting Fluent SearchLineEdit etc. black) === */
/* Do NOT set background on bare QWidget — it breaks Fluent child controls in light mode. */
* {{
    font-family: 'Pretendard', 'SUIT', 'Malgun Gothic', 'Segoe UI', -apple-system, sans-serif;
}}
QStackedWidget#domainContent {{
    background-color: {c["bg_primary"]};
    color: {c["text_primary"]};
    font-size: 13px;
}}
QStackedWidget#domainContent > QWidget {{
    background-color: {c["bg_primary"]};
    color: {c["text_primary"]};
}}
QLabel {{
    color: {c["text_primary"]};
    background: transparent;
}}
QLabel#hintLabel {{
    color: {c["text_secondary"]};
    background: transparent;
}}
QCheckBox, QRadioButton {{
    color: {c["text_primary"]};
    background: transparent;
    spacing: 6px;
}}
QMainWindow {{
    background-color: {c["bg_primary"]};
    color: {c["text_primary"]};
}}
QDialog, QMessageBox {{
    background-color: {c["bg_primary"]};
    color: {c["text_primary"]};
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QScrollArea > QWidget {{
    background: transparent;
}}
QScrollArea#cardView,
QScrollArea#cardView > QWidget {{
    background-color: {c["bg_primary"]};
}}
QFrame {{
    background-color: transparent;
}}
QListWidget {{
    background-color: {c["bg_table"]};
    color: {c["text_primary"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 8px;
    outline: none;
}}
QListWidget::item {{
    color: {c["text_primary"]};
    padding: 6px 8px;
}}
QListWidget::item:selected {{
    background-color: {c["select_bg"]};
    color: {select_text};
}}

/* === Section Group (GroupBox) === */
QGroupBox {{
    background-color: {c["bg_card"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 8px;
    margin-top: 0px;
    padding: 12px;
    padding-top: 38px;
    font-weight: 600;
    font-size: 13px;
}}
QGroupBox::title {{
    subcontrol-origin: padding;
    subcontrol-position: top left;
    left: 12px;
    top: 10px;
    padding: 0px;
    color: {c["text_primary"]};
    background: transparent;
    font-weight: 600;
    font-size: 13px;
}}

/* === Buttons === */
QPushButton {{
    background-color: {c["accent_bg"]};
    color: {c["accent"]};
    border: 1px solid {c["accent_border"]};
    padding: 7px 14px;
    border-radius: 7px;
    font-weight: 600;
    min-height: 26px;
}}
QPushButton:checked {{
    background-color: {checked_bg};
    color: {checked_text};
    border-color: {c["accent"]};
}}
QPushButton:hover {{
    background-color: {c["accent_bg_hover"]};
    border-color: {c["accent"]};
}}
QPushButton:pressed {{
    background-color: {c["accent_bg_strong"]};
}}
QPushButton:disabled {{
    background-color: {c["bg_disabled"]};
    color: {c["text_disabled"]};
    border-color: {c["border_faint"]};
}}

/* Primary Action Button */
QPushButton#startButton {{
    background: {start_gradient};
    color: {start_text};
    font-size: 15px;
    font-weight: 700;
    padding: 12px 24px;
    border: none;
    border-radius: 8px;
}}
QPushButton#startButton:hover {{
    background: {start_hover};
}}
QPushButton#startButton:pressed {{
    background: {c["accent_pressed"]};
}}

/* Stop Button */
QPushButton#stopButton {{
    background-color: {c["error_bg"]};
    color: {c["error"]};
    border: 1px solid {c["error_border"]};
}}
QPushButton#stopButton:hover {{
    background-color: {c["error_bg"].replace("0.15", "0.25") if is_dark else "#fee2e2"};
    border-color: {c["error"]};
}}

/* Save Button */
QPushButton#saveButton {{
    background-color: {c["success_bg"]};
    color: {c["success"]};
    border: 1px solid {c["success_border"]};
}}
QPushButton#saveButton:hover {{
    background-color: {c["success_bg"].replace("0.15", "0.25") if is_dark else "#dcfce7"};
    border-color: {c["success"]};
}}

/* === Input Fields === */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTimeEdit {{
    padding: 7px 11px;
    border: 1px solid {c["border"]};
    border-radius: 7px;
    background-color: {c["bg_input"]};
    color: {c["text_primary"]};
    selection-background-color: {c["accent"]};
    selection-color: {select_text};
    min-height: 24px;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTimeEdit:focus {{
    border: {focus_border_width} solid {c["border_focus"]};
    background-color: {c["bg_input_focus"]};
}}
QLineEdit#searchInput {{
    border-radius: 999px;
    padding: 8px 16px;
    background-color: {c["bg_search"]};
}}
QLineEdit#searchInput:focus {{
    border: {focus_border_width} solid {c["border_focus"]};
    background-color: {c["bg_search_focus"]};
}}
QAbstractItemView {{
    outline: none;
}}
QComboBox QAbstractItemView {{
    background-color: {c["dropdown_bg"]};
    color: {c["dropdown_text"]};
    border: 1px solid {c["dropdown_border"]};
    selection-background-color: {c["dropdown_selected_bg"]};
    selection-color: {c["dropdown_selected_text"]};
    outline: none;
}}
QComboBox QAbstractItemView::item {{
    min-height: 24px;
    padding: 6px 10px;
}}
QComboBox QAbstractItemView::item:hover {{
    background-color: {c["dropdown_hover"]};
    color: {c["dropdown_text"]};
}}
QComboBox QAbstractItemView::item:selected {{
    background-color: {c["dropdown_selected_bg"]};
    color: {c["dropdown_selected_text"]};
}}
QComboBox QAbstractItemView::item:disabled {{
    color: {c["dropdown_disabled_text"]};
}}
QComboBox::drop-down {{
    border: none;
    width: 28px;
}}
QComboBox::down-arrow {{
    image: url({chevron_icon});
    width: 16px;
    height: 16px;
}}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
    subcontrol-origin: border;
    width: 22px;
    border: none;
    background: transparent;
}}
QAbstractSpinBox::up-button {{
    subcontrol-position: top right;
}}
QAbstractSpinBox::down-button {{
    subcontrol-position: bottom right;
}}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{
    background-color: {c["dropdown_hover"]};
}}
QAbstractSpinBox::up-arrow {{
    image: url({chevron_up_icon});
    width: 12px;
    height: 12px;
}}
QAbstractSpinBox::down-arrow {{
    image: url({chevron_icon});
    width: 12px;
    height: 12px;
}}

/* === Table === */
QTableWidget {{
    background-color: {c["bg_table"]};
    gridline-color: {c["border_faint"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 8px;
    selection-background-color: {c["select_bg"]};
    selection-color: {select_text};
    alternate-background-color: {c["bg_table_alt"]};
}}
QHeaderView::section {{
    background-color: {c["bg_header"]};
    padding: 8px 8px;
    border: none;
    color: {c["text_secondary"]};
    font-weight: 600;
    font-size: 12px;
    border-bottom: 1px solid {c["border"]};
}}
QTableCornerButton::section {{
    background-color: {c["bg_header"]};
    border: none;
}}
QTableWidget::item {{
    padding: 4px 8px;
    border-bottom: 1px solid {c["border_table_item"]};
}}
QTableWidget::item:hover {{
    background-color: {c["hover_faint"]};
}}
QTableWidget::item:selected {{
    background-color: {c["select_bg"]};
    color: {select_text};
}}

/* === Scrollbars === */
QScrollBar:vertical {{
    border: none;
    background: {c["scrollbar_bg"]};
    width: 8px;
    margin: 4px 2px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical {{
    background: {c["scrollbar"]};
    min-height: 30px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical:hover {{
    background: {c["scrollbar_hover"]};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    border: none;
    background: {c["scrollbar_bg"]};
    height: 8px;
    margin: 2px 4px;
    border-radius: 4px;
}}
QScrollBar::handle:horizontal {{
    background: {c["scrollbar"]};
    min-width: 30px;
    border-radius: 4px;
}}

/* === Tab Widget === */
QTabWidget::pane {{
    border: 1px solid {c["border_subtle"]};
    border-radius: 8px;
    background-color: {c["bg_tab_pane"]};
    margin-top: -1px;
}}
QTabBar::tab {{
    background: transparent;
    color: {c["text_tab_inactive"]};
    padding: 12px 24px;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
    margin-right: 4px;
    font-weight: 500;
}}
QTabBar::tab:selected {{
    background: {tab_selected_bg};
    color: {c["accent"]};
    font-weight: 700;
    border-bottom: 3px solid {c["accent"]};
}}
QTabBar::tab:hover:!selected {{
    background: {c["hover_light"]};
    color: {c["text_tab_hover"]};
}}
QTabBar::tab:disabled {{
    color: {c["text_disabled"]};
}}

/* === Progress Bar === */
QProgressBar {{
    border: none;
    border-radius: 8px;
    text-align: center;
    background-color: {c["bg_progress"]};
    color: {progress_text};
    font-weight: 600;
    min-height: 22px;
    font-size: 12px;
}}
QProgressBar::chunk {{
    background: {progress_gradient};
    border-radius: 7px;
}}

/* === Checkbox === */
QCheckBox {{
    spacing: 8px;
    color: {c["text_primary"]};
}}
QCheckBox::indicator {{
    width: 20px;
    height: 20px;
    border-radius: 4px;
    border: 2px solid {checkbox_border};
    background: {checkbox_bg};
}}
QCheckBox::indicator:checked {{
    background-color: {c["accent"]};
    border-color: {c["accent"]};
    image: url({check_icon});
}}
QCheckBox::indicator:disabled {{
    border-color: {c["border_faint"]};
    background: {c["bg_disabled"]};
}}
QCheckBox::indicator:hover {{
    border-color: {c["accent"]};
}}

/* === List Widget === */
QListWidget {{
    background-color: {c["bg_table"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 10px;
    padding: 5px;
}}
QListWidget::item {{
    padding: 10px;
    border-radius: 6px;
    margin: 2px;
}}
QListWidget::item:selected {{
    background-color: {c["select_bg"]};
    color: {list_selected_text};
}}
QListWidget::item:hover {{
    background-color: {c["hover_light"]};
}}

/* === Tooltips === */
QToolTip {{
    color: {c["text_primary"]};
    background-color: {c["bg_tooltip"]};
    border: 1px solid {c["accent"]};
    border-radius: 6px;
    padding: 8px 12px;
}}

/* === Menu === */
QMenuBar {{
    background-color: {menubar_bg};
    color: {c["text_primary"]};
}}
QMenuBar::item:selected {{
    background-color: {menubar_selected};
    border-radius: 4px;
}}
QMenu {{
    background-color: {c["bg_menu"]};
    color: {c["text_primary"]};
    border: 1px solid {c["border"]};
    border-radius: 8px;
    padding: 5px;
}}
QMenu::item {{
    padding: 8px 25px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background-color: {c["select_bg"]};
}}

/* === Status Bar === */
QStatusBar {{
    background-color: {c["bg_statusbar"]};
    color: {c["text_secondary"]};
    border-top: 1px solid {statusbar_border};
    padding: 4px 12px;
    font-size: 12px;
}}
QStatusBar QLabel {{
    color: {c["text_secondary"]};
    padding: 0 4px;
}}

/* === Splitter === */
QSplitter::handle {{
    background-color: {c["splitter"]};
}}
QSplitter::handle:hover {{
    background-color: {c["splitter_hover"]};
}}

/* === Text Browser (guide / about) === */
QTextBrowser {{
    background-color: {c["bg_primary"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 10px;
    padding: 8px;
    color: {c["text_primary"]};
    line-height: 1.5;
    selection-background-color: {c["accent"]};
    selection-color: {select_text};
}}
QTextBrowser#guideBrowser {{
    background-color: {c["bg_primary"]};
    color: {c["text_primary"]};
    border: none;
    border-radius: 0;
    padding: 0;
}}

/* === Dialog === */
QDialog {{
    background-color: {c["bg_primary"]};
}}
QDialog QGroupBox {{
    margin-top: 0px;
}}
QDialog QDialogButtonBox QPushButton {{
    min-width: 90px;
    padding: 8px 20px;
}}
QDialog QLabel {{
    color: {dialog_label};
}}

/* === Slider (v15.0) === */
QSlider::groove:horizontal {{
    border: none;
    height: 6px;
    background: {c["slider_groove"]};
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: {c["slider_sub_page"]};
    border-radius: 3px;
}}
QSlider::add-page:horizontal {{
    background: {c["slider_groove"]};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {c["slider_handle"]};
    width: 18px;
    height: 18px;
    margin: -6px 0;
    border-radius: 9px;
    border: 2px solid {c["bg_primary"]};
}}
QSlider::handle:horizontal:hover {{
    background: {c["slider_handle_hover"]};
    width: 20px;
    height: 20px;
    margin: -7px 0;
    border-radius: 10px;
}}
QSlider::handle:horizontal:pressed {{
    background: {c["slider_handle_pressed"]};
}}

/* === EmptyState Widget (v15.0) === */
QWidget#emptyStateWidget {{
    background: transparent;
}}
QLabel#emptyStateIcon {{
    font-size: 48px;
    color: {c["empty_icon_color"]};
}}
QLabel#emptyStateTitle {{
    font-size: 16px;
    font-weight: 700;
    color: {c["empty_title_color"]};
}}
QLabel#emptyStateDesc {{
    font-size: 13px;
    color: {c["empty_desc_color"]};
    line-height: 1.5;
}}

/* === SummaryCard (v15.0) === */
QFrame#summaryCard {{
    background-color: {c["summary_bg"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 8px;
    padding: 0px;
}}
QLabel#summaryTitle {{
    font-size: 11px;
    font-weight: 600;
    color: {c["text_secondary"]};
    letter-spacing: 0.5px;
}}
QLabel#summaryValue {{
    font-size: 22px;
    font-weight: 800;
    color: {c["text_primary"]};
}}

/* === ArticleCard (v15.0) === */
QFrame#articleCard {{
    background-color: {c["card_bg"]};
    color: {c["text_primary"]};
    border: 1px solid {c["card_border"]};
    border-radius: 12px;
    padding: 0px;
}}
QFrame#articleCard:hover {{
    background-color: {c["card_bg_hover"]};
    border-color: {c["card_border_hover"]};
}}
QFrame#articleCard QLabel {{
    color: {c["text_primary"]};
    background: transparent;
}}

/* === StatCard (Dashboard) (v15.0) === */
QFrame#statCard {{
    background-color: {c["stat_card_bg"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 8px;
    padding: 0px;
}}
QLabel#statCardTitle {{
    font-size: 11px;
    font-weight: 600;
    color: {c["text_secondary"]};
}}
QLabel#statCardValue {{
    font-size: 24px;
    font-weight: 800;
}}

/* === Section Header (v15.1) === */
QLabel#sectionHeader {{
    font-size: 11px;
    font-weight: 700;
    color: {c["accent"]};
    letter-spacing: 0.8px;
    text-transform: uppercase;
    padding-bottom: 4px;
    border-bottom: 1px solid {c["border_subtle"]};
}}

/* === Hint / Helper Label (v15.1) === */
QLabel#hintLabel {{
    font-size: 12px;
    color: {c["text_secondary"]};
    line-height: 1.5;
}}

/* === Step Badge (v15.1) === */
QLabel#stepBadge {{
    font-size: 11px;
    font-weight: 700;
    color: {c["bg_primary"]};
    background-color: {c["accent"]};
    border-radius: 10px;
    padding: 2px 7px;
    min-width: 18px;
}}

/* === Icon-only small button (v15.1) === */
QPushButton#iconButton {{
    background-color: {c["accent_bg"]};
    color: {c["accent"]};
    border: 1px solid {c["accent_border"]};
    padding: 4px 8px;
    border-radius: 6px;
    font-weight: 600;
    min-height: 24px;
    min-width: 28px;
    max-width: 52px;
}}
QPushButton#iconButton:hover {{
    background-color: {c["accent_bg_hover"]};
    border-color: {c["accent"]};
}}

/* === Result Toolbar panel (v15.1) === */
QWidget#resultToolbar {{
    background-color: {c["bg_header"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 8px;
    padding: 4px 8px;
}}

/* === Control Row (labeled row inside group) === */
QWidget#controlRow {{
    background-color: transparent;
}}

/* === Filter Badge === */
QLabel#filterBadgeOn {{
    font-size: 11px;
    font-weight: 700;
    color: {c["bg_primary"]};
    background-color: {c["accent"]};
    border-radius: 10px;
    padding: 2px 8px;
}}
QLabel#filterBadgeOff {{
    font-size: 11px;
    color: {c["text_secondary"]};
    background-color: transparent;
    padding: 2px 8px;
}}

/* === Semantic Button Roles === */
QPushButton#primaryBtn {{
    background-color: {c["primary_btn"]};
    color: #ffffff;
    border: 1px solid {c["primary_btn"]};
    border-radius: 7px;
    padding: 7px 18px;
    font-weight: 700;
    font-size: 13px;
    min-height: 32px;
}}
QPushButton#primaryBtn:hover {{
    background-color: {c["primary_btn_hover"]};
}}
QPushButton#primaryBtn:pressed {{
    background: {c["success_pressed"]};
}}
QPushButton#primaryBtn:disabled {{
    background: {c["bg_disabled"]};
    color: {c["text_disabled"]};
    border-color: transparent;
}}

QPushButton#dangerBtn {{
    background-color: transparent;
    color: {c["error_light"]};
    border: 1px solid {c["error_border"]};
    border-radius: 7px;
    padding: 6px 14px;
    font-weight: 600;
    font-size: 12px;
    min-height: 28px;
}}
QPushButton#dangerBtn:hover {{
    background-color: {c["error_bg"]};
    border-color: {c["error_light"]};
}}
QPushButton#dangerBtn:pressed {{
    background: {c["error"]};
    color: #ffffff;
}}
QPushButton#dangerBtn:disabled {{
    background: {c["bg_disabled"]};
    color: {c["text_disabled"]};
    border-color: transparent;
}}

QPushButton#secondaryBtn {{
    background: {c["hover_light"]};
    color: {c["text_primary"]};
    border: 1px solid {c["border"]};
    border-radius: 7px;
    padding: 6px 14px;
    font-weight: 600;
    font-size: 12px;
    min-height: 28px;
}}
QPushButton#secondaryBtn:hover {{
    background: {c["accent_bg_hover"]};
    border-color: {c["accent"]};
}}
QPushButton#secondaryBtn:pressed {{
    background: {c["accent_bg_strong"]};
}}
QPushButton#secondaryBtn:checked {{
    background: {c["hover_light"]};
    border-color: {c["border"]};
    color: {c["text_primary"]};
}}
QPushButton#secondaryBtn::menu-indicator {{
    subcontrol-origin: padding;
    subcontrol-position: center right;
    right: 8px;
}}
QPushButton#secondaryBtn:disabled {{
    background: {c["bg_disabled"]};
    color: {c["text_disabled"]};
    border-color: transparent;
}}

/* 키보드로 이동할 때 지금 어느 버튼인지 보이게 한다. */
QPushButton:focus,
QPushButton#secondaryBtn:focus,
QPushButton#dangerBtn:focus,
QPushButton#iconButton:focus {{
    border-color: {c["border_focus"]};
}}
QPushButton#primaryBtn:focus {{
    border: 2px solid {c["text_primary"]};
}}
QPushButton#disclosureBtn:focus {{
    background: {c["hover_light"]};
}}
QCheckBox:focus {{
    color: {c["accent"]};
}}

/* === UX refresh: page header / section text / disclosure === */
QLabel#pageTitle {{
    font-size: 20px;
    font-weight: 600;
    color: {c["text_primary"]};
    background: transparent;
}}
QLabel#pageSubtitle {{
    font-size: 12px;
    color: {c["text_secondary"]};
    background: transparent;
}}
QLabel#fieldLabel {{
    font-size: 12px;
    color: {c["text_secondary"]};
    background: transparent;
}}
QLabel#countBadge {{
    font-size: 12px;
    font-weight: 600;
    color: {c["accent"]};
    background: transparent;
}}
QLabel#listPlaceholder {{
    font-size: 12px;
    color: {c["text_secondary"]};
    background: transparent;
    border: 1px dashed {c["border"]};
    border-radius: 8px;
    padding: 16px 12px;
}}
QPushButton#disclosureBtn {{
    background: transparent;
    color: {c["text_primary"]};
    border: none;
    border-radius: 6px;
    padding: 6px 4px;
    font-weight: 600;
    font-size: 13px;
    text-align: left;
    min-height: 24px;
}}
QPushButton#disclosureBtn:hover {{
    background: {c["hover_light"]};
}}
QPushButton#disclosureBtn:checked {{
    background: transparent;
    color: {c["text_primary"]};
}}
QWidget#actionBar {{
    background-color: {c["bg_card"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 8px;
}}
QFrame#runSummary {{
    background-color: {c["bg_card"]};
    border: 1px solid {c["accent"]};
    border-radius: 8px;
}}
QLabel#runSummaryTitle {{
    font-size: 13px;
    font-weight: 600;
    color: {c["text_primary"]};
    background: transparent;
}}
QLabel#errorLabel {{
    font-size: 12px;
    font-weight: 600;
    color: {c["error"]};
    background: transparent;
}}
QFrame#sectionCard {{
    background-color: {c["bg_card"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 8px;
}}
QFrame#sectionCard QLabel {{
    background: transparent;
}}
"""
