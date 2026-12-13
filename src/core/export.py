import csv
import json
import os
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass

from src.utils.helpers import DateTimeHelper, PriceConverter
from src.utils.logger import get_logger

try:
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    OPENPYXL_AVAILABLE = True
except ImportError:
    Workbook = None
    WriteOnlyCell = None
    Font = None
    PatternFill = None
    Alignment = None
    get_column_letter = None
    OPENPYXL_AVAILABLE = False
logger = get_logger("Export")

_SPREADSHEET_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _sanitize_spreadsheet_value(value):
    if isinstance(value, str) and value.startswith(_SPREADSHEET_FORMULA_PREFIXES):
        return f"'{value}"
    return value


@contextmanager
def _atomic_target(path):
    """ISSUE-014: tmp 파일에 쓰고 os.replace로 원자 교체. 크래시 시 기존본 보존."""
    target = os.fspath(path)
    directory = os.path.dirname(os.path.abspath(target)) or "."
    fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".export-", suffix=".tmp")
    os.close(fd)
    try:
        yield tmp_path
        os.replace(tmp_path, target)
    finally:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except OSError:
            pass


@dataclass(frozen=True)
class ExportResult:
    ok: bool
    path: object = None
    error: str = ""

    def __bool__(self):
        return bool(self.ok)


class ExportCancelled(Exception):
    """백그라운드 내보내기의 사용자 취소. 워커가 받아 취소 완료로 알린다."""


def _check_export_cancelled(should_cancel, done: int, total: int, progress_callback) -> None:
    if callable(progress_callback):
        try:
            progress_callback(int(done), int(total))
        except Exception:
            pass
    if callable(should_cancel):
        try:
            cancelled = bool(should_cancel())
        except Exception:
            cancelled = False
        if cancelled:
            raise ExportCancelled("사용자가 저장을 취소했습니다.")


class ExcelTemplate:
    """엑셀 내보내기 템플릿 (v7.3)"""

    DEFAULT_COLUMNS = [
        ("단지명", True),
        ("자산유형", True),
        ("거래유형", True),
        ("매매가", True),
        ("보증금", True),
        ("월세", True),
        ("면적(㎡)", True),
        ("공급면적(㎡)", False),
        ("전용면적(㎡)", False),
        ("면적정밀도", False),
        ("면적(평)", True),
        ("평당가_표시", True),
        ("층/방향", True),
        ("타입/특징", True),
        ("확인일", False),
        ("동", False),
        ("타입명", False),
        ("동일주소건수", False),
        ("동일주소최고가", False),
        ("동일주소최저가", False),
        ("확인유형", False),
        ("상세주소", False),
        ("직거래", False),
        ("정보제공", False),
        ("기전세금(원)", True),
        ("갭금액(원)", True),
        ("갭비율", True),
        ("부동산상호", False),
        ("중개사이름", False),
        ("전화1", False),
        ("전화2", False),
        ("상세수집상태", False),
        ("상세누락필드수", False),
        ("상세소스", False),
        ("수집모드", False),
        ("위도", False),
        ("경도", False),
        ("줌", False),
        ("마커ID", False),
        ("매물ID", False),
        ("단지ID", False),
        ("수집시각", True),
        ("신규여부", False),
        ("가격변동", False),
    ]

    @staticmethod
    def get_column_order():
        return [
            "단지명",
            "자산유형",
            "거래유형",
            "매매가",
            "보증금",
            "월세",
            "면적(㎡)",
            "면적(평)",
            "평당가_표시",
            "층/방향",
            "타입/특징",
            "공급면적(㎡)",
            "전용면적(㎡)",
            "면적정밀도",
            "확인일",
            "동",
            "타입명",
            "동일주소건수",
            "동일주소최고가",
            "동일주소최저가",
            "확인유형",
            "상세주소",
            "직거래",
            "정보제공",
            "기전세금(원)",
            "갭금액(원)",
            "갭비율",
            "부동산상호",
            "중개사이름",
            "전화1",
            "전화2",
            "상세수집상태",
            "상세누락필드수",
            "상세소스",
            "수집모드",
            "위도",
            "경도",
            "줌",
            "마커ID",
            "매물ID",
            "단지ID",
            "수집시각",
            "신규여부",
            "가격변동",
        ]

    @staticmethod
    def get_default_template():
        return {col: bool(enabled) for col, enabled in ExcelTemplate.DEFAULT_COLUMNS}


