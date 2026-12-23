# Update History

## 2026-12-23: 과거 문서 정리

- 삭제: v15.7~v15.17 릴리스 노트, 2026-08~11 사이트 실측, 감사 기록(`PROJECT_AUDIT*.md`·`AUDIT_FIXES`), 완료된 개선·Rust 이식 계획 문서.
- 아래 항목에서 언급하는 삭제 문서는 git 이력(`v15.18` 태그)에서 볼 수 있다. 남은 과제는 `docs/README.md`로 옮겼다.

## 2026-12-23: v15.18 UI/UX 전면 점검과 개선 (릴리스)

- 점검 결과와 조치 U1~U25, 후속 과제 F1~F5: `docs/UI_UX_AUDIT_PLAN_2026-12-23.md`.
- 대시보드: 원형 그래프 대신 거래 종류별 호가표·가격대 분포·단지별 비교(전세가율 포함). 수집 전에는 DB의 최근 매물로 요약.
- 결과 표: 가격·변동·면적 순 배치, 잘림 해소, 상승 빨강·하락 파랑 통일, 추가 열 5개 표시.
- 수집 기록: 단지별/실행별 탭, UTC 대신 PC 시각 표시.
- 결함 수정: 저/중/고층 필터가 목록 API 층 표기를 못 읽던 문제, 표에서 보이는 결과만 저장할 때와 테마를 바꿀 때의 `NameError`.
- 후속 과제 F1~F5: 「저장된 매물 보기」, 결과 표에서 즐겨찾기, 알림 가격 억 단위 미리보기, 접근성 이름(`src/ui/widgets/accessibility.py`),
  지도 수집의 지역 코드 조회가 항상 비던 결함(`build_cortars_url` import 누락).
- `APP_VERSION` v15.18, README 배지, `docs/RELEASE_NOTES_v15.18.md` 신규, `release.yml` 노트 경로 갱신.
- 환경 주의: PySide6를 6.12.1로 덮어 올리면 `PySide6/__init__.py`가 지워질 수 있어 관련 패키지를 지우고 다시 설치한다.
- 릴리스 방식: `v15.18` 태그 → GitHub Actions 서명 빌드·릴리스 게시·`updates/latest.json` 갱신.

## 2026-12-13: v15.17 테스트 정리·CI 전체실행·지도→묶음 (릴리스)

- CI 간소화: 타이밍·구식 테스트 5종 15건 삭제(`performance_smoke`·`theme_colors`·
  `python39_annotation_compat`·`ui_import`·`parse_throughput`·`ci_subset_sync`),
  서브셋 46개 목록을 걷어내고 전체 실행 한 줄로 교체(`ci.yml`·`ci_check.ps1`·README 동일).
- N1 지도→묶음 구현: 발견 표에 「선택한 단지를 묶음에 넣기」 버튼, 등록 확인 행만 대상,
  `ComplexDatabase.get_complex_db_id` 해석(APT·빌라 동번 구분), 미등록 행 제외 안내,
  `groups_updated` 예약 대상 갱신 연결, 회귀 4건(`test_geo_tab_wiring.py`).
- 잔여 경고 제거: `theme.py` style-hints disconnect도 연결 가드로(전체 실행 경고 0건 목표),
  `PROJECT_ENHANCEMENT_PLAN.md`는 `docs/`로 옮겨 이력 보존.
- `APP_VERSION` v15.17, README 배지, `docs/RELEASE_NOTES_v15.17.md` 신규, `release.yml` 노트 경로 갱신.
- 검증: 전체 663 passed·1 skipped·subtests 48 passed, `npx pyright` 0 errors,
  `ruff`·`compileall` 통과.
- 릴리스 방식: `v15.17` 태그 → GitHub Actions 서명 빌드·릴리스 게시·`updates/latest.json` 갱신.

## 2026-12-13: 남은 개선 과제 R1~R8·R10 구현 (미배포, v15.16 기반)

- R2 CI 정지 해소: `TestRunLiveSmoke` 실패 경로의 실조회 모의 처리, CI `timeout-minutes: 30`,
  `tests/conftest.py` 소켓 차단 가드(루프백 허용·`allow_network` opt-in·`pytest.ini` 마커 등록),
  article-lookup 프로브에 스레드 상한 120초(타임아웃 회귀 테스트 2건 포함).
- R1 릴리스 보안: `build-ports` job 분리(비밀값 없음·`RUSTFLAGS` 베이스라인) → artifact 전달,
  서명 키는 서명 step 한정, npm `@el4cteo/fast-anything@1.8.1`(v15.16 검증본;
  3.0.0은 CLI 변경으로 제외)·`pytest==9.2.0`·`pyinstaller==6.22.3` 고정,
  pytest 핀은 CI에도 동일 적용.
- R3/R5: 릴리스 포트 빌드에 `RUSTFLAGS="-C target-cpu=x86-64-v2"` + `verify` 4종 게이트,
  `.fast_probe_workload.py` 입력 다양화(서로 다른 입력 47종·`scan` 정상).
  그리드 반올림(`round_ties_even`)은 문서화된 미세 차이로 유지 결정(재검증 불가 환경에서 변경 보류).
- R7 CI 서브셋 34 → 46개 파일(v15.16 신규 6종 + 핵심 6종 추가, `ci_check.ps1` 동기화·일치 테스트 통과).
- R4: `build_local.ps1`이 ARM64 Python에서 aarch64 툴체인 자동 선택 + 릴리스와 같은
  scan→port→build 순서·빌드 개수 출력, README에 ARM64 주의사항 추가.
- R6: `perf_export.py` 시간/메모리 측정 분리(판정은 순수 벽시계),
  `export_excel` write_only 전환(50k xlsx 최대 33MB·10k 2.25s),
  `export_json` dumps 후 단일 쓰기(10k 0.034s·50k 0.17s·바이트 동일 테스트)+취소 확인(워커 전달).
- R8: 0행 표는 빈 목록 반환("조건에 맞는 매물이 없습니다") + 카드+묶기+고급필터 회귀 테스트 2건.
- R10: bootstrap 연결 플래그로 `disconnect` 경고 제거(전체 실행 경고 52→1건·잔여 1건은 기존 theme 경고),
  미사용 `NAVERLAND_SKIP_PLAYWRIGHT_TESTS` 설정 제거(release·build_local).
- 남은 과제: N2 작업환경 백업(계획 유지), 그리드 반올림·릴리즈 dry-run은 승인 후 진행.
- 검증: 전체 680 passed·1 skipped·subtests 48 passed(7분 12초), `npx pyright` 0 errors,
  `ruff check src tests` 통과. 소켓 가드 하에서도 전 suite 녹색(실 네트워크 의존 테스트 0건).

## 2026-12-12: v15.16 Python 3.15 단일화 + 감사 후속 전부 구현 릴리스

- 기준 통일: `pyright` pythonVersion 3.15, `ruff` target-version py315, README·셋업 문서 3.15 표기, `crawl_models.py` 구버전 분기 삭제. `cryptography` ARM64 분리 핀은 유지(휠 사정).
- 감사 후속(`PROJECT_AUDIT.md` 전 항목): 빈 URL 행 지문 매칭, 무쓰기 실행 통계-미갱신 표시, 실행↔이력 묶음 조회·연결 안내, 잘린 범위 진단 JSON 기록, 저장 실패 화면 복원, invalid_filter 슬롯 기록, 백그라운드 대량 내보내기(1천 건 초과·진행률·취소·종료 대기).
- 안정화: ruff src·tests 전체 통과(기존 12건 해소), 불안정 URL 일괄 테스트 고정(브라우저 폴백 모의·3회 반복 통과).
- `APP_VERSION` v15.16, README 배지, `docs/RELEASE_NOTES_v15.16.md` 신규, `release.yml` 노트 경로 갱신.
- 검증: `npx pyright` 0 errors, ruff·compileall 통과, 전체 673 passed·1 skipped(기존 불안정 1건 해소로 실패 0).
- 릴리스 방식: `v15.16` 태그 → GitHub Actions 서명 빌드·릴리즈 게시·`updates/latest.json` 갱신.

