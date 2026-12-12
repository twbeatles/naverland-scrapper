# Project Audit — 추가 기능(E1·E2·E3·E4·E5·V1·E6) 집중 감사

> 감사 일자: 2026-12-12 / 감사 범위: 직전 작업에서 추가한 기능과 그 연결점(기능 구현·런타임 안정성).
> 제품 코드는 수정하지 않고 보고서만 작성했다.
>
> 조치 결과(2026-12-12, 같은 날 후속 작업): 아래 제안 전 항목을 구현했다.
> ISSUE-001·ISSUE-002 수정 + 회귀 테스트, 실행↔이력 묶음 조회·연결 표시,
> 잘린 범위 진단 JSON 기록, 예약 저장 실패 화면 복원, dead code 삭제,
> invalid_filter 실행 경로·백업 왕복·검증 조합 테스트, E6 백그라운드 내보내기(진행률+취소+완료).
> 본문 §4·§5·§7·§9의 해당 항목에 [조치됨]을 표기했다. 전체 회귀 결과는 §3 미확인 영역 해소 후 확정한다.
> 이전 감사(`PROJECT_AUDIT.md` 12-05 1차, `PROJECT_AUDIT_02.md` 12-05 2차, `docs/AUDIT_FIXES_2026-10-18.md` 조치 기록)는 git 이력에 남아 있으며,
> 이 문서는 그 위에 추가된 변경만을 감사한다. 구판과 같은 경로를 인용할 때는 이 파일이 새 기준이다.

## 1. Executive Summary

* 전체 상태: 추가된 7개 항목(E1·E2·E3·E4·E5·V1·E6 계측)은 각자 보호 장치(부분 표시, 빈 결과 무파일, 시그널 순서, 기존 예약 유지, 실패해도 수집 계속, 문서 정합)와
  회귀 테스트(신규 5종 31건)를 갖추고 **안정 범위에 있다**.
* 전체 위험도: **낮음(Low)**. 데이터 유실·파괴 경로, 심각한 보안 결함, 핵심 서비스 광범위 장애에 해당하는 문제를 찾지 못했다.
* 중요한 문제(실제 존재하는 범위): **Low 2건**(E2 빈 ID 행의 순서 뒤섞임, E3/E5 무쓰기 실행의 통계-갱신 표시).
  둘 다 좁은 조건에서만 발생하고 복구 가능하며 우회(재수집·재확인)가 된다.
* 데이터 손상 가능성: **없음에 가깝다**. 모든 쓰기는 매개변수 SQL, `INSERT OR IGNORE`, `status='running'` 조건부 종료,
  백업은 SQLite 온라인 백업(파일 전체 복사)이라 추가 테이블이 자동으로 따라간다. 복원은 필수 테이블 목록에 새 테이블이 없어
  구 백업도 그대로 복원되고, 부족한 테이블은 열 때 `CREATE TABLE IF NOT EXISTS`로 생긴다(재현 테스트 통과).
* 가장 먼저 볼 곳: E2 빈 ID 행 처리, E5 실행-이력 연결 소비 없음(관측 공백), E6 계측 초과에 따른 백그라운드 이전(Phase 4).

## 2. Project Understanding

* 목적: 네이버 부동산(`fin.land` + `new.land`) 매물을 모아 로컬 SQLite에 가격 이력을 쌓고, 변동 추적·예약 수집·Excel/CSV 내보내기를
  주는 Windows 데스크톱 앱(PySide6 Fluent UI). 외부 전송 없음(완전 로컬).
* 실행 흐름: `app_entry.py` → `src/main.py::gui_main` → `src/ui/app.py`(믹스인 분해) →
  `CrawlerTab`/`GeoCrawlerTab`(수집 탭) → `CrawlerThread`(QThread, `src/core/crawler.py` + `crawler_parts/`) →
  Playwright 엔진(`src/core/engines/playwright_parts/`, fin/new.land) 또는 보조 Selenium 엔진 →
  `collection_result.py` 계약 판정 → 스냅샷·이력 DB 쓰기 → 결과 표·대시보드·수집 기록 표시.
* 저장 방식: SQLite 단일 파일(`ComplexDatabase`, `database_parts/` 믹스인). 가격 스냅샷은 대상 교체(delete+insert) 단일 트랜잭션,
  설정은 JSON(`SettingsManager`, 쓰기마다 전체 직렬화+fsync — 12-05 2차 감사의 PERF-001과 동일 구조, 이번 변경은 키 1개 추가로 그대로 둔다).
