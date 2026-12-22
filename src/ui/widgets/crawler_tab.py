import re  # noqa: F401  # star-carried (do not remove)
import webbrowser  # noqa: F401  # star-carried: `from src.ui.widgets.crawler_tab import *` in parts (do not remove)

from PySide6.QtCore import QRegularExpression, Qt, QThread, QTimer, Signal  # noqa: F401  # Qt/QTimer/QRegularExpression star-carried (do not remove)
from PySide6.QtGui import QColor  # noqa: F401  # star-carried (do not remove)
from PySide6.QtWidgets import (  # noqa: F401  # QWidget used in body; rest star-carried + patch targets (do not remove)
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

# Re-exported into mixin rebind globals (rebind_inherited_methods below).
from qfluentwidgets import FluentIcon as FIF  # noqa: F401

from src.core.managers import settings  # noqa: F401  # star-carried (do not remove)
from src.core.services.price_snapshots import build_price_snapshot_rows
from src.ui.dialogs import (  # noqa: F401  # package facade re-exports; star-carried + patch targets (do not remove)
    AdvancedFilterDialog,
    ExcelTemplateDialog,
    KeywordSearchDialog,
    MultiSelectDialog,  # noqa: F401  # tests patch crawler_tab.MultiSelectDialog
    RecentSearchDialog,
    URLBatchDialog,
)
from src.ui.fluent.design_tokens import secondary_text_color  # noqa: F401
from src.ui.styles import COLORS  # noqa: F401  # star-carried (do not remove)
from src.ui.widgets.cards import CardViewWidget  # noqa: F401  # star-carried (do not remove)
from src.ui.widgets.components import (  # noqa: F401  # star-carried (do not remove)
    NumericSortTableWidgetItem,
    ProgressWidget,
    SearchBar,
    SortableTableWidgetItem,
    SpeedSlider,
    SummaryCard,
)
from src.ui.widgets.crawler_tab_parts.crawl_control import CrawlerTabCrawlControlMixin
from src.ui.widgets.crawler_tab_parts.filters_search import CrawlerTabFiltersSearchMixin
from src.ui.widgets.crawler_tab_parts.io_actions import CrawlerTabIOActionsMixin
from src.ui.widgets.crawler_tab_parts.result_render import CrawlerTabResultRenderMixin
from src.ui.widgets.crawler_tab_parts.ui_setup import CrawlerTabUISetupMixin
from src.utils.helpers import (  # noqa: F401  # star-carried (do not remove)
    DateTimeHelper,
    PriceConverter,
    get_article_url,
    get_complex_url,
)
from src.utils.logger import get_logger
from src.utils.mixin_rebind import rebind_inherited_methods

logger = get_logger("CrawlerTab")

CrawlerThread = None
CrawlCache = None
DataExporter = None


class PriceSnapshotSaveThread(QThread):
    saved_signal = Signal(int)
    failed_signal = Signal(str)

    def __init__(self, db, items, parent=None):
        super().__init__(parent)
        self._db = db
        self._items = [
            dict(item or {}) for item in (items or []) if isinstance(item, dict)
        ]

    def run(self):
        try:
            rows = build_price_snapshot_rows(self._items)
            saved = self._db.add_price_snapshots_bulk(rows) if rows else 0
            if rows and int(saved or 0) < len(rows):
                raise RuntimeError("가격 변화 기록을 모두 저장하지 못했습니다.")
            self.saved_signal.emit(int(saved or 0))
        except Exception as exc:
            self.failed_signal.emit(str(exc))


def _get_crawler_thread_cls():
    global CrawlerThread
    if CrawlerThread is None:
        from src.core.crawler import CrawlerThread as _CrawlerThread

        CrawlerThread = _CrawlerThread
    return CrawlerThread


def _get_crawl_cache_cls():
    global CrawlCache
    if CrawlCache is None:
        from src.core.cache import CrawlCache as _CrawlCache

        CrawlCache = _CrawlCache
    return CrawlCache


def _get_data_exporter_cls():
    global DataExporter
    if DataExporter is None:
        from src.core.export import DataExporter as _DataExporter

        DataExporter = _DataExporter
    return DataExporter


class CrawlerTab(
    CrawlerTabUISetupMixin,
    CrawlerTabCrawlControlMixin,
    CrawlerTabResultRenderMixin,
    CrawlerTabFiltersSearchMixin,
    CrawlerTabIOActionsMixin,
    QWidget,
):
    """크롤링 및 데이터 수집 탭"""

    COL_COMPLEX = 0
    COL_TRADE = 1
    COL_PRICE = 2
    COL_AREA = 3
    COL_PYEONG_PRICE = 4
    COL_FLOOR = 5
    COL_FEATURE = 6
    COL_DUP_COUNT = 7
    COL_NEW = 8
    COL_PRICE_CHANGE = 9
    COL_ASSET_TYPE = 10
    COL_PREV_JEONSE = 11
    COL_GAP_AMOUNT = 12
    COL_GAP_RATIO = 13
    COL_COLLECTED_AT = 14
    COL_LINK = 15
    COL_URL = 16
    COL_PRICE_SORT = 17
    # Optional extra columns (default hidden; no DB storage)
    COL_CONFIRM_DATE = 18
    COL_BUILDING = 19
    COL_AREA_NAME = 20
    COL_SAME_ADDR = 21
    COL_CP = 22
    COL_BROKER_OFFICE = 23
    COL_BROKER_PHONE = 24
    COL_SAME_ADDR_MAX = 25
    COL_SAME_ADDR_MIN = 26
    COL_VERIFY_TYPE = 27
    COL_DETAIL_ADDRESS = 28
    COL_DIRECT_TRADE = 29
    COL_FAVORITE = 30
    RESULT_COLUMN_COUNT = 31
    EXTRA_COLUMN_BY_ID = {
        "confirm_date": COL_CONFIRM_DATE,
        "building": COL_BUILDING,
        "area_name": COL_AREA_NAME,
        "same_addr": COL_SAME_ADDR,
        "cp": COL_CP,
        "broker_office": COL_BROKER_OFFICE,
        "broker_phone": COL_BROKER_PHONE,
        "same_addr_max": COL_SAME_ADDR_MAX,
        "same_addr_min": COL_SAME_ADDR_MIN,
        "verify_type": COL_VERIFY_TYPE,
        "detail_address": COL_DETAIL_ADDRESS,
        "direct_trade": COL_DIRECT_TRADE,
    }

    # Signals
    data_collected = Signal(list)  # 수집 완료 시 데이터 전송
    crawling_started = Signal()
    crawling_stopped = Signal()
    status_message = Signal(str)
    alert_triggered = Signal(str, str, str, float, int)
    # (asset_type, complex_id) — 앱이 「시세 흐름」으로 이동해 이 단지를 고른다.
    trend_requested = Signal(str, str)


rebind_inherited_methods(
    CrawlerTab,
    mixin_classes=[
        CrawlerTabUISetupMixin,
        CrawlerTabCrawlControlMixin,
        CrawlerTabResultRenderMixin,
        CrawlerTabFiltersSearchMixin,
        CrawlerTabIOActionsMixin,
    ],
    globals_dict=globals(),
)