## 2026-12-06: 사이트 실측 검증 + new.land VL 이름 조회 수정 (미배포)

- 전수 실측: live-smoke 10프로브 전부 `[ok]`, 로그 `logs/live-smoke-2026-12-06.json`.
  fin front-api 11종·new.land 8종·VL 단독 4종 in-page fetch 추가 확인. 상세: `docs/NAVER_LAND_SURVEY_2026-12-06.md`.
- 사이트 변화 2건 확인(수집 영향 없음): 사이트 자체 매물 요청 `tradeType` 빈 값(앱은 명시 요청이라 정상),
  `single-markers` bbox-only 정상화(392건, cortar 유무 동일). 관련 주석만 갱신.
- 수정: VL 이름 조회 중복 404 1건 제거(`name_lookup.py`), 붙여넣기 대화상자 VL 이름 미확인 해소
  (공유 fallback 페이지 fin `/complex` 해결: 615902 → "골든빌" 실측, `batch.py`·`browser_fallback.py`).
- 검증: 인접 스위트 115 passed(신규 4건 포함), `ruff check`·`format --check` 통과, `pyright` 0 errors.

## 2026-12-05: v15.15 감사 후속 2차 수정 릴리즈 (예약 정책·경로 검증·성능·이식성)

- 1차(기능·런타임) 감사 수정: 예약 지속 실패 슬롯 기록+busy 120초 백오프, 무인 팝업 방지용 거래 종류 사전 점검, 건너뜀 요약 표시. `NAVERLAND_DATA_DIR` 검증+부팅 중단(exit 2), preflight 쓰기 probe, 부팅 임시 파일 정리. cryptography 조건부 핀(Win-ARM64 `>=46`) + 마커 인식 핀 테스트. 단지번호 숫자 검증 일원화.
- 2차(성능·보안 심층·구조) 감사 수정: 설정 `update()` 250ms 합치기+종료 시 flush. `winreg` 가드 import(비-Windows 임포트 복구). logs 프로브 JSON(`live-smoke-*`·`perf_*`·`smoke_*`) 30일 정리. 빈 URL 브라우저 열기 가드 3곳.
- 감사 문서: `PROJECT_AUDIT.md`(1차), `PROJECT_AUDIT_02.md`(2차) 신규. README 테스트 안내(약 5분·격리 환경) 및 ARM64 핀 안내 보강.
- `APP_VERSION` v15.15, README 배지, `docs/RELEASE_NOTES_v15.15.md` 신규, `release.yml` 노트 경로 갱신.
- 검증: 항목별 focused 테스트 + 인접 스위트 144 passed·45 subtests, UI 스케줄/복원 25 passed, pyright 0 errors, 변경 파일 ruff 통과, compileall·diff-check clean.
- 릴리즈 방식: `v15.15` 태그 → GitHub Actions 서명 빌드·릴리즈 게시·`updates/latest.json` 갱신.

## 2026-12-02: v15.14 릴리즈 워크플로 수정 후 재배포 (v15.13 태그는 게시 없이 실패)

- v15.13 Release 실행이 `Build Rust ports`에서 실패(`nothing ported yet`):
  `fast-anything build`는 머신별 `.fast/state.json` 목록만 보는데 fresh clone에 없음.
- 수정: 릴리즈 워크플로에서 `scan → port`(활성 4종) → `build` 순서로 재생성.
  `port`는 커밋된 `src/lib.rs`를 건드리지 않음(격리 재현으로 확인). `state.json`은 계속 미추적.
- `.fast_probe_workload.py` 머신 경로 하드코딩 제거(자기 위치 기준 `src/` 해석).
- `APP_VERSION` v15.14, README 배지, `docs/RELEASE_NOTES_v15.14.md` 신규, `release.yml` 노트 경로 갱신.
- 릴리즈 방식: `v15.14` 태그 → GitHub Actions 서명 빌드·릴리즈 게시·`updates/latest.json` 갱신.
  (v15.13 태그는 게시물 없이 남는다.)

## 2026-12-02: v15.13 frozen EXE에 Rust 포트 번들 (v15.12 이식의 EXE 적용)

- `APP_VERSION` v15.13, README 배지, `docs/RELEASE_NOTES_v15.13.md` 신규, `release.yml` 노트 경로 갱신.
- spec에 `.fast/lib` 번들 추가(활성 스왑 4종만, 미빌드 시 경고 후 Python 폴백).
  `build_local.ps1`·`release.yml`에 `fast-anything build` 단계 추가(CI는 Node 20+Rust stable 사용).
- `src/utils/preflight.py`에 `rust_port_status()` 추가, `--preflight`가
  `rust_ports: n/4 active`를 출력. `tests/test_preflight.py`에 상태 테스트 추가.
- 검증: 아카이브 내 4개 `.pyd` 확인, frozen `__file__` 경로 프로브(격리 임시 빌드),
  동일 인터프리터 import, onefile·onedir frozen preflight exit 0.
- `build_local.ps1` 신규 EXE 선택 버그 수정(오래된 dist가 성공으로 오인되던 문제).
- 릴리즈 방식: `v15.13` 태그 → GitHub Actions 서명 빌드·릴리즈 게시·`updates/latest.json` 갱신.

## 2026-12-02: v15.12 Rust 이식 릴리즈 (파싱 1.7배, 동작 변경 없음)

- `APP_VERSION` v15.12, README 배지, `docs/RELEASE_NOTES_v15.12.md` 신규, `release.yml` 노트 경로 갱신.
- fast-anything Rust 포트 4종 활성: `parse_fin_map_link` 30배·`lz_decompress_from_uri` 21배·
  `decode_layer_stack` 15배·`build_grid_sweep_coords` 13배 (per-call, 전수 리플레이 검증).
  프로브 워크로드 514ms → 319ms (중앙값 1.7배).
- 미활성 유지 2종: `parse_fin_article_list` 0.8배(느려짐), `normalize_article_payload`
  벽시계 필드(`수집시각`)로 verify 불가. 상세: `docs/FAST_ANYTHING_BOTTLENECK_ANALYSIS_2026-12-02.md`.
- 스왑 블록 4건에 pyright per-line ignore 추가 → pyright 0 errors.
  검증: CI 서브셋 440 passed + subtests 33 passed, preflight green.
- 릴리즈 방식: `v15.12` 태그 → GitHub Actions 서명 빌드·릴리즈 게시·`updates/latest.json` 갱신.

## 2026-11-25: v15.11 릴리즈 준비 (v15.10은 태그 없이 v15.11에 포함)

- `APP_VERSION` v15.11, README 배지, `docs/RELEASE_NOTES_v15.11.md` 신규, `release.yml` 노트 경로 갱신. v15.10 태그가 원격에 없어 미출시분(fin 전환·updater·UA·A07·쌍 대기)을 v15.11 한 릴리스로 묶음. AGENTS/claude 메모 버전 동기화

## 2026-11-25: 수집 병목 — 쌍 사이 대기 단축 (fin fast-path 1초)

- 측정: 오프라인 파이프라인(파싱→정규화→이력→스냅샷→소멸)은 2,700건 0.3초로 병목 아님. 실측 3개 쌍(소형 단지, 보통 속도) wall 30.7초 중 쌍 사이 수면이 12.2초(40%)로 최대 병목 확인
- 수정: 깨끗한 fast-path 쌍(실패·429 없음)은 쌍 사이 대기를 3~5초 → 1초로 단축 (`loop.py` `FIN_FAST_PATH_PAIR_DELAY_SEC`, `cache_flow` 결과에 `api_fast_path` 전달). 레거시/DOM·실패·차단 신호 쌍은 기존 UI 속도 유지. 지오 탐색은 원래 수면이 없어 변경 없음
- 검증: 동일 3개 쌍 wall 19.9초(35% 단축), 수집량 동일(1,384건), 429·폴백 0회. 회귀 테스트 `test_complex_mode_shortens_gap_after_clean_fast_path` 추가(수정 없이 실패 확인). 엔진·수집 회귀 118 passed + 18 subtests, ruff 통과

