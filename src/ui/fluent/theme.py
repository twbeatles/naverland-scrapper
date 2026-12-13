"""Fluent theme helpers (primary theme source for the app shell).

srtgo/ktrain ``ktrain/gui/theme.py`` parity: OS 다크/라이트 연동이 기본이며,
Fluent component가 제공하는 스타일을 QSS로 다시 그리지 않는다.
PySide6 바인딩은 유지한다 (DESKTOP_UI_DESIGN_RULES §1.1).
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QDialog
from qfluentwidgets import Theme, isDarkTheme, setTheme, setThemeColor

from src.ui.fluent.design_tokens import ACCENT_DARK, ACCENT_LIGHT

_POLL_MS = 3000

# Style-hints object we connected _on_system_scheme_changed to. Guards the
# disconnect in _install_theme_watcher so a fresh hints object never warns
# "Failed to disconnect".
_watcher_hints: Any = None

# User-pinned theme (explicit dark/light choice). The OS watcher must never
# override it — otherwise Fluent nav labels/icons render with the opposite
# theme's colors (dark-on-dark / white-on-white) and become unreadable.
_PINNED_THEME: Theme | None = None


def theme_from_settings(theme_name: str | None) -> Theme:
    """저장된 설정값을 Theme enum으로.

    신규 설치 기본값은 dark다 (호출자가 ``settings.get("theme", "dark")``를
    전달하므로 미지정 시 이 함수에 None이 아닌 "dark"가 들어온다).
    OS 연동(AUTO)은 "auto"/"system"을 명시한 경우에만 선택되는 opt-in이다.
    """
    name = str(theme_name or "auto").strip().lower()
    if name == "light":
        return Theme.LIGHT
    if name == "dark":
        return Theme.DARK
    return Theme.AUTO


def apply_app_theme(
    theme_name: str | None = "auto", *, accent: str | None = None
) -> Theme:
    """Apply qfluentwidgets theme. Returns the resolved Theme enum."""
    global _PINNED_THEME
    theme = theme_from_settings(theme_name)
    _PINNED_THEME = theme
    setTheme(theme)
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QGuiApplication

        hints = QGuiApplication.styleHints()
        if hints is not None and theme != Theme.AUTO:
            scheme = (
                Qt.ColorScheme.Light if theme == Theme.LIGHT else Qt.ColorScheme.Dark
            )
            hints.setColorScheme(scheme)
    except Exception:
        pass
    if accent:
        setThemeColor(accent)
    elif theme == Theme.LIGHT:
        setThemeColor(ACCENT_LIGHT)
    else:
        setThemeColor(ACCENT_DARK)
    return theme


def setup_app_theme(app: Any, theme_name: str | None = "auto") -> Theme:
    """QApplication 생성 직후, 윈도우 생성 전에 호출. OS 테마 변경을 추적한다."""
    theme = apply_app_theme(theme_name)
    _install_theme_watcher(app)
    return theme


def sync_system_theme() -> None:
    """OS 다크/라이트 설정을 qfluentwidgets에 반영 (AUTO 모드 전용 보정).

    명시적 dark/light 선택이 있으면 OS 값을 무시하고 고정 테마를 재확인한다.
    """
    if _PINNED_THEME is not None and _PINNED_THEME != Theme.AUTO:
        try:
            setTheme(_PINNED_THEME)
        except Exception:
            pass
        return
    try:
        import darkdetect

        system = darkdetect.theme()
    except Exception:
        return
    try:
        if system == "Dark":
            setTheme(Theme.DARK)
        elif system == "Light":
            setTheme(Theme.LIGHT)
    except Exception:
        pass


def _on_system_scheme_changed(_scheme: Any = None) -> None:
    sync_system_theme()


def _install_theme_watcher(app: Any) -> None:
    global _watcher_hints
    try:
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QGuiApplication

        hints = QGuiApplication.styleHints()
        if hints is not None and hasattr(hints, "colorSchemeChanged"):
            # Blind disconnect warns when nothing is connected yet; only
            # disconnect the previous hints object we connected to.
            if _watcher_hints is not None:
                try:
                    _watcher_hints.colorSchemeChanged.disconnect(
                        _on_system_scheme_changed
                    )
                except Exception:
                    pass
                _watcher_hints = None
            hints.colorSchemeChanged.connect(_on_system_scheme_changed)
            _watcher_hints = hints
        timer = QTimer(app)
        timer.timeout.connect(sync_system_theme)
        timer.start(_POLL_MS)
        try:
            # ISSUE-005: shutdown stops this poll timer via the handle.
            setattr(app, "_theme_watcher_timer", timer)  # noqa: B010  # dynamic handle on Any app; direct assign breaks pyright (do not simplify)
        except Exception:
            pass
    except Exception:
        pass


def configure_fluent_window(window: Any) -> None:
    """FluentWindow 계열 — Mica/배경 깨짐 완화."""
    set_mica = getattr(window, "setMicaEffectEnabled", None)
    if callable(set_mica):
        try:
            set_mica(False)
        except Exception:
            pass


def apply_native_widget_style(root: Any) -> None:
    """QCheckBox·QListWidget 등 기본 Qt 위젯 다크모드 가독성 보정 (최소 범위)."""
    try:
        if isDarkTheme():
            root.setStyleSheet(
                root.styleSheet()
                + """
                QCheckBox, QLabel, QSpinBox, QDoubleSpinBox, QListWidget, QListWidget::item {
                    color: #E8E8E8;
                    background-color: transparent;
                }
                QSpinBox, QDoubleSpinBox, QListWidget {
                    background-color: #2B2B2B;
                    border: 1px solid #3E3E3E;
                    border-radius: 4px;
                    padding: 2px 4px;
                }
                QListWidget::item:selected {
                    background-color: #3A3A3A;
                }
                QTableWidget {
                    color: #E8E8E8;
                    background-color: #2B2B2B;
                    gridline-color: #3E3E3E;
                }
                QHeaderView::section {
                    color: #E8E8E8;
                    background-color: #333333;
                }
                """
            )
    except Exception:
        pass


def is_dark_theme(theme_name: str | None) -> bool:
    resolved = theme_from_settings(theme_name)
    if resolved == Theme.LIGHT:
        return False
    if resolved == Theme.DARK:
        return True
    try:
        return bool(isDarkTheme())
    except Exception:
        pass
    try:
        import darkdetect

        return darkdetect.theme() != "Light"
    except Exception:
        return True


class DialogThemer(QObject):
    """앱 스타일시트 밖(메인 창 직속)에서 열리는 QDialog에도 도메인 QSS를 입힌다.

    도메인 QSS는 Fluent 네비게이션을 깨지 않도록 콘텐츠 스택에만 걸려 있어서,
    메인 창을 부모로 여는 설정·알림·단축키 대화창은 기본(밝은) 모양으로 떴다.
    """

    def __init__(self, sheet_provider, parent=None):
        super().__init__(parent)
        self._sheet_provider = sheet_provider

    def eventFilter(self, a0, a1):
        try:
            if (
                a1 is not None
                and a1.type() == QEvent.Type.Polish
                and isinstance(a0, QDialog)
            ):
                self._apply(a0)
        except Exception:
            pass
        return False

    def _apply(self, dialog) -> None:
        module = type(dialog).__module__ or ""
        if module.startswith("qfluentwidgets"):
            return
        if dialog.styleSheet():
            return
        parent = dialog.parentWidget()
        while parent is not None:
            if parent.objectName() == "domainContent":
                return  # 이미 상속받는다
            parent = parent.parentWidget()
        sheet = str(self._sheet_provider() or "")
        if sheet:
            dialog.setStyleSheet(sheet)
