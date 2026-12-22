"""화면에 보이는 라벨을 스크린 리더가 읽을 이름으로 이어 준다."""

from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QAbstractSpinBox,
    QBoxLayout,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QSlider,
    QWidget,
)

_INPUT_TYPES = (QComboBox, QLineEdit, QAbstractSpinBox, QSlider)
_CONTROL_TYPES = (*_INPUT_TYPES, QAbstractButton, QAbstractItemView)


def _label_text(widget) -> str:
    if not isinstance(widget, QLabel):
        return ""
    text = widget.text().strip().rstrip(":").strip()
    # "~" 같은 구분 기호나 서식 있는 안내문은 이름이 아니다.
    return text if 2 <= len(text) <= 40 and "<" not in text else ""


def _names_from_layout(layout: QLayout) -> dict[QWidget, str]:
    """입력칸마다 같은 줄에서 바로 앞에 놓인 라벨을 찾는다."""
    names: dict[QWidget, str] = {}
    if isinstance(layout, QFormLayout):
        for index in range(layout.count()):
            item = layout.itemAt(index)
            widget = item.widget() if item is not None else None
            if isinstance(widget, _INPUT_TYPES):
                names[widget] = _label_text(layout.labelForField(widget))
        return names

    rows: dict[int, list[tuple[int, QWidget]]] = {}
    for index in range(layout.count()):
        item = layout.itemAt(index)
        widget = item.widget() if item is not None else None
        if widget is None:
            continue
        row, column = 0, index
        if isinstance(layout, QGridLayout):
            position = layout.getItemPosition(index)
            row, column = position[0], position[1]  # type: ignore[index]
        rows.setdefault(row, []).append((column, widget))
    for cells in rows.values():
        label = ""
        for _column, widget in sorted(cells, key=lambda cell: cell[0]):
            if isinstance(widget, QLabel):
                label = _label_text(widget) or label
            elif isinstance(widget, _INPUT_TYPES):
                names[widget] = label
    return names


def apply_accessible_names(root: QWidget) -> None:
    """이름이 없는 컨트롤에만 라벨 → 입력 안내 → 도움말 첫 문장 순으로 이름을 준다."""
    names: dict[QWidget, str] = {}
    for layout in root.findChildren(QLayout):
        if isinstance(layout, (QFormLayout, QGridLayout, QBoxLayout)):
            names.update(_names_from_layout(layout))
    for widget in root.findChildren(QWidget):
        if not isinstance(widget, _CONTROL_TYPES) or widget.accessibleName():
            continue
        if isinstance(widget, QAbstractButton) and widget.text().strip():
            continue
        name = names.get(widget, "")
        if not name and isinstance(widget, QLineEdit):
            name = widget.placeholderText().strip()
        if not name:
            name = widget.toolTip().split("\n")[0].split(". ")[0].strip().rstrip(".")
        if name and "<" not in name:
            widget.setAccessibleName(name)