## 2026-11-25: 실제 단지 수집 테스트 + 문서 인덱스 정리

- 실사이트 종단 수집(`CrawlerThread`, 임시 DB, headless): 헬리오시티 매매 2,025건·전세 719건, 골든빌(VL) 매매 47건 모두 complete, new.land 폴백 0회·429 0회. 상세 6/6 성공, 전화 오염 없음. 골든빌 전세 0건은 동일 경로 200·파싱 성공 + APT 전세 정상 수집으로 실제 매물 없음 판정. DB 품질: 가격·면적·층·중개소 100%, 중복 키 0, 전부 active. 상세: `docs/NAVER_LAND_SURVEY_2026-11-25.md` §6
- 중개소명 괄호 표기는 목록 `brokerageName` 원문 그대로라 수정하지 않음 (사이트 데이터)
- 문서 정리: `docs/README.md` 인덱스 신설(현재/이력 구분), 10-22 문서에 11-25 후속 링크는 전 턴 반영. 삭제: `build_pyinstaller.log`(8월 빌드 잔재), `logs/`의 10월 이전 스모크·perf 로그 41개. `dist/` 실행 파일 2개(109MB)는 유지, 시점 기록물(`PROJECT_AUDIT.md`·릴리스 노트·과거 실측)은 이력 유지
- 검증: 수집 3건 전부 complete, 앞 턴 단위·ruff 결과 유지

## 2026-11-25: codegraph 흐름 점검 — A07 매핑 누락 수정 + 오래된 문서 정리

- codegraph로 웹 정보 흐름(목록 파싱→normalize→수집, 상세 API 우선, 지도 구역 조회→마커, 검색→자산 판정→수집, 링크 해석)을 추적해 가공·사용 문제를 점검
- 수정: fin 자동완성 `type: A07`(도시형생활주택)이 검색 자산 판정에서 빠져 APT로 잘못 분류되던 문제 수정. A07 단지는 APT 목록 엔드포인트로 수집돼 빈 결과가 될 수 있었음. `keyword_search._FIN_ASSET_BY_TYPE`에 `A07→VL` 추가(정본: `fin_article_api`·`site_contract`의 빌라 코드표와 일치). 회귀 테스트 `test_fin_search_page_maps_all_villa_types_to_vl` 추가(수정 없이 실패함 확인)
- 검증 불필요 판정(코드·실측 대조): B3(단기임대) 미지원은 UI 수집 옵션에 없는 거래라 정상 범위, `sameAddrCnt` 묶음 크기·`tradeTypeCode` 단축 코드(`APT`/`VL`)는 `normalize`·`detect_asset_type`이 그대로 받아들임, 붙여넣기 링크의 `isVilla`/레이어 판정은 정상, 상세 `basicInfo` 매매 한정은 기전세금 용도라 의도된 범위
- 문서 정리: `AGENTS.md`(버전·fin 1순위·최신 실측일·실측 수치 갱신), `claude.md`·`gemini.md`(Spec Kit 안내 블록 제거 — 2026-10-16 사용자 지시 우선, `claude.md` 링크 오타 수정·버전·최신 실측 갱신), `README.md`(Npay 표기·빌라 링크 예시 `isVilla`형·사망한 m.land 예시를 fin 매물 주소로 교체), 10-22 실측 문서에 11-25 후속 링크 추가. 시점 기록물(`PROJECT_AUDIT.md`·릴리스 노트·과거 실측)은 이력으로 유지
- 검증: ruff check/format 통과, `test_fin_land` 30 passed 포함 검색·계약 103 passed

## 2026-11-25: 네이버 부동산 재조사 — 계약 변경 없음, UA만 갱신

- 실측: fin/new.land/m.land 진입점·front-api 6종(자동완성·단지 매물 목록·구역 조회·단지 정보·매물 상세·매물 역조회)·new.land Article API 폴백·DOM 폴백 선택자·상세 API 우선 순서를 코드와 대조. 모두 10-22 계약과 일치, 깨진 연결 없음. 상세: `docs/NAVER_LAND_SURVEY_2026-11-25.md`, 원시 로그: `logs/live-smoke-2026-11-25.json`
- 수정: 데스크톱 UA를 `Chrome/141.0.0.0` → `Chrome/158.0.0.0`으로 갱신(실측 머신 현행 stable 158.0.8127.89, 사이트가 `NAVIGATOR_USER_AGENT` 텔레메트리 수집). 141에서도 200이라 예방 차원. 웜업 주석의 낡은 "fin/m HTML 404" 서술을 현재 상태로 수정 (동작 변경 없음)
- 수정 불필요 판정: fin `robots.txt`의 `Disallow: /front-api/v1/`(인페이지 fetch와 무관), fin 타이틀의 Npay 표기(앱에 네이버페이 문자열 없음), m.land 정규식(옛 링크 붙여넣기 해석용 유지), new.land 폴백 전체 (모두 200이라 유지)
- 검증: 단위 104 passed (`test_fin_land`·`test_site_contract`·`test_playwright_engine_globals`·`test_keyword_search*`) + 59 passed (`test_live_smoke`·`test_crawl_preflight`·`test_preflight`·`test_crawler_regressions`), UA 변경 후 live-smoke headless 10개 프로브 전부 `[ok]`

## 2026-10-22: fin.land 전면 전환 대응 (수집·검색·링크·지도 탐색·빌라, v15.10에 포함)

- 실측: `fin.land.naver.com/map?layer=` SPA가 주 사이트, m.land는 이미 fin으로 리다이렉트, new.land는 아직 동작하지만 `ms=` 좌표가 base62로 바뀜. front-api는 브라우저 내부 `fetch`만 200이고 브라우저 밖 요청과 `HeadlessChrome` UA는 429. 상세: `docs/NAVER_LAND_SURVEY_2026-10-22.md`, 계획: `docs/FIN_LAND_MIGRATION_PLAN_2026-10-22.md`
- 수집: APT 단지 매물 목록을 fin `POST /front-api/v1/complex/article/list`(커서 `lastInfo`+`seed`)로 1순위 수집. 동일매물 묶음을 펼쳐 기존 광고 단위 행 유지(헬리오시티 매매 905묶음 → 1,977행), 기존 필드로 변환해 DB·export 계약 불변. 실패 시 new.land Article API → response capture 폴백. 신규 `fin_api` mixin, `fin_article_api`·`fin_land_codec` 서비스, 캐시 fingerprint v3
- 데스크톱 컨텍스트·검색·조회 브라우저 UA를 완전한 Chrome UA(`DESKTOP_USER_AGENT`)로 통일
- 상세: front-api(agent/basicInfo)를 fin 오리진 페이지 내부 fetch로 호출(기존 `APIRequestContext`는 429), `basicInfo` 파라미터 `articleNumber`+유형 코드로 수정, m.land 상세 후보·m.land/fin HTML 진입 계획 제거
- 검색: fin autocomplete(단지 + 법정동) 우선, 실패 시 new.land `/api/search` 폴백. 주소 변형 재사용(`서울특별시 송파구 가락동` → `송파구 가락동`), 결과에 법정동 주소·좌표·단지번호 툴팁. 링크로 넣은 단지는 fin `/complex`로 이름·주소 확인
- 링크: fin `map?layer=`(lz-string) 단지·매물 링크 해석, fin `center=`와 new.land base62 `ms=` 좌표 해석, 매물 링크 → 단지 역조회는 fin `/search/articles` 우선. 단지 열기 링크 기본값 fin(`/complexes/{id}?tab=article`, 빌라는 new.land 유지)
- live smoke `fin-contract` 단계 추가, `[detail]`은 SPA가 agent를 자동 호출하지 않으면 페이지 내부 fetch로 확인
- 2차(같은 날): 지도 탐색을 fin `boundedComplexes` 구역 조회로 교체(드래그 불필요, 예전 경로의 base62 `ms=` 해석 고장도 수정), 빌라 목록을 fin `/complex/villa/article/list`로 교체(new.land 빌라 지도는 이미 단지 마커를 쓰지 않아 기존 경로가 동작하지 않았음). 없는 번호는 정보 API로 판별해 예전 경로로 넘김
- 상세: fin API 우선(`agent` → `article/key` → 매매만 `basicInfo`의 `previousDeposit`=기전세금), 못 받은 매물만 상세 화면을 엶. 같은 56건 101초 → 14초. 중개사 전화 칸에 단지 관리사무소 번호가 들어가던 문제 수정
- UI: 지도 탐색 「구역 간격」「구역마다 쉬는 시간」(fin 구역 사이 간격으로 사용), 상세 설정 문구, 단지 번호 입력 힌트(fin 주소), 지도 위치 링크에 법정동 이름 표시, 단지 열기 링크 빌라도 fin(`isVilla=true`)
- 실제 수집 스레드 종단 검증(임시 DB): 단지 3곳 4,069건·재실행 신규 0건, 지도 탐색 단지 320곳(아파트 117·빌라 203) 5,772건, 상세 API 우선 426건 포함 84.7초. 모두 complete