* 외부 의존성: Playwright(브라우저 수집), Selenium(보조), openpyxl(엑셀), matplotlib(차트), plyer(알림), qfluentwidgets(UI).
  이번 추가분은 네트워크·서브프로세스·신규 의존성을 전혀 쓰지 않는다.
* 추가 기능의 연결점:
  * E1 `fin_markers.py::_fetch_fin_bounded_complexes` → `_mark_geo_incomplete`(스레드 상태) → `scan.py` 저장 보호·`collection_result.snapshot_block_reason`
    → `finish.py` 종료 문구 → `geo_crawler_tab.py` 진단 로그.
  * E2 `io_actions.py::_visible_export_items` → `save_excel/csv/json` → `DataExporter`.
  * E3 `finish.py::_on_crawl_finished` → `data_collected`(앱 공통 갱신) → `status_message`(최종) + `_record_run_finished`(E5).
  * E4 `schedule_config.py`(수집·검증) + `tab_setup.py`(UI) + `schedule_normalize.py`(정규화) → `schedule_run.py`(실행 시 적용·복원).
  * E5 `preflight.py`(시작·종료 기록) + `crawl_history_ops.py`(신규 메서드) + `stats_history.py`(표시).
  * V1 `README.md`·`docs/README.md` 문구, E6 `scripts/perf_export.py` 계측.

## 3. Audit Coverage & Limitations

* 확인한 모듈: 위 연결점 전체(소스 직접 열람), 관련 기존 모듈(`scan.py`, `collection_result.py`, `cards.py`, `card_sync.py`,
  `table_rows.py`, `filters_search.py`, `start_stop.py`, `geo_crawler_tab.py` 수집 시작부, `backup_restore_ops.py`,
  `settings_manager.py`·`settings_sanitize.py`, `managers.py`, `tables.py`).
* 분석 도구: CodeGraph MCP는 이 세션의 도구 목록에 없어 사용하지 못했다(대체: `muse.search` + 파일 직접 열람 +
  재현 프로브 + 테스트 실행). `ruff`(변경 파일 전부 통과), `pyright`(0건), `compileall`(통과).
* 수행한 테스트: 신규 5종 31건 전부 통과, 전체 회귀 `657 passed, 1 failed, 1 skipped`(실패 1건은 변경 전 원본에서도
  똑같이 실패하는 기존 불안정 테스트 `test_url_batch_dialog_unverified_defaults_unchecked` — 회귀 아님),
  E2 빈 URL 경계 프로브(불일치 재현), E1·E4·E5 기존/신규 테스트 교차 확인, 백업 방식 코드 확인 + E5 레거시 DB 마이그레이션 테스트.
* 미확인 영역: 실제 네트워크 수집(외부 호출 금지 원칙 준수), 밤샘 예약 실운전, Python 3.11 실행(기기에 없음),
  Qt 대화형 내보내기 손동작, 5만 건 초과·장시간 실행.
  (2026-12-12 갱신: v15.16에서 Python 3.15를 단일 기준으로 못박았다. 3.11 실행 검증 대신 3.15 선언으로 정리했다.
  3.11 지원이 필요하면 별도 검증 뒤 문서를 되돌린다.)

## 4. Findings

### [ISSUE-001] 빈 ID 행이 섞이면 보이는 목록과 다른 항목이 저장될 수 있다 — [조치됨]

* 위치: `src/ui/widgets/crawler_tab_parts/io_actions.py:64` `_visible_export_items` (URL 빈 문자열 큐)
* 심각도 및 우선순위: **Low** / 수정 우선순위 2위
* 신뢰도: **Confirmed** — 아래 실행 경로를 headless 프로브로 재현했다(출력 `exported: ['A']`, 보이는 행은 B).
* 문제 및 발생 조건: 매물 ID가 비어 URL이 ""인 행이 2개 이상이고, 정렬·검색으로 화면 순서가 바뀌거나 일부가 숨겨진 뒤
  보이는 목록을 저장하면, 순서 기반 매칭(`lookup[""]` 큐에서 앞에서부터 꺼냄)이 화면의 특정 행이 아니라
  원본 앞쪽 항목을 꺼낸다. 재현 입력: 원본 `[A, B]`(둘 다 빈 URL) + 화면 순서 `[B행, A행]` + A행 숨김 →
  보이는 행은 B인데 저장되는 것은 A.
