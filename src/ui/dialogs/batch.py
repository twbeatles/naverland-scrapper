from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
)

from src.core.parser import NaverURLParser
from src.ui.widgets.accessibility import apply_accessible_names
from src.utils.helpers import get_complex_url
from src.utils.retry_handler import RetryCancelledError


class _NameLookupWorker(QObject):
    progress = Signal(int, int, str, str, bool, str, str)
    finished = Signal(int, bool)

    def __init__(self, results):
        super().__init__()
        self._results = list(results)
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    @staticmethod
    def _normalize_result_entry(entry):
        if isinstance(entry, dict):
            source = str(entry.get("source", "") or "")
            cid = str(entry.get("complex_id", entry.get("cid", "")) or "").strip()
            asset_type = (
                str(entry.get("asset_type", "APT") or "APT").strip().upper() or "APT"
            )
            article_id = str(entry.get("article_id", "") or "").strip()
            url = str(entry.get("url", "") or "").strip()
            needs_article_lookup = bool(entry.get("needs_article_lookup")) or bool(
                article_id and not cid
            )
            return {
                "source": source,
                "complex_id": cid,
                "asset_type": asset_type,
                "article_id": article_id,
                "url": url,
                "needs_article_lookup": needs_article_lookup,
            }
        if isinstance(entry, (list, tuple)):
            source = str(entry[0] if len(entry) >= 1 else "" or "")
            cid = str(entry[1] if len(entry) >= 2 else "" or "").strip()
            asset_type = (
                str(entry[2] if len(entry) >= 3 else "APT" or "APT").strip().upper()
                or "APT"
            )
            return {
                "source": source,
                "complex_id": cid,
                "asset_type": asset_type,
                "article_id": "",
                "url": "",
                "needs_article_lookup": False,
            }
        return {
            "source": "",
            "complex_id": "",
            "asset_type": "APT",
            "article_id": "",
            "url": "",
            "needs_article_lookup": False,
        }

    @Slot()
    def run(self):
        total = len(self._results)
        processed = 0
        browser_fallback = NaverURLParser.create_article_browser_fallback()
        try:
            for idx, entry in enumerate(self._results):
                normalized = self._normalize_result_entry(entry)
                cid = str(normalized.get("complex_id", "") or "").strip()
                asset_type = (
                    str(normalized.get("asset_type", "APT") or "APT").strip().upper()
                    or "APT"
                )
                article_id = str(normalized.get("article_id", "") or "").strip()
                if self._cancelled:
                    break

                if not cid and article_id and normalized.get("needs_article_lookup"):
                    try:
                        resolved = NaverURLParser.resolve_article_complex(
                            article_id,
                            cancel_checker=lambda: self._cancelled,
                            fallback_asset_type=asset_type,
                            browser_fallback=browser_fallback,
                        )
                    except RetryCancelledError:
                        break
                    except Exception:
                        resolved = {}
                    cid = str(
                        resolved.get("complex_id", "")
                        if isinstance(resolved, dict)
                        else ""
                    ).strip()
                    asset_type = (
                        str(
                            resolved.get("asset_type", asset_type)
                            if isinstance(resolved, dict)
                            else asset_type
                        )
                        .strip()
                        .upper()
                        or "APT"
                    )
                    if asset_type not in {"APT", "VL"}:
                        asset_type = "APT"
                    if not cid:
                        self.progress.emit(
                            idx,
                            total,
                            "",
                            f"매물_{article_id}",
                            False,
                            asset_type,
                            "단지를 찾지 못함",
                        )
                        processed += 1
                        continue

                try:
                    name = NaverURLParser.fetch_complex_name(
                        cid,
                        asset_type=asset_type,
                        cancel_checker=lambda: self._cancelled,
                    )
                except RetryCancelledError:
                    break
                except Exception:
                    name = f"단지_{cid}"

                if str(name).startswith("단지_") and not self._cancelled:
                    # new.land direct lookup carries no VL records since the
                    # fin.land migration; resolve through fin on the shared
                    # fallback page instead of showing 이름 미확인.
                    try:
                        fin_name = browser_fallback.fetch_complex_name(
                            cid, asset_type=asset_type
                        )
                    except Exception:
                        fin_name = ""
                    if fin_name:
                        name = fin_name

                is_verified = not str(name).startswith("단지_")
                status = "확인됨" if is_verified else "이름 미확인"
                self.progress.emit(
                    idx,
                    total,
                    str(cid),
                    str(name),
                    bool(is_verified),
                    asset_type,
                    status,
                )
                processed += 1
        finally:
            try:
                browser_fallback.close()
            except Exception:
                pass

        self.finished.emit(processed, self._cancelled)


