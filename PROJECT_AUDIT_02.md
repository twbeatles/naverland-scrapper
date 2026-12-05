# Project Audit 02 — 성능·보안 심층·구조

> 감사 일자: 2026-12-05 / 1차(`PROJECT_AUDIT.md`: 기능·런타임 안정성)의 후속. 같은 방식(감사 문서 → 수정 → 회귀 테스트)으로 진행한다. 코드는 수정하지 않고 이 문서만 먼저 작성한다.

## 1. Executive Summary

* 전체 상태: 1차 감사에서 기능 정확성·데이터 무결성은 양호함을 확인했다. 이번에는 **성능·자원**, **보안 심층**, **구조·유지보수**를 감사했다.
* 전체 위험도: **낮음(Low)–중간(Medium)**. 치명적 보안 결함·대규모 성능 병목은 발견하지 못했다. 확정/강력한 이슈 4건(성능 2, 보안·이식성 2)과 권고·기각 항목이 있다.
* 가장 중요한 문제:
  1. [PERF-001](#perf-001-설정-저장-쓰기-증폭ui-스레드-fsync-연속-호출) — 스핀박스 드래그 등 고빈도 `settings.update`가 매번 전체 직렬화+fsync(약 2.7ms/회 실측)를 UI 스레드에서 수행한다(Medium/Likely).
  2. [SEC-002](#sec-002-최상위-import-winreg로-linuxmacos-임포트-즉시-실패) — `helpers.py`의 무조건 `import winreg`가 비-Windows에서 앱 전체 임포트를 깨뜨린다(Medium/Confirmed).
  3. [PERF-002](#perf-002-logs-프로브-json-무한-누적) — `cleanup_old_logs`가 `crawler_*.log*`만 지워 probe JSON 15종 이상이 무한 누적된다(Low/Confirmed).
  4. [SEC-001](#sec-001-빈-url을-브라우저로-열기) — 3곳의 `webbrowser.open`이 빈 URL 가드 없이 호출되어 빈 브라우저 탭이 열린다(Low/Confirmed).
* 데이터 손상/유실 가능성: **없다.** 이번 범위에서 DB·스냅샷·백업 경로를 다시 건드리지 않는다.
* 가장 먼저 수정할 영역: 설정 저장 합치기(`settings_manager.py`) → `winreg` 가드(`helpers.py`) → 로그 정리 확장(`logger.py`) → 빈 URL 가드(3곳).

## 2. 감사 방법·범위

* CodeGraph 탐색: `settings set/update hot path`, `schedule_timer update_controller intervals`, `CrawlLock/retry/timeout` 재확인, `subprocess/shell/pickle/eval`, `webbrowser/plyer/notify`, `CREATE INDEX`, `cleanup_old_logs`, `_theme_watcher` 등.
* 직접 실행: `settings.update` 50회 비용 실측(2.7ms/회, 2609B 파일), `cryptography` 버전·아키텍처 확인(ARM64), `logs/` 실물 확인, `ruff`/`pyright` 현행 상태 확인.
* 확인하지 못한 것: 대량(수만 건) 결과 내보내기 실측, 장시간 크롤링 메모리 프로파일, macOS/Linux 실기, 실제 차단(429) 상황의 백오프 체감.

## 3. 성능·자원

### PERF-001 설정 저장 쓰기 증폭(UI 스레드 fsync 연속 호출)

* **위치:** `src/core/managers_parts/settings_manager.py` :: `set`/`update` → `_save` → `_sanitize_settings_payload` + `atomic_write_json`(fsync) / 호출자: `tab_setup.py`(예약 스핀박스 13종 `valueChanged` → `_save_schedule_config`), `controls.py:472`(`_on_speed_changed`), 기타 16곳.
* **우선순위:** Medium / **신뢰도:** Likely(실측 근거)
* **문제:** 설정 변경 1건마다 전체 설정 sanitize→JSON 직렬화→임시파일 기록→fsync→`os.replace`가 동기 수행된다. 스핀박스 드래그·슬라이더 조작처럼 초당 수십 건이 발생하면 UI 스레드에서 수십~수백 ms의 파일 I/O가 누적된다.
* **근거:** 임시 `NAVERLAND_DATA_DIR`에서 50회 `settings.update` 실측 → **135ms(2.7ms/회)**. 호출 연결(`valueChanged` → `_save_schedule_config` → `settings.update`)은 `tab_setup.py:400-415`에서 전수 확인.
* **반증 확인:** 파일이 작아(2.6KB) 1회 비용은 미미하고, `settings.get`은 메모리 dict 조회라 읽기에는 영향이 없다. 크래시 시 설정 유실 가능성은 있으나 예약 슬롯 등 중요 쓰기는 단발성이라 체감 영향이 작다. 그럼에도 고빈도 UI 조작의 체감 끊김은 현실적이다.
* **권장 수정:** `update()` 쓰기를 250ms 윈도우로 합치고(`_save_pending`+`flush()`), 종료(`_shutdown`)·DB 복원 진입 등에서 `flush()`를 호출한다. `set()`은 즉시 쓰기를 유지해 종료 시 창 위치 등 단발 저장을 보장한다.
* **필요한 회귀 테스트:** (Unit) 20회 연속 `update` → `atomic_write_json` 1회, `get`은 최신값. (Integration) 종료 경로에서 `flush` 호출 확인.

### PERF-002 logs/ 프로브 JSON 무한 누적

* **위치:** `src/utils/logger.py` :: `cleanup_old_logs` / 실물: `logs/live-smoke-*.json`, `logs/perf_*.json` 15개 이상 방치 확인.
* **우선순위:** Low / **신뢰도:** Confirmed
* **문제:** 정리 대상이 `crawler_*.log*` 패턴뿐이라 스모크·성능 프로브 JSON이 영원히 쌓인다. 용량은 작으나(수 KB) 로그 디렉터리 관리 계약에 어긋난다.
* **근거:** `logs/` 디렉터리 실물 목록 + `cleanup_old_logs:62`의 glob 패턴 전수 확인.
* **반증 확인:** 사용자 데이터가 아니라 방치돼도 기능 장애는 없다. Low가 타당하다.
* **권장 수정:** `live-smoke-*`, `perf_*`, `smoke_*` 접두사를 같은 30일 규칙으로 정리. 사용자 지정 경로(`--smoke-json-log`)는 건드리지 않는다.
* **필요한 회귀 테스트:** (Unit) 오래된/최신 probe 파일 + keeper 파일 조합으로 삭제·보존 단언.

### 기각·권고(성능)

* **DB 읽기 경로 — 기각(양호):** `schema_parts/indexes.py`에 article/스냅샷/이력/즐겨찾기/알림 조회 인덱스 10종 이상 완비. N+1 패턴 없음.
* **로그 렌더 — 기각(양호):** `append_log`가 `setMaximumBlockCount`로 Qt에 트리밍 위임. O(n) 파이썬 잘라내기 없음.
* **캐시 전체 파일 재기록 — 권고(수정 보류):** `CrawlCache._flush_if_needed`가 dirty마다 전체 dict를 JSON으로 다시 쓴다. 수집 중 단지·거래마다 flush되어 쓰기 증폭 O(n²) 구조다. 다만 기본 TTL·간격(2s)은 설정값이고, 기본값을 바꾸면 타이밍 테스트·수집 동작에 파급되므로 이번에는 수정하지 않고 권고로 남긴다. 완화책: `cache_write_back_interval_sec` 기본값 상향(2→10s) 또는 dirty 크기 기준 flush.
* **내보내기 메모리 — 권고(미실측):** openpyxl 셀 단위 스타일 적용은 수천 건 규모에 문제없으나 수만 건 이상은 미실측. 대량 사용자는 CSV를 안내한다(README에 한 줄 추가 고려).

## 4. 보안 심층

### SEC-002 최상위 `import winreg`로 Linux/macOS 임포트 즉시 실패

* **위치:** `src/utils/helpers.py:2` / 사용: `ChromeParamHelper._iter_registry_app_paths`, `get_chrome_major_version`.
* **우선순위:** Medium / **신뢰도:** Confirmed(코드 확정, 실기 미보유라 Linux 동작은 코드 근거)
* **문제:** `winreg`는 Windows 전용 모듈이라 Linux/macOS에서 `import src.utils.helpers` 자체가 `ModuleNotFoundError`로 실패한다. `helpers`는 export·parser·UI 전반에서 임포트되므로 사실상 앱 전체가 Windows 전용이 된다. 아이러니하게도 같은 클래스에 macOS/Linux Chrome 경로 탐색 코드가 이미 있다(사문화).
* **근거:** `helpers.py:1-3` 전수 확인 + `winreg` 사용 2곳이 모두 클래스 내부(가드 가능)임 확인. 다른 파일에는 Windows 전용 최상위 import가 없음(전수 검색).
* **반증 확인:** CI·배포가 Windows 전용(`windows-latest`, spec의 Windows 전용 selenium 매니저)이라 현 배포물에는 영향이 없다. 그러나 `paths.py`의 darwin/linux 분기와 클래스 내 non-Windows 경로가 "지원 의도"의 증거이므로, import 한 줄이 그 의도를 무효화하는 것은 확정 결함이다.
* **권장 수정:** `try/except ImportError` 가드 import + 레지스트리 사용 2곳에 `winreg is None` 조기 반환.
* **필요한 회귀 테스트:** (Unit) `sys.modules['winreg']` 차단 후 `helpers` 리로드 → 임포트 성공, chrome 경로 함수는 `""`/`None` 반환. (Platform-specific) 비-Windows 실기 확인은 미검증으로 명시.

### SEC-001 빈 URL을 브라우저로 열기

* **위치:** `src/ui/widgets/tabs.py:283`, `src/ui/widgets/crawler_tab_parts/crawl_control_parts/dialogs.py:234`, `.../ui_setup_parts/result_area.py:259`(람다).
* **우선순위:** Low / **신뢰도:** Confirmed
* **문제:** ID 누락 시 빌더가 `""`를 반환하는데 3곳이 가드 없이 `webbrowser.open(url)`을 호출해 빈 브라우저 탭이 열린다. 스킴 인젝션은 불가하다(URL 접두사가 `https://fin.land...` 고정이라 `javascript:` 등으로 탈출 불가, ID는 API/숫자 검증된 값).
* **근거:** `helpers.py:12-57` 빌더 전수 확인(고정 접두사+빈 입력→`""`) + 3곳 호출부 가드 여부 대조(`dialogs.py:312`는 `if url:` 가드 있음).
* **반증 확인:** 외부 입력이 스킴을 바꿀 수 없으므로 보안 등급이 아니라 UX 결함으로 분류한다. 과장하지 않는다.
* **권장 수정:** 3곳에 `if url:` 가드(리절트 람다는 작은 메서드로 분리).
* **필요한 회귀 테스트:** (Unit) ID 누락 행 더블클릭/카드 클릭 → `webbrowser.open` 미호출.

### 기각·주지(보안)

* **프로세스 실행 — 기각(양호):** `subprocess` 사용은 `update_installer.py` 3곳뿐(헬퍼 실행·smoke·재실행). 모두 리스트 인자, shell 없음, 경로 검증+서명 검증 선행. 다른 파일에 `os.system`/`os.spawn`/`os.startfile` 없음(전수 검색).
* **역직렬화/코드 실행 — 기각(없음):** `pickle`·`yaml.load`·`eval(`·`__import__` 없음. JSON 파싱은 표준 `json` + fin codec의 수작업 파서(깊이 제한 2000).
* **개인정보 로그 — 기각(없음):** 로그 호출부에 broker/phone 패턴 없음. 진단 JSON도 인증·연락처 제외(1차 감사에서 확인).
* **OS 알림 노출 — 주지(수용된 위험):** 가격 알림이 OS 알림 센터(잠금 화면 포함)에 단지명·가격을 표시한다. `show_notifications` 설정으로 끌 수 있어 수용된 동작으로 본다. 수정하지 않는다.

## 5. 구조·유지보수

* **스타 import + 리바인드 아키텍처(인지된 부채, 수정 보류):** `ruff.toml`의 F405 예외가 47건(대부분 `app_parts`·`crawler_tab_parts`). 이번 작업에서도 리바인드 후 모듈 전역 참조가 깨지는 함정을 2회 직접 만났다(전역 상수→리터럴 인라인으로 회피). 전면 해소(명시적 import 전환)는 70+ 파일 파급이라 이번 범위에 두지 않고 권고로 남긴다. 다만 신규 코드는 규칙을 따른다(메서드 내 리터럴·app 전역에 있는 이름만 사용).
* **God 파일(권고, 분할 보류):** `tab_setup.py`(37KB), `dialogs/settings.py`(36KB), `geo_crawler_tab.py`(35KB), `stats_history.py`(31KB). 분할은 동작 파급이 커서 이번에는 하지 않는다. 대신 이번에 추가한 스케줄 판정 로직은 순수 static으로 분리해 테스트 가능성을 확보했다(1차 Phase 3의 축소 이행).
* **중복 정규화(반증 후 유지):** 자산유형 정규화가 3곳(`tasks` 한글 라벨 수용, `helpers` 2값 강제, `schedule_normalize` 리스트 정규화)에 있으나 계약이 달라(수용 입력 집합이 다름) 통합하면 동작이 바뀐다. 수정하지 않는다.
* **순환 참조(기각):** 지연 import(`_get_crawler_thread_cls` 등)와 TYPE_CHECKING 패턴으로 관리되고 있으며, 전체 테스트 임포트가 정상 동작한다.

## 6. 권장 수정 계획(2차)

### 즉시(이번 턴 수행)

1. PERF-001: 설정 `update()` 250ms 합치기 + `flush()`, 종료 경로에서 flush.
2. SEC-002: `winreg` 가드 import + 2곳 조기 반환 + 회귀 테스트.
3. PERF-002: `cleanup_old_logs` 접두사 확장 + 회귀 테스트.
4. SEC-001: 빈 URL 가드 3곳 + 회귀 테스트.

### 구조(권고, 미수행)

* 스타 import 명시화(70+ 파일, 별도 large refactor로 분리).
* God 파일 분할(`tab_setup.py`·`settings.py` 등).
* 캐시 write-back 기본값 재검토(타이밍 테스트와 함께).

## 7. 테스트 권고

* 각 수정에 focused Unit 테스트를 둔다(위 항목별 명시). 전체 스위트는 마지막에 1회만 실행한다(1차와 동일 원칙).