class DataExporter:
    # v12.0: 확장된 컬럼 (평당가, 신규, 가격변동 포함)
    COLUMNS = [
        "단지명",
        "자산유형",
        "거래유형",
        "매매가",
        "보증금",
        "월세",
        "면적(㎡)",
        "면적(평)",
        "평당가_표시",
        "층/방향",
        "타입/특징",
        "확인일",
        "동",
        "타입명",
        "동일주소건수",
        "동일주소최고가",
        "동일주소최저가",
        "확인유형",
        "상세주소",
        "직거래",
        "정보제공",
        "기전세금(원)",
        "갭금액(원)",
        "갭비율",
        "부동산상호",
        "중개사이름",
        "전화1",
        "전화2",
        "상세수집상태",
        "상세누락필드수",
        "상세소스",
        "수집모드",
        "위도",
        "경도",
        "줌",
        "마커ID",
        "매물ID",
        "단지ID",
        "수집시각",
        "신규여부",
        "가격변동",
    ]

    def __init__(self, data):
        self.data = data
        self.last_error = ""

    def _success(self, path):
        self.last_error = ""
        return ExportResult(True, path, "")

    def _failure(self, error):
        self.last_error = str(error or "알 수 없는 저장 오류")
        return ExportResult(False, None, self.last_error)

    @staticmethod
    def _styled_write_cell(ws, value, font=None, fill=None, alignment=None):
        if WriteOnlyCell is None:  # pragma: no cover - import guard
            raise RuntimeError("openpyxl 라이브러리를 사용할 수 없습니다.")
        cell = WriteOnlyCell(ws, value=value)
        if font is not None:
            cell.font = font
        if fill is not None:
            cell.fill = fill
        if alignment is not None:
            cell.alignment = alignment
        return cell

    @staticmethod
    def _change_to_int(value):
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            return int(value)
        if value is None:
            return 0
        text = str(value).strip()
        if not text:
            return 0
        sign = -1 if text.startswith("-") else 1
        cleaned = text.lstrip("+-")
        parsed = PriceConverter.to_int(cleaned)
        return sign * parsed

    @classmethod
    def _format_price_change(cls, value):
        return PriceConverter.to_signed_string(cls._change_to_int(value), zero_text="")

    @staticmethod
    def _format_gap_ratio(value):
        try:
            ratio = float(value or 0)
        except (TypeError, ValueError):
            ratio = 0.0
        return f"{ratio:.4f}" if ratio else ""

    @staticmethod
    def _columns_from_template(template=None):
        default_columns = ExcelTemplate.get_default_template()
        default_order = list(ExcelTemplate.get_column_order())
        raw_columns = default_columns
        raw_order = default_order

        if isinstance(template, dict):
            if isinstance(template.get("columns"), dict):
                raw_columns = dict(default_columns)
                raw_columns.update(
                    {str(k): bool(v) for k, v in template.get("columns", {}).items()}
                )
                if isinstance(template.get("order"), list):
                    raw_order = [str(c) for c in template.get("order", []) if str(c)]
            else:
                raw_columns = dict(default_columns)
                raw_columns.update({str(k): bool(v) for k, v in template.items()})

        order = []
        seen = set()
        for col in list(raw_order) + default_order:
            token = str(col or "")
            if not token or token in seen:
                continue
            seen.add(token)
            order.append(token)
        return [col for col in order if bool(raw_columns.get(col, False))]

    def export_excel(self, path, template=None, *, progress_callback=None,
                     should_cancel=None):
        """엑셀로 내보내기 - 템플릿 지원 (v7.3). 진행·취소 고리는 백그라운드 저장용."""
        if (
            not OPENPYXL_AVAILABLE
            or Workbook is None
            or WriteOnlyCell is None
            or Font is None
            or PatternFill is None
            or Alignment is None
            or get_column_letter is None
        ):
            return self._failure(
                "openpyxl 라이브러리를 사용할 수 없어 Excel 저장을 수행할 수 없습니다."
            )
        try:
            # R6: write_only 모드로 바꾼다. 같은 값·스타일·열 너비·틀고정을
            # 유지하면서 최대 메모리를 61MB → 1MB 수준으로 줄인다.
            # 주의: write_only 시트는 저장 뒤 셀을 다시 읽을 수 없으므로
            # 저장 뒤 같은 워크북을 수정하는 코드는 두지 않는다.
            wb = Workbook(write_only=True)
            ws = wb.create_sheet("매물 데이터")

            columns = self._columns_from_template(template)

            # 헤더 스타일
            header_font = Font(bold=True, color="FFFFFF")
            header_fill = PatternFill(
                start_color="4472C4", end_color="4472C4", fill_type="solid"
            )
            header_alignment = Alignment(horizontal="center")

            # 헤더 작성
            ws.append(
                [
                    self._styled_write_cell(
                        ws, h, header_font, header_fill, header_alignment
                    )
                    for h in columns
                ]
            )

            # 거래유형별 색상
            trade_colors = {
                "매매": PatternFill(
                    start_color="FFCCCC", end_color="FFCCCC", fill_type="solid"
                ),
                "전세": PatternFill(
                    start_color="CCFFCC", end_color="CCFFCC", fill_type="solid"
                ),
                "월세": PatternFill(
                    start_color="CCE5FF", end_color="CCE5FF", fill_type="solid"
                ),
            }

            # v7.3: 신규/가격변동 색상
            new_fill = PatternFill(
                start_color="FFF3CD", end_color="FFF3CD", fill_type="solid"
            )
            price_up_font = Font(color="FF0000")
            price_down_font = Font(color="008000")

            # 데이터 작성
            total = len(self.data)
            for done, item in enumerate(self.data):
                if done % 256 == 0:
                    _check_export_cancelled(
                        should_cancel, done, total, progress_callback
                    )
                tt = item.get("거래유형", "")
                fill = trade_colors.get(tt)

                row_cells = []
                for cn in columns:
                    # 특수 컬럼 처리
                    if cn == "신규여부":
                        value = "🆕 신규" if item.get("is_new", False) else ""
                    elif cn == "가격변동":
                        value = self._format_price_change(item.get("price_change", 0))
                    elif cn == "갭비율":
                        value = self._format_gap_ratio(item.get("갭비율", 0))
                    else:
                        value = _sanitize_spreadsheet_value(item.get(cn, ""))

                    cell = WriteOnlyCell(ws, value=value)

                    # 스타일 적용
                    if fill:
                        cell.fill = fill

                    # 신규 매물 강조
                    if item.get("is_new", False) and cn == "단지명":
                        cell.fill = new_fill

                    # 가격 변동 색상
                    if cn == "가격변동":
                        pc = self._change_to_int(item.get("price_change", 0))
                        if pc > 0:
                            cell.font = price_up_font
                        elif pc < 0:
                            cell.font = price_down_font
                    row_cells.append(cell)
                ws.append(row_cells)

            # 컬럼 너비 설정
            for col in range(1, len(columns) + 1):
                ws.column_dimensions[get_column_letter(col)].width = 15

            ws.freeze_panes = "A2"
            with _atomic_target(path) as tmp_path:
                wb.save(tmp_path)
            return self._success(path)
        except Exception as e:
            logger.error(f"Excel 저장 실패: {e}")
            return self._failure(f"Excel 저장 실패: {e}")

    def to_excel(self, path, template=None):
        result = self.export_excel(path, template)
        return result.path if result.ok else None

    def export_csv(self, path, template=None, *, progress_callback=None,
                   should_cancel=None):
        """CSV로 내보내기 - 템플릿 지원. 진행·취소 고리는 백그라운드 저장용."""
        try:
            columns = self._columns_from_template(template)

            with (
                _atomic_target(path) as tmp_path,
                open(tmp_path, "w", newline="", encoding="utf-8-sig") as f,
            ):
                writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
                writer.writeheader()

                total = len(self.data)
                for done, item in enumerate(self.data):
                    if done % 256 == 0:
                        _check_export_cancelled(
                            should_cancel, done, total, progress_callback
                        )
                    # 특수 컬럼 추가
                    row = dict(item)
                    row["신규여부"] = "신규" if item.get("is_new", False) else ""
                    row["가격변동"] = self._format_price_change(
                        item.get("price_change", 0)
                    )
                    row["갭비율"] = self._format_gap_ratio(item.get("갭비율", 0))
                    row = {
                        column: (
                            row.get(column, "")
                            if column in {"신규여부", "가격변동", "갭비율"}
                            else _sanitize_spreadsheet_value(row.get(column, ""))
                        )
                        for column in columns
                    }
                    writer.writerow(row)
            return self._success(path)
        except Exception as e:
            logger.error(f"CSV 저장 실패: {e}")
            return self._failure(f"CSV 저장 실패: {e}")

    def to_csv(self, path, template=None):
        result = self.export_csv(path, template)
        return result.path if result.ok else None

    def export_json(self, path, *, progress_callback=None, should_cancel=None):
        """JSON으로 내보내기. 직렬화 뒤 한 번에 써서 스트리밍과 바이트가 같다."""
        try:
            total = len(self.data)
            _check_export_cancelled(should_cancel, 0, total, progress_callback)
            payload = json.dumps(
                {
                    "exported_at": DateTimeHelper.now_string(),
                    "total_count": total,
                    "new_count": sum(
                        1 for d in self.data if d.get("is_new", False)
                    ),
                    "price_change_count": sum(
                        1 for d in self.data if d.get("price_change", 0) != 0
                    ),
                    "data": self.data,
                },
                ensure_ascii=False,
                indent=2,
            )
            _check_export_cancelled(should_cancel, total, total, progress_callback)
            with (
                _atomic_target(path) as tmp_path,
                open(tmp_path, "w", encoding="utf-8") as f,
            ):
                f.write(payload)
            return self._success(path)
        except Exception as e:
            logger.error(f"JSON 저장 실패: {e}")
            return self._failure(f"JSON 저장 실패: {e}")

    def to_json(self, path):
        result = self.export_json(path)
        return result.path if result.ok else None