* 실제 영향: 저장 파일의 집합은 맞지만(같은 multiset) 행-항목 대응이 어긋날 수 있다. 빈 ID 행 자체가 드물고
  정렬·숨김·저장이 겹쳐야 하므로 실무 노출은 낮다. URL이 있는 행(정상 경로)은 키 매칭이라 영향이 없다.
* 코드·테스트 근거: 큐 구성 `lookup.setdefault(str(url or ""), [])` + `matched.pop(0)`; 매칭 실패 행은 건너뜀(올바름)이나
  빈 URL 행끼리는 구분자가 없어 순서에만 의존한다. 신규 `tests/test_visible_export.py` 6건은 빈 URL 순서 매칭·전체 숨김·
  중복 URL·카드 모드를 고정했으나, 숨김+빈 URL 조합은 다루지 않는다.
* 반증 검토 및 보호 장치: URL 있는 중복 행은 같은 매물(키가 단지·매물 ID에서 파생)이라 꺼내는 순서가 바뀌어도 같은 항목이다.
  상위 호출자(`_export_items_for_scope("raw")`)는 원본 그대로라 영향이 없다. 프레임워크·DB 차원의 보호 장치는 해당 없고,
  순수 UI-내보내기 로직 문제다.
* 호출 관계 및 영향 범위: `save_excel/save_csv/save_json` → `_export_items_for_scope("visible")` → 본 함수.
  DB·수집·예약에는 닿지 않는다.
* 권장 수정 방향: 빈 URL 행에는 순서 큐 대신 행 페이로드(`_row_payload_cache`)를 쓰거나, 빈 URL 행이 2개 이상이면
  저장 전에 "일부 행을 구분할 수 없어 화면 순서대로 저장합니다" 수준의 안내를 남긴다. 전자가 정확하고 후자가 싸다.
* 조치 내용: URL 행은 URL 키, 빈 URL 행은 화면 표시 6종(단지명·거래유형·자산유형·층/방향·타입/특징·수집시각) 지문으로
  맞추게 바꿨다(`io_actions.py` `_export_identity_key_for_item/_for_row`). 정렬·숨김에 흔들리지 않고 수집 데이터는
  저장 시점의 최신 값을 그대로 쓴다(행 스냅샷을 저장하지 않아 즐겨찾기 현행성이 유지된다).
* 회귀 테스트: 입력 `원본 [A(""), B("")]` + 화면 `[B행, A행]` + A행 숨김 → 기대 출력 `[B]`.
  수정 전 코드는 `[A]`를 내보내 실패했다(위 프로브와 동일 조건). `tests/test_visible_export.py` 8건 통과.

### [ISSUE-002] 쓰지 않은 실행도 실행 기록에 「통계 갱신」으로 남는다 — [조치됨]

* 위치: `src/ui/widgets/crawler_tab_parts/crawl_control_parts/finish.py` (`snapshot_written` 플래그) +
  `src/core/database_parts/crawl_snapshot_parts/crawl_history_ops.py:235` `finish_collection_run`
* 심각도 및 우선순위: **Low** / 수정 우선순위 3위
* 신뢰도: **Confirmed** — 구체적인 실행 경로로 확인(테스트 실행은 미수행, 코드 경로 확정).
* 문제 및 발생 조건: `collection_results`가 비어 교체 대상이 없고 수집 항목도 없을 때,
  `_save_price_snapshots`는 `snapshot_worker.py:22-23`에서 `return 0`으로 끝난다(아무것도 쓰지 않음).
  그런데 `finish.py`는 `else` 분기(차단 사유 없음 + 예외 없음)를 통과했다는 이유만으로 `snapshot_written=True`를 세워
  `_record_run_finished(stats_updated=True)`를 기록한다. 즉 「0건을 확정하고 끝난 실행」이 「통계를 갱신한 실행」으로 표시된다.
* 실제 영향: 실행 기록 표의 「통계」 칸이 실제와 다르게 「갱신」으로 보인다. 가격 데이터 자체는 건드리지 않으므로
  손상은 없고, 표시 정확도 문제다. 차단 사유가 있는 경우·예외가 난 경우는 정상(유지/실패)이라 영향이 없다.