## 2026-10-21: updater rename-swap + clean-env hardening (v15.10)

- Windows running/just-exited EXE overwrite/delete 실패(WinError 5) 대응: 복사 후 덮어쓰기에서 2단계 이름 변경(설치본 -> 백업, 새 빌드 -> 설치본)으로 교체. 첫 이동 실패 시 설치본 유지.
- 낡은 백업은 다음 시도에서 덮어쓰기로 처리하고, 두 이동 사이 중단 시 다음 실행에서 백업 복구. 레거시 `{name}.{token}.bak` 잔재는 최선을 다해 정리.
- 헬퍼·재기동·`--preflight` 스모크 자식은 PyInstaller 부트로더 환경(`_MEI*`/`_PYI*`/`_PYINSTALLER*`)을 제거한 환경으로 실행.
- 회귀 테스트 `tests/test_update_installer.py` 8건 추가(리네임 순서·낡은 백업 덮어쓰기·중단 복구·잠긴 덮어쓰기 롤백·깨끗한 자식 환경) + CI 서브셋·릴리스 테스트에 등록.
- 릴리스: `APP_VERSION` v15.10, `docs/RELEASE_NOTES_v15.10.md`, `release.yml` 노트 경로·테스트 목록 갱신, README 배지 동기화.
- 릴리스 구성: v15.10은 아직 태그 전이라 위 updater 수정과 2026-10-22 fin.land 전환 대응을 한 릴리스로 낸다 (`docs/RELEASE_NOTES_v15.10.md`에 둘 다 수록).

## 2026-10-19: 시세 흐름 화면 개편 + 단지 비교 (v15.9)

- 메뉴 「가격 통계」 → 「시세 흐름」. 기본 거래 종류를 `매매`로 두고 단지·거래 종류·면적·기간을 바꾸면 즉시 다시 그림 (기존에는 기본값 '전체'라 첫 진입 시 그래프 대신 안내 문구만 보였고 매번 「보기」를 눌러야 했음)
- 변화 요약 띠 추가 (`src/ui/widgets/trend_summary.py`): 최근 평균, 기간 변화·등락률, 직전 기록 대비, 기간 최저~최고, 기록 일수. 계산은 Qt 무관 모듈 `src/core/services/price_trend.py`
- 기간 필터(1/3/6개월·1년·전체), 표 억/만 표기 + `매물 수`·`직전 대비` 칸, 면적이 하나뿐이면 자동 선택, 고른 거래 종류 기록이 없는 단지는 기록 있는 종류로 자동 전환(직접 고른 종류는 유지)
- 차트(`src/ui/widgets/chart.py`) 테마 대응(다크/라이트, 테마 전환 시 재렌더), `ax.clear()` 후 눈금 색이 초기화되던 문제 수정, 억/만 축, 연도 걸친 날짜 표기, 면적별 다중 시리즈 + 범례 등락률, 마지막 점 금액 라벨
- 동선: 「내 단지」 `시세 흐름 보기` 버튼, 「수집 기록」 줄 더블클릭 → 해당 단지 시세 흐름으로 이동. 단지가 모두 지워지면 이전 표·요약을 비움
- 단지 비교: 「다른 단지와 비교…」로 최대 5곳을 골라 같은 거래 종류의 평당 평균가(만원/평, 같은 날 여러 면적은 매물 수 가중 평균) 흐름을 겹쳐 그림. 기록이 없는 단지는 빠지고 상태 표시줄에 안내. 변화 요약·표는 기준 단지 값 유지
- 「매물 수집」·「지도로 찾기」 결과 표와 단지 목록 오른쪽 클릭 메뉴에 「이 단지 시세 흐름 보기」 추가
- 테스트: `tests/test_price_trend.py` 신규(CI 서브셋 등록), `test_ui_wiring` 시세 흐름 동선·단지 비교 테스트 추가, 기존 기대값 갱신

## 2026-10-19: 검색 창 종료(크래시) 수정 + 실제 주소·지도 링크 검색 (v15.8)

- `단지 찾기`·`지도로 찾기`의 `지역 찾기`에서 동/구·키워드로 검색하면 프로그램이 바로 종료되던 문제 수정. 원인은 `QThread` 슬롯에서 Playwright 브라우저 조회를 연속 실행할 때 나는 네이티브 접근 위반. 조회 실행을 데몬 일반 스레드+큐 펌프로 바꿔 같은 조건에서 크래시 없이 결과가 나오도록 수정 (실세션 재현·검증済み)
- API가 `"complexes": null`처럼 explicit null을 보내면 `TypeError`로 `검색 중...`에 멈추던 문제 수정. 늦은 자동완성 실패가 검색 결과 상태를 덮쓰던 문제도 수정 (검색 상태 우선)
- 실제 주소 검색: `서울특별시 서초구 반포동` → `서초구 반포동` → `반포동`, 번지 숫자 제거 등 변형을 순서대로 시도하고 처음 적중한 쿼리를 `더 보기`에도 유지. 429에는 변형을 소모하지 않음
- 지도 링크 붙여넣기: 단지 번호가 있는 `new.land`/`fin.land` 링크는 이름까지 조회해 체크 목록에 올리고, `ms=위도,경도,줌` 링크는 지역 행으로 바로 지정. ID도 좌표도 없는 화면 링크(fin.land `map?center=`)는 안내 문구 표시
- 회귀 테스트 22건 추가 (`tests/test_keyword_search*.py` 주소 변형·폴백·링크·종료, `tests/test_parser_module.py` fin 패턴·`ms=` 추출). 검증: compileall, Pyright 0 errors, pytest 411 passed, preflight 정상

## 2026-10-13: CI Python 3.15 단일화

- CI 매트릭스(3.11/3.14/3.15) 제거, `ci.yml`·`release.yml` 모두 Python 3.15 단일. README 설명 동기화.

## 2026-10-13: 의존성 전면 업그레이드 + CI Python 3.15