class URLBatchDialog(QDialog):
    """URL 일괄 등록 다이얼로그."""

    complexes_added = Signal(list)  # [(name, id, asset_type), ...]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("네이버 부동산 주소로 단지 추가")
        self.setMinimumSize(600, 500)
        self._selected_complexes = []
        self._worker_thread = None
        self._worker = None
        self._parsing = False
        self._lookup_generation = 0
        self._parsed_entries = []
        self._setup_ui()
        apply_accessible_names(self)

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        info = QLabel(
            "네이버 부동산에서 단지나 매물 페이지의 주소를 복사해 붙여 넣으세요.\n"
            "한 줄에 하나씩, 여러 개를 한꺼번에 넣을 수 있습니다. 단지 번호만 적어도 됩니다."
        )
        info.setObjectName("hintLabel")
        info.setWordWrap(True)
        layout.addWidget(info)

        self.input_text = QTextBrowser()
        self.input_text.setReadOnly(False)
        self.input_text.setPlaceholderText(
            "예시:\n"
            "https://fin.land.naver.com/map?layer=... (단지·매물을 연 지도 링크)\n"
            "https://fin.land.naver.com/complexes/111515\n"
            "https://new.land.naver.com/complexes/102378\n"
            "https://fin.land.naver.com/articles/2539123450\n"
            "123456\n"
            "789012"
        )
        self.input_text.setAcceptRichText(False)
        layout.addWidget(self.input_text, 2)

        parse_row = QHBoxLayout()
        self.btn_parse = QPushButton("단지 확인하기")
        self.btn_parse.setObjectName("primaryBtn")
        self.btn_parse.clicked.connect(self._parse_urls)
        self.btn_cancel = QPushButton("확인 멈추기")
        self.btn_cancel.setObjectName("secondaryBtn")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_lookup)
        parse_row.addWidget(self.btn_parse)
        parse_row.addWidget(self.btn_cancel)
        parse_row.addStretch()
        layout.addLayout(parse_row)

        self.result_table = QTableWidget()
        self.result_table.setAccessibleName("단지 번호 확인 결과")
        self.result_table.setColumnCount(4)
        self.result_table.setHorizontalHeaderLabels(
            ["", "단지 번호", "단지 이름", "확인 결과"]
        )
        batch_header = self.result_table.horizontalHeader()
        if batch_header is not None:
            batch_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.result_table.setColumnWidth(0, 30)
        self.result_table.setColumnWidth(1, 100)
        self.result_table.setColumnWidth(3, 120)
        layout.addWidget(self.result_table, 3)

        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

        btn_layout = QHBoxLayout()
        self.btn_select_all = QPushButton("전체 선택")
        self.btn_select_all.setObjectName("secondaryBtn")
        self.btn_select_all.clicked.connect(self._select_all)
        self.btn_add = QPushButton("체크한 단지 추가")
        self.btn_add.setObjectName("primaryBtn")
        self.btn_add.clicked.connect(self._add_selected)
        btn_layout.addWidget(self.btn_select_all)
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_add)
        layout.addLayout(btn_layout)

    def _set_parsing_state(self, parsing: bool):
        self._parsing = parsing
        self.btn_parse.setEnabled(not parsing)
        self.btn_cancel.setEnabled(parsing)
        self.btn_add.setEnabled(not parsing)
        self.btn_select_all.setEnabled(not parsing)

    def _prepare_rows(self, results):
        self.result_table.setRowCount(0)
        self._parsed_entries = []
        for entry in results:
            normalized = _NameLookupWorker._normalize_result_entry(entry)
            cid = str(normalized.get("complex_id", "") or "").strip()
            asset_type = (
                str(normalized.get("asset_type", "APT") or "APT").strip().upper()
                or "APT"
            )
            article_id = str(normalized.get("article_id", "") or "").strip()
            self._parsed_entries.append(
                {
                    "complex_id": str(cid),
                    "asset_type": str(asset_type or "APT").strip().upper() or "APT",
                    "article_id": article_id,
                    "url": str(normalized.get("url", "") or ""),
                    "needs_article_lookup": bool(
                        normalized.get("needs_article_lookup")
                    ),
                }
            )
            row = self.result_table.rowCount()
            self.result_table.insertRow(row)

            chk = QCheckBox()
            chk.setChecked(False)
            self.result_table.setCellWidget(row, 0, chk)
            display_id = str(cid or (f"매물 {article_id}" if article_id else ""))
            display_name = (
                f"단지_{cid}"
                if cid
                else (f"매물_{article_id}" if article_id else "단지_")
            )
            status = (
                "매물 단지 역조회 중..."
                if not cid and article_id
                else f"{asset_type} 조회 중..."
            )
            self.result_table.setItem(row, 1, QTableWidgetItem(display_id))
            self.result_table.setItem(row, 2, QTableWidgetItem(display_name))
            self.result_table.setItem(row, 3, QTableWidgetItem(status))

    def _start_lookup_worker(self, results):
        self._cleanup_worker(wait=False)
        self._lookup_generation += 1
        generation = self._lookup_generation

        self._worker_thread = QThread(self)
        self._worker = _NameLookupWorker(results)
        self._worker.moveToThread(self._worker_thread)

        self._worker_thread.started.connect(self._worker.run)
        self._worker.progress.connect(
            lambda *args, lookup_generation=generation: (
                self._on_lookup_progress_for_generation(
                    lookup_generation,
                    *args,
                )
            )
        )
        self._worker.finished.connect(
            lambda *args, lookup_generation=generation: (
                self._on_lookup_finished_for_generation(
                    lookup_generation,
                    *args,
                )
            )
        )
        self._worker.finished.connect(self._worker_thread.quit)
        self._worker_thread.finished.connect(self._worker.deleteLater)
        self._worker_thread.finished.connect(self._worker_thread.deleteLater)

        self._worker_thread.start()

    def _parse_urls(self):
        if self._parsing:
            return

        text = self.input_text.toPlainText()
        if not text.strip():
            QMessageBox.warning(
                self,
                "주소를 붙여 넣어 주세요",
                "네이버 부동산 주소나 단지 번호를 입력해 주세요.",
            )
            return

        results = NaverURLParser.extract_from_text(text)
        if not results:
            QMessageBox.warning(
                self,
                "단지를 찾지 못했습니다",
                "입력한 내용에서 단지를 찾지 못했습니다.\n네이버 부동산 단지·매물 페이지의 주소인지 확인해 주세요.",
            )
            return

        self._prepare_rows(results)
        self.status_label.setText(
            f"단지 {len(results)}곳을 찾았습니다. 이름을 확인하는 중…"
        )
        self._set_parsing_state(True)
        self._start_lookup_worker(results)

    def _cancel_lookup(self):
        if self._worker:
            self._worker.cancel()
        self.btn_cancel.setEnabled(False)
        self.status_label.setText("확인을 멈추는 중입니다…")

    def _on_lookup_progress_for_generation(self, generation, *args):
        if generation != self._lookup_generation:
            return
        self._on_lookup_progress(*args)

    @Slot(int, int, str, str, bool, str, str)
    def _on_lookup_progress(
        self, row, total, cid, name, is_verified, asset_type, status
    ):
        if row < 0 or row >= self.result_table.rowCount():
            return

        chk = self.result_table.cellWidget(row, 0)
        if isinstance(chk, QCheckBox):
            chk.setChecked(is_verified)
        self.result_table.setItem(row, 1, QTableWidgetItem(str(cid)))
        self.result_table.setItem(row, 2, QTableWidgetItem(str(name)))
        asset_token = str(asset_type or "APT").strip().upper() or "APT"
        if asset_token not in {"APT", "VL"}:
            asset_token = "APT"
        if row < len(self._parsed_entries):
            self._parsed_entries[row]["complex_id"] = str(cid or "")
            self._parsed_entries[row]["asset_type"] = asset_token
        status_text = str(status or ("확인됨" if is_verified else "이름 미확인"))
        self.result_table.setItem(
            row, 3, QTableWidgetItem(f"{status_text} ({asset_token})")
        )
        self.status_label.setText(f"이름을 확인하는 중… ({row + 1}/{total})")
        QApplication.processEvents()

    def _on_lookup_finished_for_generation(self, generation, *args):
        if generation != self._lookup_generation:
            return
        self._on_lookup_finished(*args)

    @Slot(int, bool)
    def _on_lookup_finished(self, processed, cancelled):
        self._set_parsing_state(False)
        total = self.result_table.rowCount()
        if cancelled:
            self.status_label.setText(f"확인을 멈췄습니다. ({processed}/{total})")
        else:
            self.status_label.setText(
                f"단지 {processed}곳을 확인했습니다. 추가할 단지를 체크해 주세요."
            )
        self._cleanup_worker(wait=False)

    def _cleanup_worker(self, wait: bool):
        thread = self._worker_thread
        worker = self._worker
        self._worker_thread = None
        self._worker = None
        if worker:
            try:
                worker.cancel()
            except Exception:
                pass
        if thread:
            try:
                thread.quit()
                if wait:
                    thread.wait(2000)
            except Exception:
                pass

    def closeEvent(self, a0):
        event = a0
        if self._parsing:
            self._cancel_lookup()
            self._cleanup_worker(wait=True)
        super().closeEvent(event)

    def _select_all(self):
        for row in range(self.result_table.rowCount()):
            chk = self.result_table.cellWidget(row, 0)
            if isinstance(chk, QCheckBox):
                chk.setChecked(True)

    def _add_selected(self):
        selected = []
        for row in range(self.result_table.rowCount()):
            chk = self.result_table.cellWidget(row, 0)
            if isinstance(chk, QCheckBox) and chk.isChecked():
                cid_item = self.result_table.item(row, 1)
                name_item = self.result_table.item(row, 2)
                if not cid_item or not name_item:
                    continue
                cid_text = cid_item.text().strip()
                if not cid_text.isdigit():
                    continue
                asset_type = "APT"
                if row < len(self._parsed_entries):
                    asset_type = (
                        str(self._parsed_entries[row].get("asset_type", "APT") or "APT")
                        .strip()
                        .upper()
                        or "APT"
                    )
                selected.append((name_item.text(), cid_text, asset_type))

        if selected:
            self._selected_complexes = list(selected)
            self.complexes_added.emit(selected)
            self.accept()
        else:
            QMessageBox.warning(self, "선택 필요", "추가할 단지를 선택하세요.")

    def get_selected_complexes(self):
        return list(self._selected_complexes)

    def get_urls(self):
        urls = []
        for item in self._selected_complexes:
            if isinstance(item, dict):
                cid = str(item.get("cid", item.get("complex_id", "")) or "").strip()
                asset_type = (
                    str(item.get("asset_type", "APT") or "APT").strip().upper() or "APT"
                )
            elif isinstance(item, (list, tuple)):
                cid = str(item[1] if len(item) >= 2 else "" or "").strip()
                asset_type = (
                    str(item[2] if len(item) >= 3 else "APT" or "APT").strip().upper()
                    or "APT"
                )
            else:
                continue
            if cid:
                urls.append(get_complex_url(cid, asset_type=asset_type))
        return urls
