# Project Audit — naverland-scrapper

> 감사 일자: 2026-12-05 / 감사 범위: 기능 구현·런타임 안정성 / 코드 수정 없음(리포트만 작성).
> 이전 감사 파일(`PROJECT_AUDIT.md`)이 같은 경로에 존재했으나, 이번 one-shot 감사를 위해 새로 작성했다.
> 이전 감사 후속 조치 기록은 `docs/AUDIT_FIXES_2026-10-18.md`에 있으며, 본 리포트는 그 위에서 현재 코드를 재확인한 결과다.

## 1. Executive Summary

* 프로젝트 전체 상태: 핵심 수집→판정→저장 경로에 이미 다층 보호(완전/부분 수집 구분, 관측 갱신-소멸 분리, 스냅샷 단일 트랜잭션, 백업/복원 롤백, 원자적 파일 쓰기)가 들어 있어 **안정화 단계**에 있다. 이전 감사 지적(부분 수집의 소멸 오판, 캐시 오염, 중단 실행의 통계 교체 등)은 코드와 회귀 테스트로 수정된 것을 확인했다.
* 전체 위험도: **중간(Medium)**. 데이터 손상 경로로 이어지는 확정적 결함은 발견하지 못했다. 남은 것은 예약 실패 재시도 정책, 환경 변수 경로 검증, 특정 플랫폼 설치 핀 같은 **복구 가능하거나 조건부인 문제**다.
* 가장 중요한 문제 3개:
  1. [ISSUE-001](#issue-001-예약-실패-슬롯-미기록으로-catch-up-윈도우-내-반복-재시도) — 예약 시작 실패 시 슬롯이 기록되지 않아 10분 catch-up 윈도우 동안 매 틱 재시도한다(Medium/Likely).
  2. [ISSUE-002](#issue-002-naverland_data_dir-미검증으로-잘못된-데이터-위치에-쓰기) — 환경 변수 값을 검증·정규화하지 않아 엉뚱한 위치에 DB/설정이 생길 수 있다(Medium/Likely).
  3. [ISSUE-003](#issue-003-cryptography-핀-5002가-현재-검증-환경windows-arm64에-설치-불가) — 요구 하한이 이 머신에 설치되지 않아 `requirements.txt` 그대로 설치가 막힌다(Medium/Likely).
* 데이터 손상/유실 가능성 여부: **현재 코드 경로상 직접적인 손상 가능성은 낮다.** 스냅샷 delete+insert 단일 트랜잭션, 복원 전 integrity_check·사전 백업·원자 교체, 내보내기 원자 교체, 설정/캐시 원자 쓰기+손상 복구를 각각 확인했다. 잔존 리스크는 잘못된 데이터 위치(ISSUE-002)나 설치 불가(ISSUE-003) 같은 **운영 측면**에 있다.
* 가장 먼저 수정해야 할 영역: **예약 실행 정책**(`src/ui/app_parts/stats_schedule_parts/schedule_run.py`) — 실패 슬롯 기록/백오프를 먼저 정리하고, 다음으로 **경로 부트스트랩 검증**(`src/utils/paths.py`), 그 다음 **의존성 핀**(설치 가능성) 순이다.

## 2. Project Understanding

* 프로젝트 목적: 네이버 부동산(신규 `fin.land` + 구 `new.land`) 매물을 수집해 로컬 SQLite에 가격 이력을 쌓고, 변동 추적·예약 수집·Excel/CSV 내보내기를 제공하는 Windows 데스크톱 도구(PySide6 Fluent UI). 외부 서버 전송 없음(완전 로컬).
* 주요 entrypoint
  * `app_entry.py::main` — `bootstrap_runtime_paths()` → `--preflight` / `--live-smoke` / GUI(`src/main.py::gui_main`) 분기. `--apply-update`는 업데이트 헬퍼 진입점.
  * GUI 루트: `src/ui/app.py`(믹스인 분해: `app_parts/` — lifecycle, db_maintenance, settings_preset, stats_schedule 등).
  * 수집 탭: `src/ui/widgets/crawler_tab.py`(CrawlerTab) + `geo_crawler_tab.py`(GeoCrawlerTab 상속).
* 핵심 모듈
  * 수집 엔진: `src/core/crawler.py`(CrawlerThread=QThread) + `crawler_parts/`(state_runtime, history_alerts, selenium_flow, dom_scroll_parse) + `engines/playwright_parts/`(complex_mode: article_api/fin_api/response_capture/detail_enrichment, geo_mode, runtime) + `engines/selenium_engine.py`(보조).
  * 계약/완전성: `src/core/services/collection_result.py`(`CollectionResult`, `result_is_complete`, `snapshot_block_reason`), `response_capture.py`, `article_api.py`.
  * DB: `src/core/database.py`(ComplexDatabase, 믹스인 재바인딩) + `database_parts/`(pool, schema, crawl_snapshot_parts, backup_restore_ops, coercion/recovery).
  * 설정/경로/캐시: `src/core/managers_parts/settings_manager.py`, `src/utils/paths.py`, `src/core/cache.py`, `src/utils/json_store.py`.
  * 내보내기: `src/core/export.py`(DataExporter, 원자 교체+스프레드시트 살균).
  * 예약: `src/ui/app_parts/stats_schedule_parts/schedule_run.py` + `schedule_config.py`.
  * 업데이트: `src/utils/update_manifest.py`(Ed25519 검증) + `update_installer.py`(원자 교체+preflight+롤백).
* 데이터 저장 방식: `data/complexes.db`(SQLite, WAL, busy_timeout 30s, 5커넥션 풀) + `settings.json`/`crawl_cache.json` 등 JSON. 날짜 기준은 DB `CURRENT_DATE`와 일치하는 **UTC**(KST 00:00–08:59는 전날). 예약 시각은 PC 로컬 wall clock.
* 외부 의존성: Playwright(Chromium)+Selenium(보조)·PySide6-Fluent-Widgets·openpyxl·matplotlib·cryptography 등. 네트워크 상대는 네이버 부동산 API/페이지뿐, 키·인증 없음.
* 핵심 실행 흐름
  * 단지 수집: `CrawlerTab.start_crawling → CrawlLock.try_acquire → CrawlerThread → Playwright article API(fast-path)/fin API/상세 보강 → _process_raw_items(관측 갱신→필터→이력 풍부화) → _finalize_disappeared_articles → 스냅샷 단일 트랜잭션 → Result/오류 처리`.
  * 예약 수집: `schedule_timer → _check_schedule(시간·catch-up·slot) → _run_scheduled(락 확인→작업 적재→start_crawling→_mark_schedule_run_started)`.
  * DB 복원: `DB 백업 메뉴 → _shutdown_active_crawlers → pool.close_all(force_after_timeout=False) → integrity_check → 사전 백업 → os.replace 원자 교체 → 재검증/롤백`.
  * 내보내기: `io_actions → DataExporter.export_* → _atomic_target(tmp 기록→os.replace) → 성공/실패 결과`.
  * 업데이트: `매니페스트 서명 검증 → 크기·SHA256 스트리밍 검증 → 헬퍼 복사 → --apply-update(원자 교체→preflight→실패 시 롤백)`.

## 3. Audit Coverage & Limitations

* 실제 확인한 주요 모듈: `app_entry.py`, `crawler.py`+`crawler_parts`(state_runtime/history_alerts/selenium_flow), `playwright_parts`(article_api/fin_api/response_capture/runtime), `services/collection_result.py`, `database.py`+`database_parts`(pool/backup_restore/price_snapshot_write/query/coercion), `cache.py`, `export.py`, `paths.py`, `json_store.py`, `settings_manager.py`, `retry_handler.py`, `update_manifest.py`+`update_installer.py`, `crawl_lock.py`, `schedule_run.py`+`schedule_config.py`, `lifecycle_parts/shutdown.py`, `db_maintenance.py`, `crawl_control_parts`(start_stop/tasks/dialogs), `parser_parts/url_extract.py`, `requirements.txt`/CI/`conftest.py`.
* CodeGraph로 분석한 호출 관계(인덱스가 v1.6.4로 낡았다는 경고를 받았고, `schedule_timer` 등 일부 심볼은 미인덱스였다):
  1. `app_entry main entrypoint gui_main crawl flow crawler database export`
  2. `CrawlerThread start stop shutdown_crawl crawl_lock schedule_timer reservation scheduler retry timeout`
  3. `database backup restore transaction commit rollback backup_database ComplexDatabase paths NAVERLAND_DATA_DIR`
  4. `export Excel CSV openpyxl DataExporter path traversal injection settings json_store`
  5. `price snapshot disappearance partial collection ... scheduler reservation catch-up`
  6. `RetryHandler timeout retry 429 rate limit ... update_installer apply_update subprocess shell`
  7. `complex_id validation URL parsing article_id input validation add_task normalize XSS CSV formula sanitize`
  8. `CATCHUP_WINDOW`(보완 검색) — `SCHEDULE_CATCHUP_WINDOW_MINUTES = 10` 확인.
* 실행한 테스트(모두 이 세션에서 직접 실행, 격리 `conftest.py` 적용):
  * `pytest tests/test_crawl_lock.py tests/test_retry_handler.py tests/test_export_module.py tests/test_managers_cache.py` → **32 passed**(1.19s).
  * `pytest tests/test_collection_integrity.py tests/test_database_engine_extensions.py tests/test_audit_fixes.py` → **58 passed, 25 subtests passed**(7.44s).
  * `NAVERLAND_DATA_DIR=$env:TEMP\naverland-audit-probe app_entry.py --preflight` → **exit 0**(pure Python fallback, rust_ports 0/4).
  * `cryptography.__version__` → **46.0.3**(요구 `>=50.0.2` 미달, ISSUE-003 근거).
* 확인하지 못한 환경/외부 서비스: 실제 네이버 사이트 대상 수집·대량 크롤링·차단(429) 실측, `--live-smoke`, 패키징 EXE(PyInstaller) 동작, Windows x64/Linux/macOS 실기, 장시간 예약 대기·절전/재부팅 복구, 동시성 장시간 부하.
* CodeGraph·분석상의 한계: 인덱스 구버전 경고로 일부 관계가 누락될 수 있어 핵심 경로는 `read_file`·`search`로 재확인했다. `mcp__rea` 등 바이너리 분석 도구는 소스 감사에 사용하지 않았다.

## 4. High-Risk Issues

> 본 절에는 코드 근거가 강하거나 직접 확인한 항목만 둔다. 반증된 가설(재시도 경로 취소 불가 의심→`cancel_checker=self._should_stop` 전달 확인으로 기각, 백업 중 크롤 쓰기→SQLite 온라인 백업 일관성으로 기각, SQL 인자화→`database_parts`에 f-string SQL 없음으로 기각, 로그 전화번호 유출→해당 패턴 없음으로 기각)은 제외한다.

### ISSUE-001 예약 실패 슬롯 미기록으로 catch-up 윈도우 내 반복 재시도

* **위치:** `src/ui/app_parts/stats_schedule_parts/schedule_run.py` :: `_check_schedule`, `_run_scheduled` / `src/ui/app_parts/stats_schedule_parts/schedule_config.py` :: `_remember_schedule_skip` / `src/ui/app_parts/stats_schedule.py:44`(`SCHEDULE_CATCHUP_WINDOW_MINUTES = 10`)
* **우선순위:** Medium / **신뢰도:** Likely
* **문제:** `_run_scheduled`의 실패 경로(busy·주택 종류 미선택·묶음 없음·대기 작업 없음·`start_crawling` 실패)는 `_remember_schedule_skip`(상태바 문구+중복 알림 억제)만 호출하고 `last_run_slot`을 기록하지 않는다. 슬롯 기록은 `_mark_schedule_run_started`(성공 시에만 호출)가 담당하므로, catch-up 윈도우(10분) 안의 다음 타이머 틱마다 같은 슬롯을 다시 시도한다.
* **발생 조건:** 예약 시각+10분 안에 (a) 다른 수집이 실행 중이거나 (b) 묶음이 비었거나 (c) 시작 검증이 실패하는 상태가 지속될 때.
* **영향:** 중복 동시 실행 자체는 `CrawlLock`이 막지만, 틱마다 묶음 재적재·시작 시도를 반복해 로그/상태 메시지가 쌓이고, `start_crawling` 실패 경로의 `QMessageBox`(빈 목록·거래 종류 없음 등)가 무인 예약 시간에 팝업될 수 있다.
* **근거:** `_check_schedule` 99–105행은 `last_run_slot` 일치 시에만 중단하고, `_run_scheduled` 124–130·139–145·169–174·201–208·213행의 모든 실패 `return False`가 슬롯을 기록하지 않음을 전수 확인했다. 성공 경로(161–164·209–212행)만 `_mark_schedule_run_started`를 호출한다.
* **반증 확인:** `CrawlLock.try_acquire`+`is_held` 이중 검사로 동시 실행은 불가하고, `_remember_schedule_skip`이 동일 `(slot, reason)` 알림 반복은 억제한다. 그러나 재시도 자체는 막지 못한다.
* **호출/영향 범위:** CodeGraph `schedule_run` 호출 관계 + `CrawlerTabStartStopMixin.start_crawling` → `_normalize_task_table` → `QMessageBox` 경로. 영향 모듈: 예약 수집 전체, 수집 탭 작업 목록(실패 시 `_restore_crawler_tasks`로 복원되므로 목록 자체는 안전).
* **권장 수정 방향:** 실패 슬롯도 원인별로 기록하되 재시도 정책 분리 — `busy`(일시적)는 슬롯 미기록+지수 백오프, `missing_group`/`no_target`/검증 실패(지속적)는 슬롯 기록 후 다음 날로 넘긴다. 무인 경로에서는 `QMessageBox` 대신 상태 로그만 남긴다.
* **필요한 회귀 테스트:** (Integration) 빈 묶음 예약 슬롯에서 `_check_schedule` 2회 연속 호출 → `start_crawling` 호출 1회·DB 읽기 외 쓰기 없음·대화상자 없음. (Unit) `busy` 시 슬롯 미기록, `no_target` 시 슬롯 기록을 각각 단언.

### ISSUE-002 NAVERLAND_DATA_DIR 미검증으로 잘못된 데이터 위치에 쓰기

* **위치:** `src/utils/paths.py` :: `apply_runtime_path_overrides_from_env`, `configure_paths` / 진입점 `app_entry.py::main` → `bootstrap_runtime_paths`
* **우선순위:** Medium / **신뢰도:** Likely
* **문제:** 환경 변수 값을 그대로 `Path(raw)`로 받아 정규화(`resolve`)·존재/디렉터리 여부·쓰기 가능 검사를 하지 않는다. 상대경로면 프로세스 CWD에 따라 DB/설정/캐시 위치가 달라지고, 파일 경로·존재하지 않는 루트면 `ensure_directories`가 로그만 남기고 계속 진행해 이후 DB 풀 생성·JSON 쓰기에서 실패한다.
* **발생 조건:** `NAVERLAND_DATA_DIR`에 오타·상대경로·파일 경로·권한 없는 경로를 지정하고 실행할 때. 현실적이다(README가 이 변수를 공식 안내하므로).
* **영향:** 데이터 분산(어느 DB가 진짜인지 모름)·수집 이력·예약 설정이 엉뚱한 곳에 저장. `ensure_directories` 실패는 치명 로그 후에도 부팅을 계속하므로 늦은 실패가 된다.
* **근거:** `paths.py` 122–134행을 전수 확인 — `raw.strip()` 비어있음 검사만 있고 검증 없음. `ensure_directories` 232–239행은 예외를 잡아 로그만 남긴다.
* **반증 확인:** 기본값(미설정 시 프로젝트 루트·Frozen 런타임별 고정 경로)은 절대경로라 안전하고, `configure_paths`는 테스트 격리에 정상 사용된다. 문제는 외부 입력(환경 변수) 경로만이다.
* **호출/영향 범위:** `bootstrap_runtime_paths` → `get_data_dir/get_db_path/get_settings_path/...` → `ConnectionPool(DB_PATH)`, `SettingsManager`, `CrawlCache` 전역. 영향 모듈: 저장 전부.
* **권장 수정 방향:** `configure_paths`에서 `Path(raw).expanduser().resolve()` 후 `is_dir`(없으면 생성 시도, 실패 시 부팅 중단+명확한 메시지). preflight에 경로 검증 항목 추가.
* **필요한 회귀 테스트:** (Unit) 상대경로·파일 경로·읽기 전용 경로 입력 시 `configure_paths`가 `ValueError`/`OSError`를 즉시 발생. (Integration) 잘못된 값으로 `--preflight` 실행 시 exit 1과 안내 메시지.

### ISSUE-003 cryptography 핀 50.0.2가 현재 검증 환경(Windows ARM64)에 설치 불가

* **위치:** `requirements.txt`(`cryptography>=50.0.2`) / 사용처 `src/utils/update_manifest.py`(Ed25519), `src/utils/update_installer.py`
* **우선순위:** Medium / **신뢰도:** Likely(근거 강함)
* **문제:** 이 머신(Windows ARM64, Python 3.15)의 설치된 버전은 **46.0.3**(직접 확인)으로 요구 하한에 미달하고, 이전 후속 기록(`docs/AUDIT_FIXES_2026-10-18.md` §로컬 검증 환경)에 ARM64 wheel 부재+maturin 빌드 실패가 기록되어 있다. 즉 `requirements.txt` 그대로는 이 플랫폼에서 신규 설치가 막힌다.
* **발생 조건:** Windows ARM64(및 wheel이 없는 조합)에서 `pip install -r requirements.txt` 실행 시.
* **영향:** 설치 단계 차단. 앱 로직 결함은 아니며 CI(`windows-latest`=x64)에는 영향 없으나, 해당 플랫폼 사용자는 업데이트 서명 검증 경로를 포함한 전체 설치를 진행할 수 없다.
* **근거:** (1) 이 세션에서 `cryptography.__version__` → `46.0.3` 직접 확인. (2) 저장소 자체 문서에 설치 실패 경위와 버전 고정 유지 사유 기록. 사용처는 서명 검증뿐이라 구버전에서도 API는 동작하나, 핀과 실환경이 어긋난 상태다.
* **반증 확인:** 감사 제약상 재설치를 시도하지 않아(불필요한 의존성 설치 금지) 실패 로그를 재현하지는 않았다. 그러나 버전 미달 사실과 저장소 기록이 일치하므로 설치 차단은 강하게 추정된다. x64 CI 통과와 혼동하지 않았다.
* **호출/영향 범위:** `requirements.txt` → 설치 전체. 영향 모듈: 없음(런타임 코드 문제가 아님).
* **권장 수정 방향:** ARM64용 조건부 핀(`sys_platform`/`platform_machine` 마커) 또는 하한 완화+`test_requirements_pins.py`를 플랫폼별로 분리. 어느 쪽이든 보안 검토(서명 검증용 라이브러리이므로) 후 결정.
* **필요한 회귀 테스트:** (Platform-specific) Win-ARM64에서 `pip install -r requirements.txt --dry-run` 또는 핀 충족 검사. (Unit) `verify_release_manifest`는 버전과 무관하게 기존 테스트로 커버.

### ISSUE-004 단지번호 검증 불일치(수동 입력은 검증, 내부 적재는 무검증)

* **위치:** `src/ui/widgets/crawler_tab_parts/crawl_control_parts/tasks.py` :: `add_task`, `_add_complex`, `_restore_crawler_tasks`→`_append_task_row`
* **우선순위:** Low / **신뢰도:** Confirmed
* **문제:** 수동 입력(`_add_complex`)은 `_complex_id_regex`로 숫자 검증을 하지만, `add_task`는 비어있지 않으면 통과하고, `_restore_crawler_tasks`·`_append_task_row`는 검증이 전혀 없다. 묶음·URL 일괄·예약 복원 경로로 비정상 cid가 작업 목록에 들어갈 수 있다.
* **발생 조건:** DB 묶음에 비정상 cid가 들어 있거나(레거시·수동 수정), URL 파싱 실패값이 그대로 적재될 때.
* **영향:** 낮다. 무효 cid는 수집 루프에서 대상별 실패로 격리되고(`_record_pair_failure` 계열), 소멸·통계는 완전 수집 대상에서만 갱신되므로 오염되지 않는다. 다만 실패 로그와 빈 페이지 요청이 늘어난다.
* **근거:** `tasks.py` 50–71행(정규식 검증) vs 114–128행(`cid_text` 비어있음 검사만) vs `_restore_crawler_tasks`(무검증 `_append_task_row`)를 직접 대조했다.
* **반증 확인:** 엔진별 실패가 전체 실행을 깨지 않고 부분 수집으로 격리됨을 `collection_result` 계약과 무결성 테스트로 확인했으므로 Critical/High이 아니다.
* **호출/영향 범위:** `settings_preset._add_complexes_from_dialog`, `schedule_run._run_scheduled`(묶음 적재), `dialogs._add_complexes_from_url` → `add_task`/`_append_task_row`.
* **권장 수정 방향:** `add_task`에 숫자 검증 일원화(`_parse_manual_complex_text`와 같은 판정), 복원 경로는 검증 실패 행을 건너뛰고 로그에 남긴다.
* **필요한 회귀 테스트:** (Unit) `add_task("x", "abc")` → `False`+목록 미변경, 예약 복원에 비정상 cid 포함 시 건너뜀+로그 1건.

### ISSUE-005 내보내기·업데이트 임시 파일의 크래시 잔류물

* **위치:** `src/core/export.py` :: `_atomic_target` / `src/utils/update_installer.py` :: `_write_json`
* **우선순위:** Low / **신뢰도:** Confirmed
* **문제:** 원자 교체용 임시 파일(`.export-*.tmp`, `<name>.<uuid>.tmp`)은 `os.replace` 성공 시 정리되지만, 교체 직전 크래시·강제 종료 시 잔류한다. 시작 시 잔류물 정리 루틴이 없다.
* **발생 조건:** 내보내기/업데이트 기록 중 프로세스 강제 종료.
* **영향:** 낮다. 데이터 손상은 없고(`os.replace` 전이므로 원본 보존) 디스크에 작은 잔류 파일이 남는 정도다.
* **근거:** `_atomic_target` 35–50행(`finally`에서 `tmp_path` 삭제 시도하나 크래시 시 미실행), `_write_json` 34–37행(동일 패턴) 확인.
* **반증 확인:** 정상·예외 종료 경로에서는 정리되므로 일상 동작에 영향이 없다. 잔류물은 다음 실행에 영향 주지 않는다(고유 이름).
* **호출/영향 범위:** `export_excel/export_csv/export_json`, `_result_path` 기록. 영향 모듈: 내보내기·업데이트 결과 파일 주변.
* **권장 수정 방향:** 부팅 시 `data/`·`updates/`의 `*.tmp`·`.export-*` 정리(7일 초과분 등) 1회 수행.
* **필요한 회귀 테스트:** (Unit) 오래된 tmp 잔류물 존재 상태에서 부팅 정리 함수 호출 → 잔류물 삭제·정상 파일 유지.

## 5. Potential Functional Gaps

* **Confirmed Gap — 예약 실패 시 무인 알림 부재:** 예약이 건너뛰어져도 상태바 문구·로그 외에 재확인 수단(다음 실행 시 요약, 실패 카운터)이 없다. 사용자는 아침에 수집이 안 된 것을 모를 수 있다. 현재 버그가 아니라 안정성 보완점이다.
* **Confirmed Gap — 중단 지점 재개 없음:** README에 명시된 설계(재실행=새 수집, 자동 재개 미제공). 장시간 대량 수집이 막판에 끊기면 처음부터 다시 실행해야 한다. 문서화된 제한이므로 버그로 보지 않는다.
* **결정 사항(갭 아님) — 원본 응답 아카이브 없음:** `docs/AUDIT_FIXES_2026-10-18.md`에 진단 JSON·최신 이력·일별 집계만 보관하고 전체 원본 아카이브는 추가하지 않기로 기록, README도 JSON 내보내기로 보존하도록 안내한다. 의도적 범위 결정이므로 기능 누락으로 기재하지 않는다.
* **Likely Gap — 로컬 DB·JSON 무암호화:** 중개사 전화번호 등 개인정보가 평문 SQLite/JSON에 저장된다. README는 로컬 저장임을 명시하고 외부 전송이 없으므로 위협 모델상 허용 범위이나, 분실·공유 PC 시나리오에서는 OS DPAPI 등 보호 여지가 있다(추정 아님 — 파일 평문 저장은 코드로 확인, 위협 심각도는 추정).
* **추정 — 장시간 실행·절전 복구 미검증:** 예약 대기 중 절전/재부팅 시 타이머·락 상태 복원에 대한 테스트·문서가 없다. 실제 장애를 관측한 것은 아니므로 추정으로만 기재한다.
* **추정 — Linux/macOS 실동작 미검증:** 경로 분기는 3 OS를 처리하지만, 이번 감사에서 실기 확인은 Windows에 한정된다. 추정으로만 기재한다.

## 6. Documentation Mismatches

* **없음이 아닌 있음 1건(Confirmed):** 작업 순서가 요구한 `CLAUDE.md`·`AGENTS.md`가 저장소 루트에 **존재하지 않는다**(직접 조회 실패 확인). 프로젝트 규칙 파일로는 `DESKTOP_UI_DESIGN_RULES.md`·`docs/`·`.github`·스크립트가 실제 사용된다. 감사 수행에는 지장이 없었으나, 외부 문서·자동화가 두 파일을 가정한다면 깨진다.
* **없음(확인됨):** 버전 표기 — README 배지 `v15.14` = `src/utils/version.py::APP_VERSION` 일치. Python 요구 — README `3.11+` vs CI `3.15`는 포함 관계라 모순 아님. 데이터 위치·UTC 날짜·예약 catch-up 정책 설명은 코드와 일치. `docs/AUDIT_FIXES_2026-10-18.md` 링크 유효.
* **경미한 차이 1건:** README `python -m pytest -q` 한 줄 실행 안내 vs 실제 전체 소요(약 270초, 이전 기록 기준)와 Qt offscreen·격리 환경 전제. 처음 실행하는 기여자가 당황할 수 있는 수준으로, 기능 불일치는 아니다.

## 7. Recommended Fix Plan

### Phase 1 — Immediate

* ISSUE-001: 예약 실패 슬롯 기록 정책 분리(지속 실패는 슬롯 기록, 일시는 백오프)+무인 경로 `QMessageBox` 제거.
* ISSUE-002: `configure_paths`에 `resolve`+디렉터리 검증+부팅 중단, `--preflight`에 경로 검사 추가.
* ISSUE-003: ARM64 조건부 핀 또는 하한 완화(보안 검토 병행).

### Phase 2 — Stability

* ISSUE-004: 단지번호 검증 일원화(추가·복원·URL 경로 동일 판정).
* ISSUE-005: 부팅 시 임시 파일 정리.
* 예약 건너뜀 요약(다음 실행·다음 부팅 시 미실행 슬롯 안내) 추가로 무인 실패 가시성 확보.
* README 테스트 안내에 소요 시간·격리 환경 전제 2줄 보강.

### Phase 3 — Structural

* 예약 실행 상태머신(대기→실행→성공/일시실패/지속실패) 분리로 `_check_schedule`/`_run_scheduled`의 슬롯 판정을 테스트 가능하게 추출.
* 경로·설정 부트스트랩의 실패를 값 객체(성공/실패+사유)로 반환해 호출자가 로그 후 계속할 수 없게 강제.
* 플랫폼별 설치 매트릭스(CI에 ARM64 핀 검사 또는 문서 명시).

## 8. Test Recommendations

* ISSUE-001 — Integration: 빈 묶음 슬롯에서 `_check_schedule` 2틱 → `start_crawling` 1회·쓰기 없음·팝업 없음. Unit: `busy`는 슬롯 미기록, `no_target`은 슬롯 기록. Concurrency: 예약 틱과 수동 시작이 겹칠 때 한쪽만 실행되고 다른 쪽은 스킵 로그 1건.
* ISSUE-002 — Unit: 파일 경로 입력 시 즉시 `ValueError`, 없는 경로는 생성+절대경로 반환. Integration: 오값으로 `app_entry.py --preflight` → exit 2+안내 문구(구현 시 preflight 실패 코드 1과 구분). Platform-specific: Windows Frozen 경로(`%LOCALAPPDATA%`) 미설정 시 폴백 경로 검증.
* ISSUE-003 — Platform-specific: Win-ARM64 `pip install --dry-run -r requirements.txt` 충족. Regression: 기존 `test_requirements_pins.py`+`test_update_manifest.py` 유지.
* ISSUE-004 — Unit: 비정상 cid `add_task` 거부, 복원 경로 건너뜀+로그. E2E: 오염된 묶음 예약 실행 → 유효 단지만 수집되고 실행 상태 `partial`+사유 기록.
* 핵심 흐름 — E2E(모의 전송): 완전 수집→소멸 판정·통계 교체, 부분 수집→보존·스킵 사유, 캐시 히트→통계 미교체(기존 `test_collection_integrity.py`·`test_audit_fixes.py`가 커버 중이며 유지).
* DB — Concurrency: 복원 중 크롤 시작 시도 차단, `close_all` 타임아웃 시 복원 중단. Regression: 백업→복원→`integrity_check`+필수 테이블 존재.
* 종료 — Integration: 수집 중 종료 요청 → 8초 타임아웃 시 종료 중단+재시도 안내, 성공 시 캐시 flush+DB close 확인.

## 9. Final Assessment

* Functional Correctness: **Acceptable** — 수집·판정·저장 계약이 코드와 회귀 테스트(`collection_integrity`, `audit_fixes` 전수 통과)로 뒷받침된다. 잔존 문제는 정책·입력 검증 수준.
* Runtime Stability: **Acceptable** — 타임아웃·취소·락·종료 순서가 대체로 bounded이나, 예약 재시도 정책이 무한에 가까운 반복을 허용해 Needs Work 경계에 있다. 종합은 Acceptable로 본다.
* Data Integrity: **Good** — 스냅샷 단일 트랜잭션, 복원 이중 검증+롤백, 원자 파일 교체, 손상 JSON 복구를 모두 확인했고 관련 테스트 58+25 subtests가 통과했다.
* Error Resilience: **Acceptable** — 부분 실패 격리·429 비재시도·Selenium 취소 전파를 확인했다. 예약 실패 경로의 사용자 통지(팝업·요약 부재)만 약하다.
* Cross-platform Robustness: **Needs Work** — Windows 경로이나 Linux/macOS 실검증·ARM64 설치 핀이 비어 있다. Windows x64 기준으로는 문제없다.
* Test Confidence: **Acceptable** — 핵심 영역 커버리지가 넓고 격리도 갖췄다. 실제 사이트·패키징·장시간 예약은 미검증이므로 Acceptable 상한으로 본다.

**실제로 먼저 수정할 문제 3개:** ISSUE-001(예약 실패 슬롯 정책), ISSUE-002(데이터 경로 검증), ISSUE-003(ARM64 설치 핀).