- pip index versions 확인 결과 12개 의존성이 이미 최신이라 하한 핀 4종만 상향: playwright>=1.63.0, selenium>=4.51.0, matplotlib>=3.11.2, cryptography>=50.0.2. 나머지 8종은 변경 없음.
- CI 매트릭스에 Python 3.15 추가(3.11/3.14/3.15), 릴리스 워크플로우는 3.14 → 3.15. README GitHub CI 및 릴리스 설명 동기화.
- 검증(.venv-ci, Python 3.15.0): 핀·CI동기화·릴리스 가드 통과, compileall 정상, Pyright 0 errors, CI 서브셋 269 passed, 전체 447 passed·1 skipped, preflight 정상.
- 주의: Playwright 브라우저 바이너리는 미갱신이라 실크롤링 전 playwright install chromium 동기화 필요.

## 2026-10-12: Release v15.5 실패 수정 + 재발방지 회귀 테스트

- Release 워크플로(`v15.5` 태그)의 Qt 바인딩 검사가 `python -I` 격리 모드에서 `ModuleNotFoundError: No module named 'src'`로 실패. `-I`는 cwd를 `sys.path`에서 제외하므로 `sys.path.insert(0, '.')` 추가, 재실행 성공.
- 재발방지: `tests/test_release_workflow.py` 신규 — `release.yml`·`scripts/setup_build_env.ps1`·`scripts/build_local.ps1`의 모든 `-I -c` 스니펫이 `src` 임포트 전 `sys.path`를 넣는지 검사 + 릴리스 바인딩 검사 원문을 `-I` 서브프로세스로 실행. CI 서브셋(ci.yml·ci_check.ps1)에 등록.
- 로컬 테스트는 격리 환경(`.venv-ci`) 필수 — 전역 사용자 site-packages의 `PySide6-Fluent-Widgets`가 `qfluentwidgets`를 덮으면 UI 테스트 대량 실패. 상세는 README 「GitHub CI 및 릴리스」 참고.

## 2026-10-12: 입력 검증 · 수집 중 상태 · 완료 요약 보강 + 격리 빌드 환경 (UI/UX, v15.5)

- 빌드 안전성: 전역 Python의 `PySide6-Fluent-Widgets`가 `qfluentwidgets`를 덮어써 빌드·테스트가 오염되던 문제를 격리 환경으로 해결. `scripts/setup_build_env.ps1`(`.venv-ci` 생성·Qt 바인딩 검증), `scripts/build_local.ps1`(테스트→PyInstaller→frozen preflight), `scripts/ci_check.ps1`은 `.venv-ci`가 있으면 자동 사용. 릴리스 워크플로는 `PYTHONNOUSERSITE=1` + 바인딩 검사 단계 추가
- CI 목록에 `tests/test_crawl_preflight.py` 추가(ci.yml·ci_check.ps1 동기화)

- 조건 범위: 면적·가격의 최소 > 최대를 입력 즉시 빨간 안내로 알리고, 그대로 시작하면 막고 조건 영역을 펼쳐 해당 칸으로 이동. 고르지 않은 거래 종류의 가격 칸은 꺼 두고 검증에서도 제외
- 단위 환산: 면적 옆에 평(`약 18평 ~ 25평`), 가격 아래에 억 단위(`매매 0 ~ 10억`)를 실시간 표시. 저장 값·설정 키는 그대로
- 접힌 「조건·속도 설정」 아래에 현재 조건 요약 한 줄(`적용 중: 면적 59~84㎡ · 가격 범위 지정 · 속도 보통`)
- 단지 번호 칸에 네이버 부동산 주소를 붙여넣으면 번호·주택 종류 자동 입력. 주소 일괄 추가는 읽지 못한 주소 수를 안내
- 수집 중 입력 잠금: 단지 추가·빼기, 거래 종류, 조건·속도를 잠그고 안내 문구 표시 (찾은 단지 표·결과 영역은 그대로 사용 가능)
- 시작이 거부될 때(다른 탭 수집 중, 복원 중, 범위 오류) 진행 기록뿐 아니라 토스트로 이유 표시 (모달 없음 — 예약 실행 차단 방지)
- 확인 절차: `모두 비우기`(2곳 이상), 저장하지 않은 결과가 있는 상태의 재수집, 위치를 정하지 않은 지도 탐색. 버튼·단축키(`request_start`)에만 적용되고 예약 수집(`start_crawling`)은 묻지 않음
- 지도로 찾기: 「주변까지 넓히기」 옆에 실제 탐색 화면 수(`지도 25화면`) 표시
- 완료 요약: 결과 위에 매물 수·신규·가격 변동·소요 시간과 참고 사항(조건 제외, 접속 제한 흔적, 상세 정보 누락)을 한 줄로 표시. 직접 중지한 수집은 「완료」가 아니라 「중지」로 표시하고 진행률을 100%로 올리지 않음
- 결과 화면: 정렬에 평당가·신규 추가(평당가는 숫자 기준 정렬), 현재 정렬에 체크 표시, 요약 카드 숫자에 설명 툴팁, 표 헤더 `단지 이름`/`거래 종류`로 통일
- 결과 상세 필터: 최소 > 최대 적용 차단, 최대 0(화면상 「제한 없음」)을 실제 제한 없음으로 처리, 억 단위 환산 표시
- 구현: `crawl_control_parts/preflight.py`(`CrawlerTabPreflightMixin`) 신설. 수집 엔진·DB·설정 키·공개 import 경로 변경 없음
- 회귀 테스트 `tests/test_crawl_preflight.py` 신규 12건

## 2026-10-05: UI/UX 리팩토링 (쉬운 용어 · 화면 밀도 정리 · 흐름 보완, v15.4)

- 매물 수집: 왼쪽 패널을 `수집할 단지 → 거래 종류 → 조건·속도(접힘)` 순으로 재구성하고 `수집 시작/중지/결과 저장`을 항상 보이는 하단 바에 고정. 세로 스플리터로 잘리던 문제 제거, `단지 찾기`를 기본 추가 방법으로 승격, 나머지는 `불러오기` 메뉴로 통합
- 지도로 찾기: 위도·경도 대신 `지역 찾기`(지역 이름 검색)로 위치 지정, 좌표·세부 값은 접어 둠. 예약 수집에는 `「지도로 찾기」에서 정한 위치 가져오기` 추가
- 빈 화면 안내: `EmptyStateWidget`이 아이콘만 그리던 버그 수정(제목·설명 누락). 결과/내 단지/묶음/즐겨찾기/기록/대시보드에 상황별 안내 적용, 비었을 때는 빈 표를 숨김
- 용어: complex/geo_sweep, APT/VL, DB, 크롤링, 엔진·모드 등 내부 용어를 화면에서 제거 (`src/utils/ui_labels.py`, 표는 delegate로 표시만 변환해 저장 값은 그대로)
- 상태 표시줄의 진단 수치(PW/응답/매칭/drain/marker…)는 쉬운 진행 문구로 바꾸고, 원래 수치는 진행 표시 툴팁·`last_diagnostic_text`·진행 기록에 유지
- 버그 수정: 상단 메뉴가 아이콘만 보이던 문제, 메인 창에서 여는 대화창(설정·알림 등)에 테마가 적용되지 않던 문제(`DialogThemer`), 카드 거래 종류 배지 색 깨짐(8자리 hex → `tint()`)
- 스타일: 버튼 위계 정리(보조=중립, 삭제=외곽선), 그룹 제목을 카드 안쪽으로, 공통 페이지 제목(`build_page_header`)
- 가이드 화면 재작성: Qt rich text가 그리지 못하는 둥근 상자·inline-block을 걷어내고 표 기반의 단계/2열 구성으로 정리, 공통 페이지 제목 적용
- 체크박스에 체크 표시 추가(임시 폴더에 SVG 생성), 진행 기록은 요약 보기가 기본이고 `자세히 보기`로 진단 기록 전환, 설정 고급 탭의 드문 묶음 3개는 접어 둠
- 설정 키·DB·수집 로직·단축키는 변경 없음. 문구를 검사하던 테스트만 새 문구로 갱신 (479 passed)