* 코드·테스트 근거: `finish.py`의 `snapshot_written = True`는 `try` 블록 성공 뒤 무조건이며, 내부 조기 반환(`return 0`)을
  구분하지 않는다. `finish_collection_run`은 전달된 값을 그대로 저장한다. 기존 `test_collection_integrity`·
  신규 `test_collection_runs`는 이 분기(빈 결과+빈 대상+차단 없음)를 검증하지 않는다.
* 반증 검토 및 보호 장치: 대상이 비지 않은 확정 0건(replace_targets 존재)은 실제로 `replace` 쓰기가 일어나므로
  「갱신」이 맞다. 문제는 대상까지 비어 조기 반환한 경우로 한정된다. 스냅샷 본체의 부분 쓰기 부족은
  `RuntimeError`로 승격되어 `snapshot_save_failed`가 되므로 별도 보호가 있다.
* 호출 관계 및 영향 범위: 종료 핸들러 → 실행 기록 1행. 대시보드·스냅샷·예약 로직에는 닿지 않는다.
* 권장 수정 방향: `_save_price_snapshots`가 실제 쓰기 여부를 돌려주게 하거나(예: `(saved, wrote)`),
  `finish.py`에서 `items`·`targets` 존재 여부를 함께 보고 `snapshot_written`을 정한다.
  예: `snapshot_written = bool(items or targets)` 수준이면 조기 반환 분기가 걸러진다.
* 조치 내용: 후자 방식으로 바꿨다(`finish.py`: `snapshot_written = bool(replace_targets or data)`).
  `test_crawl_preflight.py`에 빈 실행 종료 시 `stats_updated=False` 회귀를 추가했다.
* 회귀 테스트: 입력 `data=[]` + `collection_results=[]` + 필터 off + 중단 아님 → 기대 `stats_updated=False`,
  상태 문구는 기존 확정 0건 문구 유지. 현재 코드는 `True`를 기록해 실패한다.

## 5. Potential Functional Gaps

* 확인된 공백 — 실행↔이력 연결의 소비자 없음: `crawl_history.diagnostics_json.run_id`와 `collection_runs.run_id`는 같은 값이다
  (스레드 생성 뒤 탭 ID로 덮어써서 연결됨, `preflight.py:221` + `history_alerts.py:100`).
  그러나 run_id로 기존 이력을 묶어 보여주는 조회·화면이 없다. "어떤 단지가 빠졌는지"는 여전히 수집 기록 표에서 수동으로 찾는다.
  계획(E5)의 "기존 이력은 JSON의 실행 ID가 있을 때만 연결" 중 저장 쪽만 된 상태다. 데이터는 준비되어 있어 후속이 싸다.
  → [조치됨] `get_crawl_history_for_run(run_id)` 추가 + 실행 기록 행 더블클릭 시 연결 건수 안내.
* 확인된 공백 — 잘린 범위 목록은 메모리 전용: `geo_truncated_scopes`(최대 20개, `fin_markers.py:147`)는 스레드 stats에만 있고
  `_build_stats_payload` 선정 키에 없어 진단 JSON·실행 기록에 남지 않는다. 앱을 닫으면 사라진다.
  당장은 종료 메시지와 진단 로그로 충분하나, 재시작 뒤 분석에는 못 쓴다.
  → [조치됨] 진단 JSON에 `geo_truncated_scope_count`·`geo_truncated_scopes`를 추가 기록한다.
* 확인된 공백 — E6 임계값 초과, 구현은 미착수: 합성 1만 건 엑셀 약 12~15초·JSON 약 1초로 계획의 500ms 기준을 넘는다
  (`scripts/perf_export.py` 실측). 범위 결정(Phase 1+2는 계측까지)에 따라 백그라운드 이전은 Phase 4로 미뤘다.
  1천 건 엑셀도 약 1.1초라 소규모 저장에서도 UI가 멈춘다.
  → [조치됨] 1천 건 초과 저장을 워커 스레드로 옮겼다(진행률·취소·완료 알림, 종료 대기 포함). `export_worker.py` 신규.
* 가능성 높은 공백 — 예약 조건 저장 실패 시 다른 항목도 함께 유실: `_save_schedule_config`가 전용 조건 검증에 실패하면
  시간·묶음 변경까지 통째로 저장하지 않는다(기존 지리 자산 검증과 같은 패턴). 의도된 엄격함이나, 사용자는 시간을 바꾼 것으로
  알고 있는데 조건 오류로 저장이 안 된 것을 상태바 한 줄로만 알 수 있다.
* 검증 필요 가설 — Python 3.11 실행: 새 코드는 3.12 전용 문법이 없고(`ruff`·`pyright` 통과, `zip(strict=True)`는 3.10+),
  CI는 3.15만 검증한다. 3.11 인터프리터가 없어 실행 검증은 못 했다. README 뱃지의 3.11+ 표기와 CI 실측(3.15)의 간극은
  이전부터 있던 것으로, 이번 변경이 넓히지도 좁히지도 않았다.
  → [해소됨] v15.16에서 3.15 단일 기준으로 선언을 정리했다(`pyright` 3.15, `ruff` py315, 문서·셋업 스크립트).
  3.11 지원은 더 이상 주장하지 않는다.
* 정리 메모(결함 아님): `_scheduled_trade_types_selected`(`schedule_run.py:91`)는 E4 이후 호출자가 없어 죽은 코드다.
  삭제해도 되지만 동작 영향이 없으므로 구조 정리 때 함께 처리한다.
  → [조치됨] 호출자 없음을 재확인하고 삭제했다. 저장 실패 시 화면 복원(`_hydrate_schedule_widgets`)도 함께 넣었다.

## 6. Documentation Mismatches

* `PROJECT_ENHANCEMENT_PLAN.md`의 파일·행 인용(`io_actions.py#L64` 등)이 구현 반영 뒤 어긋났다.
  내용은 유효하나 행 번호가 현재 코드와 다르다. 계획 문서는 동결본으로 두고 후속에서 링크로 잇는 것이 저장소 관례(`docs/README.md`)이므로,
  불일치 자체는 용인하되 행 번호 인용은 갱신하지 않는다.
* V1 수정 뒤 남은 간극 1건: README 뱃지·문구의 "Python 3.11 이상"은 실행 검증 없이 유지된다(위 가설과 동일).
  지원 범위를 바꾸는 제품 결정이라 감사에서 임의로 고치지 않았다.
  → [해소됨] v15.16에서 사용자가 3.15 단일화를 명시 지시했고, README·`pyright`·`ruff`·셋업 스크립트에 반영했다.
* 새로 생긴 UI 문구(예약 전용 조건, 실행 기록 「종료 미확인」)는 README에 반영됐다. 메뉴 라벨
  ("엑셀로 저장 (지금 보이는 목록)" / "수집한 전체 원본 저장")과 README 표현이 일치함을 코드로 확인했다.

## 7. Recommended Fix Plan

* 즉시 수정(작게, 의존 없음): ISSUE-001(빈 URL 행 페이로드 사용 또는 안내) → ISSUE-002(`snapshot_written` 조건 강화).
  둘 다 해당 파일·테스트만 건드리며, E2·E5 기존 테스트와 함께 돌린다.
* 안정성 개선(중간): 실행↔이력 묶음 조회 1개(`get_crawl_history_for_run(run_id)`) 추가 + 실행 기록 행에서 연결 표시 →
  백업→복원 왕복 테스트에 `collection_runs` 포함(현재는 코드상 전체 복사로 안전하나 실행 검증 없음) →
  `invalid_filter` 슬롯 건너뜀 실행 경로 테스트(현재 단위 검증만 있음).
* 구조 개선(크게, Phase 4): E6 백그라운드 내보내기(진행률+취소+완료 알림). 1만 건 엑셀 10초대가 동기 UI 스레드에 있어
  체감 개선이 가장 크다. 그 전에 1천 건 엑셀 1.1초가 정상인지 프로파일 1회 권장.
* 순서: 즉시 2건 → 안정성 3건 → 구조 1건. 난이도는 즉시(낮음), 안정성(낮음~중간), 구조(중간)이다.
* 진행 상태(2026-12-12): 위 전 항목을 같은 날 구현했다. 즉시 2건(지문 키·무쓰기 표시) + 안정성(묶음 조회·표시,
  잘린 범위 진단 기록, 백업 왕복·invalid_filter·검증 조합 테스트, dead code 삭제, 저장 실패 화면 복원) + 구조(E6 워커).
  남은 것은 전체 회귀 확정이다(3.11 검증 항목은 3.15 단일화로 닫혔다).