## 2026-10-04: 감사 지적 수정 + 키워드 검색 고도화 (v15.3)

- 키워드 단지 검색 고도화: 자동완성/검색 페이지네이션, 429 단일 재시도+30s 쿨다운, 실패 generation 가드, 지역 선택 → 지도로 찾기 중심 좌표 연동, cortarNo 기반 단일 마커 조회
- 감사 수정: 키워드 세션 생성 실패 시 드라이버/브라우저 정리(ISSUE-001), 스냅샷 워커 종료 대기 5s+캐시 flush(ISSUE-002), 카드 별 실패 시 양 탭 롤백, 사망 `retry.py` 제거·VL 사전 안내
- 회귀 테스트: `tests/test_keyword_search*.py`, `tests/test_result_filters.py`, `tests/test_geo_markers_cortar.py`, 스냅샷 대기·캐시 flush·별 롤백 (전체 479 passed + 19 subtests, Pyright 0)

## 2026-09-27: PROJECT_AUDIT.md 지적 전체 수정 (P1-P3, v15.2)

- P0 3건: 손상 geometry 검증 단일 경로 + 오프스크린 클램프, CrawlLock release(None) 분리, 즐겨찾기 DB 실패 시 UI 미반영 + 실패 통지
- P1 7건: 스냅샷 rollback, 락/저장 순서 정리, 워커·타이머 종료 정리, UnicodeDecodeError 복구, detail 풀 중단 체크, 그룹/메모 DB 보호, 알림 수치 가드
- P2 8건: 테마 독스트링 정합, export 원자 저장, 캐시 방어 복사, 탭 전환 디바운스, 에러 토스트 + 버튼 복구, 토스트 지오메트리, 단축키 중복 해제 (ISSUE-009/013/015는 추정 유지로 미변경)
- 회귀 테스트 `tests/test_audit_fixes.py` 신규 (T-001~T-010)
- Pyright 0 errors, CI 서브셋 + 신규 테스트 289 passed + 19 subtests

## 2026-09-27: 상단 라벨 명암 반전 수정 (Fluent 테마 고정 + 다크 보조텍스트 밝게)

- 원인: OS 테마 감시(3초 poll + colorSchemeChanged)가 명시적 dark/light 선택을 매번 덮어써 Fluent 내비 상단 라벨·아이콘이 반대 테마 색으로 렌더됨 (다크에서 어둡게 / 라이트에서 흰색으로)
- `src/ui/fluent/theme.py`에 핀 고정 도입: 명시 선택 시 OS 동기 무시·테마 재확인, AUTO에서만 OS 연동; `is_dark_theme()` AUTO 해소 수정
- 다크 보조 텍스트 밝게 (`design_tokens.py` + `colors.py` dark `text_secondary`)
- 재발방지: `tests/test_fluent_theme.py`에 OS 감시 덮어쓰기 회귀 테스트 추가
- Pyright 0 errors, CI subset 251 passed + 12 subtests, exe 재빌드 + `--preflight` exit 0

## 2026-09-27: 메뉴 라벨 정리 (이모지 제거·팝업 메뉴 텍스트색 명시)

- 메뉴바·팝업 메뉴 20여 곳의 이모지를 FluentIcon으로 교체
- `QMenu`에 텍스트색 토큰 명시 (테마별 팝업 가독성 보장)

## 2026-09-27: 내비 라벨 투명화 수정 (펼침 시점 연기)

- 내비 `expand()`를 창 표시 이후(`QTimer.singleShot(0)`)로 연기해 아이템 애니메이션·불투명도가 안정된 상태에서 펼치도록 변경
- 라이트/다크 캡처로 라벨 표시 재확인, 내비 회귀 테스트 통과

## 2026-09-27: Fluent 전면 재설계 (P1-P10) + CI 복구

- 좌측 내비 시작 시 펼침으로 변경 (48px 아이콘 전용 → 208px 라벨 내비, srtgo parity)
- EmptyState 아이콘을 Fluent IconWidget으로 교체, 버튼·진행 표시의 이모지 제거 후 FluentIcon 적용
- 페이지 간격·타이포를 디자인 토큰으로 통일, 카드 radius 14→8, QSS 그라디언트 잔여분 제거
- CI 실패 수정: `darkdetect>=1.4.0` 오기재 → `>=0.8.0`; 재발방지로 핀 정합 테스트 + install fail-fast
- 신규 `tests/test_requirements_pins.py`, 내비 펼침 회귀 테스트 3건
- Pyright 0 errors, CI subset 250개 통과
- QMessageBox 호출부는 기존 테스트 계약이므로 유지 (파괴적 확인은 기본 No)

## 2026-09-27: Fluent UI 정리 (DESKTOP_UI_DESIGN_RULES + srtgo 기준)

- `src/ui/fluent/design_tokens.py` 신설: spacing 4/8/12/16/24/32, 카드 radius 8, 창 크기 토큰, 시맨틱 보조 텍스트 색상
- 테마 OS 연동: `setup_app_theme()` + `darkdetect` + `colorSchemeChanged` 감시, 설정에 "시스템 연동(auto)" 추가 (`requirements.txt`에 `darkdetect`)
- 저장 기본 테마는 기존 계약 유지 (`dark`, `tests/test_managers_cache.py` 회귀 확인)
- High-DPI PassThrough (`src/main.py`), 화면 가용 영역 맞춤 초기 창 크기 + 최소 960x640
- QSS 절제: 그라디언트 제거(플랫 역할색), 카드 radius 12→8, Glassmorphism 명칭 정리
- 보조 라벨 `#888` 인라인 9곳을 토큰 헬퍼로 교체, 단축키 안내 이모지 제거
- 신규 `tests/test_fluent_theme.py` (6건) + CI subset 등록 (ci.yml / ci_check.ps1)
- Pyright 0 errors, CI subset 전체 통과

## 2026-09-25: 수집 경량 기본값 (헤드리스 + 동시 4 + lazy 풀)

- 상세 동시 조회 기본값 12 → 4, 브라우저 창 숨김(헤드리스) 기본값 끔 → 켬
- 상세 페이지 풀은 시작 시 최대 2개만 사전 생성, 수요에 따라 설정 상한까지 확장
- 기존 settings.json의 구 기본값(headed·동시 12)은 1회 마이그레이션 (로그 기록, 이후 명시적 선택 존중)
- 신규 테스트: 기본값·마이그레이션 (`tests/test_managers_cache.py`), 풀 수요 확장 (`tests/test_playwright_engine_stabilization.py`)

## 2026-09-20: SOLID 코드 분할 리팩토링 (v15.1)

- 장문 5개 파일을 단일 책임 `_parts/` 패키지로 분할, 기존 경로는 파사드로 유지 (호출부 수정 없음)
- `detail_fetcher.py` → `detail_fetcher_parts/` 11모듈 / `managers.py` → `managers_parts/` 8모듈 / `coercion.py` → `coercion_parts/` 3믹스인 / `stats_schedule.py` → 5믹스인 / `lifecycle.py` → 8믹스인
- 기계적 줄 단위 이동 + 커버리지/name-set 검증으로 코드 누락 없음 확인
- 신규 `tests/test_solid_split_facades.py` (파사드 parity 7건) + CI subset 등록
- `APP_VERSION` v15.0 → v15.1, README 배지 동기화


## 2026-09-07: Dependabot PR 병합 및 주간 봇 제거

- Dependabot PR #2–#7 squash 병합 (모두 CI quality 3.11/3.14 통과)
  - pip: `selenium>=4.48.0`, `cryptography>=50.0.1`
  - Actions: `actions/checkout@v7`, `actions/setup-python@v7`, `actions/setup-node@v7`, `softprops/action-gh-release@v3`
- `main` 이외 원격 브랜치 정리 (Dependabot head는 병합 후 삭제)
- `.github/dependabot.yml` 삭제: 데스크톱 앱에 주간 버전 PR이 쌓이기만 해서 비활성. 하한은 `requirements.txt` / 워크플로에서 직접 올림
- README·`docs/RELEASE_UPDATES.md`에 CI/릴리스 액션 및 Dependabot 비활성 상태를 맞춤

## 2026-08-13: Light-mode cards + Fluent binding guard

- 라이트 모드 매물 카드가 흑색 배경으로 남던 문제: `ArticleCard` objectName/`QFrame#articleCard` QSS, 불투명 surface 토큰, `CardViewWidget.set_theme`로 재렌더
- 테마 전환 시 기존 카드를 다시 그려 라이트/다크 배경·본문색을 맞춤
- `PySide6-Fluent-Widgets`가 `qfluentwidgets`를 덮어쓰면 패키징 EXE가 `No module named 'PySide6'`로 실패. spec/preflight가 PyQt6 변종을 강제
- `README.md` / `PROJECT_AUDIT.md`에 설치·빌드 주의 명시

## 2026-08-12: Docs / spec / gitignore sync + push prep

- `naverland-scrapper.spec`: 2026-08-12 사이트 계약 모듈 hiddenimport 핀·주석
- `.gitignore`: 제품 docs/src 추적 규칙 명시, 에이전트 문서 삭제 상태 유지, 세션/도구 덤프 패턴 보강
- `README.md`: 확장 컬럼·패키징 메모·survey 링크 정합
- `PROJECT_AUDIT.md` / `docs/NAVER_LAND_SURVEY_2026-08-12.md` 조치 완료 상태 유지
- 에이전트 문서(`claude.md` 등)는 저장소 미추적 (로컬만 존재 가능)

## 2026-08-12: Remaining reform sweep (settings/session/smoke/fields)

- 설정: `detail_front_api_only` (HTML 생략·API만) 기본/고급 배선 + thread kwargs
- 목록 필드: `상세주소`, `직거래`, `중개ID` + 컬럼/export
- front-api 세션 워밍: new.land goto + `/front-api/v1/auth/si`
- live-smoke: `geo-contract`(`b=`), `realtorName=yes/no`, 마커 DOM 실패 시 API 캡처만으로 ok 허용
- 카드: 확인일·중개소명 메타 한 줄
- 앱 종료: `crawl_lock.force_release`
- survey 체크리스트 완료 동기화

## 2026-08-12: Audit fix plan (Phase 1–3)

PROJECT_AUDIT 권고 전면 반영:

### 1단계 진단·안정성

- mixin rebind globals 가드 테스트 `tests/test_playwright_engine_globals.py`
- 상세 통계: `detail_list_meta_only` / `detail_host_unreachable` / `detail_429` + finish 로그
- 상세 워커: 429·host 불안정 시 워커 축소, 배치 조기 중단, **입력 순서 보존**
- front-api-only (`prefer_front_api_only`) 경로

### 2단계

- geo `single-markers/2.0` 직접 호출 + DOM 전환 실패 시 API 폴백
- live-smoke: fin HTML dead를 overall fail에서 제외(host-health degraded)

### 3단계

- 결과 컬럼/export: 동일주소최고·최저, 확인유형
- name_lookup: complexes overview API 우선
- README / Claude 문서 동기화

## 2026-08-12: Naver site drift P0 (geo b=, list realtor, fin degrade)

### 라이브 관측

- `new.land` Article API / single-markers / overview 정상
- `fin.land` HTML(`/`, `/map`, `/articles/*`) → `financial.pstatic.net/404` (자동화 경로)
- geo: 사이트는 거래유형 키 **`b=`** 유지, 앱이 쓰던 **`tradeTypes`는 URL에서 소실**
- 목록 JSON에 `realtorName` 등 존재하나 앱 미매핑

### 코드

- `src/core/services/site_contract.py` — 호스트·geo/complex URL·front-api 계약
- geo scan / complex page URL: `a` + `b` + `e=RETAIL` (`build_geo_map_url` / `build_complex_page_url`)
- `normalize_article_payload`: `realtorName`→`부동산상호`, 동일주소 최고/최저, 확인유형
- entry plan 기본: `direct` + `new_home` only (`playwright_allow_fin_m_entry_plans` 로 레거시 복구)
- desktop warmup: `new.land` 단독 (fin/m 홈 스킵)
- detail: fin 404 시 m 연쇄 축소, list 중개명 empty wipe 방지, list-partial 상태
- Selenium complex URL도 `b=` 정렬
- 문서: `docs/NAVER_LAND_SURVEY_2026-08-12.md`

### 검증

- `tests/test_site_contract.py` 추가, normalize/detail 테스트 확장

## 2026-08-05: Fix CI Pyright (Fluent prepare_page types)

- Root cause: `prepare_page()` returned bare `QWidget`, so `crawler_tab`/`geo_tab`/… lost concrete types (75 pyright errors on `test_ui_wiring` + menu Optional).
- Fix: `TypeVar` on `prepare_page`; null-safe `QMenu.addAction`/`addMenu` in result toolbar.
- Recurrence: `scripts/ci_check.ps1` + CI comments; run `powershell -File scripts/ci_check.ps1` before UI pushes.

## 2026-08-05: Theme contrast + slim PyInstaller

- 라이트 모드: 도메인 QSS에서 bare `QWidget` 배경/색 강제 제거 → Fluent 입력·카드 검은 깨짐 완화
- 가이드: 테마별 HTML(`src/ui/guide_content.py`)로 다크/라이트 본문 대비 확보, 테마 전환 시 재렌더
- `naverland-scrapper.spec` 슬림 설계: playwright 전량 collect 중단, selenium/devtools 옵션화, ML 스택 exclude+TOC 필터
- README 슬림 빌드 env 표 보강

## 2026-08-05: Docs / Spec / Gitignore sync (Fluent push)

- `README.md` / `PROJECT_AUDIT.md` / `docs/NAVER_LAND_SURVEY_2026-08-04.md`: Fluent 네비·설정 기본/고급·테스트 수 정합
- `naverland-scrapper.spec`: 2026-08-05 Fluent hiddenimport 메모 갱신
- `.gitignore`: OS junk, egg-info, `.env.*`, zip 산출물, 에이전트 로컬 문서 패턴 보강 (제품 `src/ui/fluent/` 는 추적)
- 에이전트 문서(`claude.md` 등) 미추적 상태 유지

## 2026-08-05: Fluent UI / UX refactor (shell + simplify)

- `PyQt6-Fluent-Widgets` 도입 (`qfluentwidgets`), 좌측 `NavigationInterface` + 페이지 스택
- 수평 탭 10개 → 그룹 구분 네비(수집 / 보관함 / 분석 / 자동화 / 가이드·설정)
- 설정 UI: **기본 / 고급** progressive disclosure (엔진·타임아웃·워커는 고급)
- 매물 수집: 좌측 우선순위 재배치, 면적·가격 필터 접기, 엔진 콤보 숨김(설정 단일 소스)
- 결과 툴바: 검색·뷰 전환 중심, 묶기/정렬/고급필터/표시항목은「더보기」메뉴
- 호환: `TabCompatBridge`로 기존 `tabs.*` / 탭 인덱스 테스트·믹신 유지
- 패키징: `qfluentwidgets` / `qframelesswindow` hiddenimports
- 검증: UI 관련 pytest 94 passed (전체 스위트는 동일 세션에서 재실행)

### 후속 (지도·공통 컴포넌트)

- 지도 탭: 위치/범위 1차 노출, 칸 간격·대기는 접기 옵션
- `SearchBar` → Fluent `SearchLineEdit` (가능 시), `show_toast` → InfoBar 우선
- 내 단지 / 단지 묶음 / 예약·기록·통계 버튼 라벨 정리
- 검증: pytest 전체 재실행