## 8. Test Recommendations

* 단위(추가): ISSUE-001·ISSUE-002 회귀(§4의 기대 결과 그대로), `validate_schedule_conditions` 월세 deposit/rent 뒤바뀜 조합,
  `summarize_schedule_conditions` 전체 수집/필터 유지 문구.
* 통합(추가): 종료 핸들러→`collection_runs` 1행(성공·부분·중단·실패·무쓰기 확정 0건 5경로), 예약 explicit 실행에서
  스레드 투입값=저장 조건·수동 화면 복원(묶음 모드는 있음, 지도 모드 거래·필터 복원 추가),
  `invalid_filter` 슬롯 기록+재시도 없음.
* E2E(권장): 보이는 목록 저장→파일 내용 비교(검색 0건·정렬·묶음 on/off·카드 전환), 예약→다음 날 실행 기록 「예약/성공」 확인.
  단, 외부 네트워크·운영 DB를 건드리지 않는 합성·임시 DB 원칙 유지.
* 동시성: 예약 타이머와 수동 시작 경합은 `crawl_lock` 기존 테스트로 커버됨. 추가분 중 스레드 경계는
  `_record_run_started`(GUI 스레드, 스레드 생성 직후 id 덮어쓰기)와 `_mark_geo_incomplete`(수집 스레드, GIL+리스트 append라 안전)뿐이라
  별도 레이스 테스트는 불필요로 본다.
* 플랫폼: v15.16에서 3.15 단일 기준으로 정리했으므로 3.11 실행 검증 항목은 닫혔다.
  Windows ARM64 `cryptography` 분리 핀은 기존 이슈로 이번 범위 밖.
* 불안정 테스트: `test_url_batch_dialog_unverified_defaults_unchecked`는 변경 전후 동일 실패(계획 §6.3 기재와 일치).
  이번 추가분과 무관하므로 고치지 않았고, 수정 시에는 모의 보조 조회가 이름을 반환하는 경로부터 고정한다.

## 9. Final Assessment

* 기능 정확성: 추가분은 계획의 완료 기준(부분 표시·빈 결과 무파일·상태 일치·기존 예약 유지·실행 기록·문서 정합·계측)을
  충족한다. 어긋난 곳은 Low 2건(§4)으로 한정되며, 핵심 수집·DB·예약 로직의 정확성은 기존 테스트 657건 통과로 뒷받침된다.
* 안정성: 스레드·락·타이머 경계를 건드리지 않았고, 실패 주입점마다 수집 계속(try/except + 조기 반환)이 있다.
  예약 실행의 팝업 경로는 기존 검증(거래·대상·범위)을 유지·확장했으므로 무인 실행이 새로 막힐 가능성은 낮다.
* 데이터 무결성: 매개변수 SQL·조건부 종료·전체 복사 백업·레거시 자동 마이그레이션(테스트 통과)으로 손상 경로를 찾지 못했다.
* 오류 복구: 중단·부분·실패·종료 미확인이 상태·기록·표시에 각각 남는다. 다만 무쓰기 실행의 「갱신」 표시(ISSUE-002)와
  이력 묶음 조회 부재(§5 공백)는 복구 판단 재료를 약하게 한다.
* 호환성: 3.11 문법 위반 없음. 실행 검증은 3.14/3.15(테스트)·CI 3.15까지이며 3.11은 미확인으로 남는다.
  → v15.16에서 3.15 단일 기준으로 정리했다.
* 테스트 신뢰도: 신규 31건 포함 657건 통과, 실패 1건은 기존 불안정과 동일. 다만 종료→기록 통합, 지도 explicit 복원,
  백업 왕복은 검증 공백(§8)으로 남는다.
* 가장 먼저 수정할 문제: (1) ISSUE-001 빈 URL 행 저장 대응, (2) ISSUE-002 무쓰기 실행의 통계 표시,
  (3) 실행↔이력 묶음 조회 추가(§5 첫 공백 — 디버깅 시간을 직접 줄인다).
  → 2026-12-12에 (1)(2)(3) 모두 조치했다. 다음은 전체 회귀 확정과 E6 대량 저장의 실사용 확인이 남는다.