### 후속 (대시보드·카드)

- `StatCard` KPI 카드 재구성(좌측 액센트 바, 테마 연동)
- 대시보드/요약 카드/즐겨찾기 라벨 정리, EmptyState 통일
- `ArticleCard` 서피스 스타일 정돈(상단 거래유형 액센트)
- 도메인 QSS는 콘텐츠 스택에만 적용 (네비 비간섭)

## 2026-08-04: Docs / Spec / Gitignore Sync

- `README.md`: 탭 이름·전역 수집 락·실행/빌드/문서 링크를 코드와 맞춤
- `docs/NAVER_LAND_SURVEY_2026-08-04.md`: 옵션·락·테스트 반영 체크리스트 갱신
- `naverland-scrapper.spec`: 2026-08-04 모듈 추가에 대한 번들 메모 갱신 (추가 hiddenimport 불필요)
- `.gitignore`: `agent-tools/`, `pyright_src*` 명시; 프로젝트 `docs/`·루트 감사 문서는 추적 유지
- 에이전트 전용 문서(`CLAUDE.md` 등)는 계속 미추적 (이전 커밋의 문서 삭제/언트랙 상태 유지)

## 2026-08-04: Audit Fixes (Lock, Feedback, Docs)

### 1단계 안정성

- 전역 수집 락(`src/core/crawl_lock.py`): 매물 수집·지도 탐색이 DB를 동시에 쓰지 않도록 상호 배제
- 예약 수집도 락/실행 중 탭을 확인해 건너뜀
- 수집 완료 로그에 상세 skip·상한·상세 off·목록 API 실패 사유 요약 추가

### 2단계 UX

- 「표시 항목」메뉴: 닫기만으로는 저장하지 않고, 체크 변경 시에만 설정 저장
- `detail_cap_truncated` / `detail_enrichment_disabled` 통계 분리

### 3단계 구조·문서

- 탭/설정 탭 라벨 상수화 (`src/utils/ui_labels.py`)
- README 주요 설정 표를 실제 옵션에 맞게 갱신
- 일부 `except Exception` 범위를 구체 예외로 축소 (finish/start/column hide)

### 검증

- 단위 테스트: crawl lock, finish 요약, 기존 스위트 — `pytest` **328 passed**

## 2026-08-04: Options, Tabbed Settings, Light UI

### 옵션 (DB 무변경)

- 수집: `include_pre_sale_rights`, `detail_enrichment_enabled`, `detail_enrichment_max_per_complex`, `detail_front_api_enabled`, `article_api_page_delay_ms`
- 표시: `result_extra_columns`, `card_show_extra_meta`
- sanitize 클램프(워커≤16, delay≤2000, 상세 상한≤500) 및 확장 컬럼 id 화이트리스트
- CrawlerThread / complex·geo 시작 경로에 `collection_runtime_kwargs` 연결

### UI

- 설정 다이얼로그를 **일반 | 수집 | 성능 | 지도 | 표시** 탭으로 분리
- 결과 테이블 확장 컬럼(확인일·동·타입명 등) 추가, **기본 숨김**, 툴바「컬럼」메뉴·설정 동기화
- 엑셀 템플릿에 메타 컬럼 추가(기본 off)
- 카드 뷰: 동/타입명 한 줄(중개 연락처 제외)
- 가이드 탭에 옵션 요약 섹션

### 경량 원칙

- article_history 등 DB 스키마 확장 없음
- OPST 미도입, PRE 기본 off, 확장 컬럼 기본 숨김

### 검증

- `pytest` **322 passed**

## 2026-08-04: Naver Land Site Survey And Compatibility

### 조사

- `docs/NAVER_LAND_SURVEY_2026-08-04.md`에 Npay/`new.land`/`fin.land`/`m.land` 현황과 앱 갭을 정리했습니다.
- CodeGraph + 라이브 Playwright 프로브 기준: 목록 Article API는 유지, 상세 HTML은 404/map 빈발, `front-api/v1/article/agent` 등이 상세 보강의 실경로입니다.

### 상세 보강 (P0)

- `detail_fetcher`가 DOM 실패 시에도 `front-api` agent/basicInfo를 request 컨텍스트로 보충 조회합니다.
- agent JSON 키 집합(중개소/전화 nested 등)을 확장하고, 응답 캡처 필터에 `front-api`를 명시했습니다.
- m.land detail URL은 fin 리다이렉트 환경에 맞춰 후순위로 유지합니다.

### 목록·Geo·Rate limit

- `normalize_article_payload`에 `확인일`, `동`, `타입명`, `동일주소건수`, `정보제공` 및 매물 좌표 보강을 추가했습니다.
- Geo 스캔 URL의 `a=`를 `APT:ABYG:JGC` / VL 복합 타입(+ `e=RETAIL`)으로 사이트 기본값과 정렬했습니다.
- Article API 페이지 간 짧은 delay, 429/`TOO_MANY_REQUESTS` 구분 실패 통계를 추가했습니다.
- `article_api_real_estate_type(..., include_pre=)` 옵션을 추가했습니다(기본 false).

### 검증

- 단위 테스트: detail front-api, normalize 메타 필드, PRE 옵션 — `pytest` **319 passed**
- live-smoke: `logs/live-smoke-after-naver-survey.json` — detail-fields `parse_state=success`, `core_field_count=3`, agent/network 응답 보충 확인

## 2026-06-09: Performance And Structure Refactor

### 수집 성능

- Playwright complex 수집에 Article API fast path를 추가했습니다.
- API 실패, 비정상 payload, 403/404/429, 네트워크 예외는 기존 response-capture 경로로 fallback합니다.
- API 200 + 빈 목록은 확정 empty로 처리합니다.
- response-capture는 article API 응답 감지 시 조기 종료합니다.
- 마지막 성공 entry plan을 우선 시도하되 실패 시 기존 plan을 유지합니다.

### DB 성능

- `price_snapshots` 정규화/중복 제거 migration을 추가했습니다.
- `(snapshot_date, asset_type, complex_id, trade_type, pyeong, price_metric, legacy_monthly)` unique index를 추가했습니다.
- `add_price_snapshots_bulk`를 memory dedupe + `executemany INSERT ... ON CONFLICT DO UPDATE`로 바꿨습니다.
- disappeared article 조회/mark 경로용 covering index를 추가했습니다.
- SQLite connection pool에 `temp_store`, `cache_size`, `mmap_size` PRAGMA를 best-effort 적용합니다.

### 사용자 체감 성능

- 가격 스냅샷 저장을 UI 완료 처리 이후 worker로 넘깁니다.
- 결과 테이블 렌더링 설정값을 batch 단위로 캐시합니다.
- dashboard lazy 생성과 첫 열기 성능을 유지했습니다.

### 구조 분리

- `src/utils/mixin_rebind.py` 공통 rebind 유틸을 추가했습니다.
- DB, Playwright, CrawlerTab, parser, live smoke, dashboard, styles를 facade + `*_parts/` 구조로 분리했습니다.
- 기존 공개 class/function import 경로는 유지했습니다.
- `tests/test_rebind_methods.py`를 MRO 기반 nested mixin 검사와 facade import smoke로 확장했습니다.

### 검증

- `python -m pytest -q` -> `287 passed`
- `python scripts/perf_baseline.py` 통과
- `python app_entry.py --live-smoke --smoke-headless --live-smoke-detail-fields --smoke-json-log logs/live-smoke-after-structure.json` 통과

## 현재 운영 메모

- 신규 크롤링 의존성은 추가하지 않았습니다.
- Scrapling은 도입하지 않았고 기존 Playwright/SQLite/UI 구조를 유지합니다.
- PyInstaller spec에는 추가 hidden import/data 변경이 필요 없습니다.
- `.gitignore`의 기존 generated artifact 규칙은 현재 변경에도 충분합니다.
