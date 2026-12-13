# 프로젝트 개선 계획

기준일 2026-12-12 · `main` / `52aa08a` · 앱 버전 `v15.15`

**최우선 작업은 지도 탐색의 누락을 완료 상태에 반영하는 것, 화면에 보이는 목록만 정확히 저장하는 것, 수집 종료 상태를 일관되게 전달하는 것이다.** 세 작업 모두 기존 흐름을 활용하며 외부 서비스나 새 런타임 의존성이 필요 없다. 예약 수집은 그다음에 수동 화면과 입력을 분리하고, 앱을 다시 열어도 실행 결과를 확인할 수 있도록 보완한다.

## 1. 현재 프로젝트 평가

네이버 부동산의 아파트·빌라/연립 매물을 Windows에서 수집하고, 관심 단지의 호가와 변동을 로컬에서 확인·저장하는 도구다. 검색에서 수집, 단지 묶음, 예약, 시세 확인, 파일 저장까지 일상 흐름을 갖췄다. 다음 단계의 가치는 수집 범위를 넓히기보다 **결과가 얼마나 완전하고 최신인지 확인하고, 사용자가 같은 관심 대상을 반복해서 관리하는 비용을 낮추는 데** 있다.

### 문서와 분석 범위

- [README](README.md), [AGENTS](AGENTS.md), [Desktop UI Design Rules](DESKTOP_UI_DESIGN_RULES.md), [기존 감사](PROJECT_AUDIT.md), [2차 감사](PROJECT_AUDIT_02.md), [감사 후속](docs/AUDIT_FIXES_2026-10-18.md), [fin 전환 설계](docs/FIN_LAND_MIGRATION_PLAN_2026-10-22.md), [12월 6일 실측](docs/NAVER_LAND_SURVEY_2026-12-06.md), [v15.15 릴리스 노트](docs/RELEASE_NOTES_v15.15.md), [업데이트 절차](docs/RELEASE_UPDATES.md), [성능 조사](docs/FAST_ANYTHING_BOTTLENECK_ANALYSIS_2026-12-02.md), CI·PyInstaller 설정을 검토했다. 프로젝트에서 적용할 `CLAUDE.md`와 `GEMINI.md`는 확인되지 않았다.
- CodeGraph MCP로 진입점, Qt 시그널, 엔진, 이력·통계, 내보내기 흐름을 먼저 확인했다. `codegraph status`에서 인덱스 최신 상태(295개 파일)를 확인했고, 동적으로 연결되는 시그널 및 모듈 경계는 소스와 테스트로 대조했다.
- 아래 **확인**은 현재 소스, 테스트 또는 로컬 모의 실행의 근거다. **가설**은 실사용 빈도·성능·향후 가치처럼 아직 측정하지 않은 판단이다. 외부 서비스의 최근 동작은 저장소의 12월 6일 실측 기록까지만 인용했다.

### 핵심 구조와 이미 제공되는 기능

| 흐름 | 구현 및 연결 |
| --- | --- |
| 시작·배포 | [app_entry.py](app_entry.py) → [src/main.py](src/main.py) → [RealEstateApp](src/ui/app.py). 경로 초기화·사전 점검, GUI, 진단 CLI를 제공한다. [PyInstaller 설정](naverland-scrapper.spec)과 [릴리스 워크플로](.github/workflows/release.yml)에 Windows 패키징 및 업데이트 연결이 있다. 서명 매니페스트·파일 해시 검증과 교체 실패 시 롤백이 구현돼 있다. |
| 검색·수집 | [parser.py](src/core/parser.py), [search.py](src/ui/dialogs/search.py), [batch.py](src/ui/dialogs/batch.py)에서 URL·단지 검색·일괄 등록을 지원한다. [CrawlerTab](src/ui/widgets/crawler_tab.py)과 [GeoCrawlerTab](src/ui/widgets/geo_crawler_tab.py)은 [CrawlerThread](src/core/crawler.py)와 [CrawlLock](src/core/crawl_lock.py)을 공유한다. 주 경로는 [Playwright](src/core/engines/playwright_engine.py)의 fin 목록·지도 조회 및 상세 보강이다. Selenium 폴백은 지원 범위가 좁고 DOM 결과는 부분 수집으로 다룬다. 지도에서 지역 검색, 구역 수 표시, 발견 단지 자동 등록, 후속 매물 수집이 이미 연결돼 있다. |
| 결과·보관 | [collection_result.py](src/core/services/collection_result.py), [history_alerts.py](src/core/crawler_parts/history_alerts.py), [SQLite 계층](src/core/database.py)에서 관측과 이력, 소멸 판정의 범위를 관리한다. 전체 일별 가격 통계는 신선하고 필터 없는 완전 수집을 기준으로 갱신하고, DB 관측일은 UTC를 따른다. 표·카드, 중복 묶기, 검색·고급 필터, 필터 프리셋, 최근 수집 조건 복원, 즐겨찾기·메모, Excel·CSV·JSON의 표시 목록/전체 결과 저장이 있다. |
| 분석·자동화 | [stats_history.py](src/ui/app_parts/stats_schedule_parts/stats_history.py)와 [price_trend.py](src/core/services/price_trend.py)에 가격 추이, 면적·기간·월세 지표 선택, 최대 5단지의 평당가 비교가 있다. 내 단지·수집 결과·수집 기록에서 시세 화면으로 이동할 수 있다. [schedule_run.py](src/ui/app_parts/stats_schedule_parts/schedule_run.py)에 일일 단지 묶음/지도 예약, 슬롯 중복 방지, 건너뜀 요약이 있고 [tab_setup.py](src/ui/app_parts/tab_setup.py)에 지도 조건 가져오기가 있다. 가격 조건 알림 설정·로컬 알림·일 단위 중복 제거도 이미 제공한다. |
| 운영·복구 | DB 백업·복원 및 유지보수 모드, 캐시 TTL·음성 캐시, 상세 수집 한도, 기본·고급 설정, 설정 쓰기 합치기, 로그 정리, 사전 점검 및 선택 실행형 라이브 스모크가 있다. 기존 감사에서 제기한 경로 오류 처리·지속 실패 슬롯 기록·빈 링크 가드도 현재 버전에 반영돼 있다. |

### 문서와 구현의 차이

| 항목 | 대조 결과 |
| --- | --- |
| 수집 기록의 신규·변동 건수 | README는 조회를 안내한다. 실제 기록 표와 조회 SQL은 단지, 종류, 방식, 상태, 거래 유형, 총 매물 수, 시각 등을 표기한다. 신규·변동의 실행별 건수를 조회하는 기능은 확인되지 않았다. 진단 JSON에는 거래 유형별 상태와 수집 건수 등이 있다. [수집 기록 화면](src/ui/app_parts/tab_setup.py#L452) · [조회 SQL](src/core/database_parts/crawl_snapshot_parts/crawl_history_ops.py#L103) |
| JSON과 DB의 보존 범위 | README의 「원본」은 현재 수집 결과의 전체 항목이라는 의미로 읽는 것이 정확하다. JSON은 정규화된 결과 항목을 내보내며 HTTP 응답을 그대로 보관하지 않는다. DB는 단지, 최신 매물 상태·가격 비교 기준, 일별 집계 등을 보관한다. [JSON 내보내기](src/core/export.py#L425) · [DB 스키마](src/core/database_parts/schema_parts/tables.py) |
| 사라진 매물 | 대시보드의 수치는 수집에서 관측되지 않은 매물 상태를 활용한다. 실제 거래 완료 여부를 확인하는 데이터는 이 흐름에 없다. 안내는 「최근 수집에서 미관측」으로 통일하고 매물 호가의 집계 기준과 구분할 필요가 있다. [대시보드](src/ui/widgets/dashboard_parts/dashboard_widget.py#L249) · [판정 로직](src/core/database_parts/article_parts/disappeared_ops.py) |
| 지원 및 최신 문서 | README의 Python 3.11 이상과 CI의 3.15 단일 검증은 서로 양립한다. 다만 3.11 실행·설치의 현재 보증 근거는 CI에 없다. 문서 인덱스가 11월 25일을 최신 실측, v15.11을 현재 버전으로 표시하지만 저장소에 12월 6일 실측과 v15.15 릴리스 노트가 있다. [문서 인덱스](docs/README.md) · [CI](.github/workflows/ci.yml) |

## 2. 구현 가치 및 우선순위

ROI는 사용자 영향, 사용 빈도에 대한 가설, 기존 코드 재사용, 구현·회귀·유지 비용을 종합한 상대 판단이다. P0는 즉시 대응이 필요한 광범위한 장애나 데이터 손실, P1은 가까운 릴리스의 정확성·핵심 흐름 개선, P2는 후속 가치 개선, P3는 수요와 측정 결과를 보고 결정할 항목이다. 이번에 확보한 근거로 P0를 부여할 항목은 없다.

| ID | 제안 및 분류 | 난이도 | 유지보수 | ROI | 우선순위 | 단계 |
| --- | --- | --- | --- | --- | --- | --- |
| E1 | 지도 탐색의 잘림과 부분 결과 처리 · 데이터 품질 | Medium | Low | High | P1 | 1 |
| E2 | 화면과 일치하는 표시 목록 내보내기 · 정확성·UX | Medium | Low | High | P1 | 1 |
| E3 | 수집 종료 메시지와 저장 상태 일치 · 신뢰성·UX | Low | Low | High | P1 | 1 |
| E4 | 수동 화면과 독립적인 예약 수집 조건 · 설정·자동화 | Medium | Medium | High | P1 | 2 |
| E5 | 실행 단위 결과 확인 · 운영·기능 연계 | Medium | Medium | High | P2 | 2 |
| E6 | 대량 내보내기 응답성 계측과 개선 · 성능 | Medium | Medium | Medium | P2 | 2 계측 / 4 구현 판단 |
| V1 | 지원 하한 확인과 문서 정합성 · 검증·유지보수 | Low | Low | Medium | P2 | 1 |
| N1 | 지도에서 발견한 단지를 묶음으로 저장 · 신규 기능 | Medium | Low | High | P2 | 3 |
| N2 | 로컬 작업환경 백업 묶음 · 신규 기능 | High | Medium | Medium | P3 | 4 조건부 |

## 3. 기존 기능 보완 및 검증

### E1. 지도 탐색의 잘림과 부분 결과 처리

- **확인** — fin 구역 조회는 10페이지 상한에 도달하면 카운터와 로그를 남기고 성공으로 반환한다. 다음 페이지가 있다고 응답했는데 커서가 비어도 성공으로 반환한다. 상한 경로와 빈 커서 경로 모두 모의 실행에서 확인했다. 이 경로는 단지별 매물 목록의 페이지 상한 처리와 별개다. 따라서 지역 범위가 잘렸어도 완료 안내가 나올 수 있다. 이미 발견한 개별 단지의 목록이 완전할 수 있으므로 그 단지의 수치 자체가 잘못됐다고 단정할 근거는 없다.
- **구현·재사용** — 구역 결과에서 정상 종료·실패·상한·연속 조회 불가를 구분하고 대상 자산·거래 유형별 미탐색 범위를 기록한다. 수집한 매물은 표시·내보내기에 유지한다. 첫 버전은 기존 지도 안전 모드와 통계 저장 가드를 사용해 범위 잘림을 처리하고, 발견 단지의 완전한 목록을 별도로 확정해도 되는지는 정책 테스트가 있는 후속 작업에서 판단한다. 첫 요청 실패에 대한 기존 폴백과 중간 실패 처리를 유지한다. [fin_markers.py](src/core/engines/playwright_parts/geo_mode_parts/fin_markers.py#L34) · [scan.py](src/core/engines/playwright_parts/geo_mode_parts/scan.py#L80) · [collection_result.py](src/core/services/collection_result.py#L102)
- **효과·위험** — 사용자는 수집 범위가 잘린 이유를 확인하고 줌이나 탐색 범위를 조정할 수 있다. 안전 모드를 재사용하면 일부 발견 단지의 자동 등록·이력이 보수적으로 보류될 수 있으므로 UI에서 그 범위를 명시한다. 요청량을 늘리는 자동 구역 세분화는 후순위에 둔다.
- **완료·검증** — 정상 완료, 명시적 빈 응답, 상한, 다음 커서 누락, 첫 페이지 실패, 중간 실패, 사용자 중지를 모의 응답으로 검증한다. 상한·커서 누락에서 부분 상태가 표시되고 기존 통계·소멸 상태가 보호되며 유효 매물은 내보낼 수 있어야 한다. [fin 테스트](tests/test_fin_land.py) · [수집 무결성 테스트](tests/test_collection_integrity.py) · [지도 연결 테스트](tests/test_geo_tab_wiring.py)

### E2. 화면과 일치하는 표시 목록 내보내기

- **확인** — `_visible_export_items`는 숨긴 행을 건너뛴 뒤 결과가 비면 전체 후보를 반환한다. 모든 행을 숨긴 모의 표에서 표시 목록 1건이 반환됐다. 행 매칭은 URL을 이용하고, 키가 없거나 매칭에 실패하면 별도 후보 목록에서 행을 취한다. 이 경로는 정렬·빈 URL·중복 묶기 상태를 함께 다룰 때 다른 항목이 저장될 위험이 있다.
- **구현·재사용** — 결과 모델에 이미 쓰는 검색·고급 필터·묶기 결정을 재사용하고, 정렬된 행이 가리키는 안정적인 항목 키로 내보내기 스냅샷을 만든다. 카드도 현재 필터가 적용된 결과를 사용한다. 0건은 저장 파일을 만들지 않고 기존 비모달 알림을 사용해 「조건에 맞는 매물이 없습니다」로 안내한다. 명시적으로 고른 전체 원본 경로, 열 템플릿, 원자적 파일 교체는 공유한다. [io_actions.py](src/ui/widgets/crawler_tab_parts/io_actions.py#L64) · [table_rows.py](src/ui/widgets/crawler_tab_parts/result_render_parts/table_rows.py) · [card_sync.py](src/ui/widgets/crawler_tab_parts/result_render_parts/card_sync.py) · [export.py](src/core/export.py)
- **효과·위험** — 좁힌 매물만 저장할 수 있어 보고서 재작업과 의도하지 않은 행 포함을 줄인다. 카드·표의 순서 및 묶음 대표 행 정의가 달라지면 사용자 기대가 바뀔 수 있으므로 기존 표시 정책부터 테스트로 고정한다.
- **완료·검증** — 검색 0건, 표·카드 전환, 검색 디바운스 직후 저장, 정렬, 같은 URL·빈 URL, 묶음 켜기·끄기에서 출력 항목과 순서를 비교한다. 전체 결과 저장의 건수와 Excel·CSV·JSON 기존 형식도 검증한다. [검색·필터 테스트](tests/test_result_filters.py) · [UI 연결 테스트](tests/test_ui_wiring.py) · [내보내기 테스트](tests/test_export_module.py)

### E3. 수집 종료 메시지와 저장 상태 일치

- **확인** — 수집 탭이 부분·중단 상태를 상태바에 보낸 뒤 `data_collected`도 보낸다. 공통 앱 핸들러는 데이터 갱신 후 상태바를 일반 완료 또는 조건 불일치 문구로 덮어쓴다. 지도 탭은 공통 핸들러 이후 별도 상태를 다시 발행한다. 목록 표시 및 가격 통계 저장은 다른 상태일 수 있다. 확정 0건으로 가격 스냅샷을 교체하는 경로에서는 DB의 0 반환이 정상 처리와 쓰기 실패 모두를 의미하므로 종료 상태를 연결할 때 결과 계약을 명확히 해야 한다. [스냅샷 저장 UI](src/ui/widgets/crawler_tab_parts/crawl_control_parts/snapshot_worker.py#L14) · [스냅샷 쓰기](src/core/database_parts/crawl_snapshot_parts/price_snapshot_write_ops.py#L64)
- **구현·재사용** — 기존 진행 상태와 `snapshot_block_reason`을 이용해 종료 요약이 상태바·수집 요약을 결정하도록 한다. `data_collected`의 대시보드·보관함 갱신 시그널 계약은 유지한다. 통계 보존·저장 실패와 완전한 0건을 구분하고, 캐시로 표시한 결과에는 신선도 또는 통계 미갱신 사유를 표시한다. [finish.py](src/ui/widgets/crawler_tab_parts/crawl_control_parts/finish.py#L33) · [timers_events.py](src/ui/app_parts/lifecycle_parts/timers_events.py#L19) · [geo_crawler_tab.py](src/ui/widgets/geo_crawler_tab.py#L784)
- **효과·위험** — 중단·실패가 빈 검색 결과로 읽히는 상황을 막는다. 수집 후 데이터 갱신이나 저장 허용 정책을 메시지 변경과 함께 바꾸면 회귀가 생길 수 있으므로 상태 전달에 집중한다.
- **완료·검증** — 성공, 확정 0건, 부분, 중단, 캐시 포함, 저장 실패를 일반·지도 탭에서 끝까지 보낸 뒤 마지막 상태바·통계 보존·대시보드 갱신을 확인한다. [완료 요약 테스트](tests/test_finish_summary.py) · [무결성 테스트](tests/test_collection_integrity.py) · [UI 연결 테스트](tests/test_ui_wiring.py)

### E4. 수동 화면과 독립적인 예약 수집 조건

- **확인** — 예약 설정은 시간·대상 묶음·지도 조건을 저장한다. 거래 종류와 수집 가격·면적 필터는 실행 시 수동 수집 탭의 컨트롤에서 읽는다. 단지 묶음 모드는 수동 대기 목록을 비우고 예약 대상을 채우며, 시작이 실패하거나 차단된 일부 분기에서만 이전 목록을 복원한다. 슬롯 중복 방지와 지속 실패·busy 처리 및 지도 조건 가져오기는 구현돼 있다.
- **구현·재사용** — 예약 화면에 거래 유형과 수집 필터 정책을 직접 저장·표시한다. 새 예약은 거래 유형을 명시하고 전체 통계가 필요한 사용자가 필터 미적용을 선택할 수 있게 한다. 기존 설정은 첫 사용 전 현재 동작을 요약하고 명시 설정으로 전환할 수 있도록 한다. 두 탭의 입력 검증을 공유하고 예약 요청 데이터로 수집을 시작해 수동 대기 목록이 바뀌지 않게 한다. 수집 엔진 등 공통 설정은 그대로 참조한다. [schedule_config.py](src/ui/app_parts/stats_schedule_parts/schedule_config.py) · [schedule_run.py](src/ui/app_parts/stats_schedule_parts/schedule_run.py#L144) · [schedule_normalize.py](src/core/managers_parts/schedule_normalize.py) · [start_stop.py](src/ui/widgets/crawler_tab_parts/crawl_control_parts/start_stop.py) · [geo_crawler_tab.py](src/ui/widgets/geo_crawler_tab.py#L476)
- **효과·위험** — 수동 검색 조건을 바꿔도 야간에 다른 종류의 매물이 수집되거나 통계 갱신이 빠지는 일을 줄인다. 기존 예약의 필터 의미, 수동 목록·선택 유지, 지도·단지 경로의 공통 검증이 주요 호환성 위험이다.
- **완료·검증** — 오래된 설정으로 재시작한 경우, 두 모드의 예약 조건 저장 후 수동 화면 변경, 성공·실패 후 목록 유지, 무인 팝업 방지, busy·빈 그룹·슬롯 중복·UTC/로컬 날짜 경계를 임시 DB와 가짜 시계로 검증한다. [슬롯 정책 테스트](tests/test_schedule_slot_policy.py) · [지도 연결 테스트](tests/test_geo_tab_wiring.py) · [UI 연결 테스트](tests/test_ui_wiring.py)

### E5. 실행 단위 결과 확인

- **확인** — 단지별 `crawl_history`에 `diagnostics_json`으로 실행 ID, 필터 여부, 거래별 진단 등을 저장한다. 기본 목록은 최근 100개 단지 행을 읽고 진단 JSON은 읽지 않는다. 예약에는 마지막 시작 슬롯과 일부 건너뜀 요약이 남는다. 단지 이력 행이 생기지 않는 0대상·초기 오류·안전 모드 분기와 실행 결과를 단일 기준으로 조회할 수 없다.
- **구현·재사용** — E3의 종료 상태로 실행별 시작·종료, 출처(수동/예약), 결과, 대상 범위·건수, 주요 사유, 통계 저장 결과를 표시한다. 임시로 남는 진행 상태는 다음 앱 시작 시 「종료 미확인」으로 해석한다. 새 실행에서 단지 행이 0건이어도 남겨야 하는 최소 실행 레코드를 정의하고, 기존 이력은 JSON의 실행 ID가 있을 때만 연결한다. 과거 행에 없는 신규·변동 건수를 추정해서 채우지 않는다. 수집 기록 행의 시세 이동을 유지하고, 기본 화면에서는 실패 사유와 다음 행동을 먼저 보여 준다. [history_alerts.py](src/core/crawler_parts/history_alerts.py#L74) · [crawl_history_ops.py](src/core/database_parts/crawl_snapshot_parts/crawl_history_ops.py#L103) · [stats_history.py](src/ui/app_parts/stats_schedule_parts/stats_history.py#L59) · [schedule_run.py](src/ui/app_parts/stats_schedule_parts/schedule_run.py)
- **효과·위험** — 앱 재시작 뒤 예약이 성공했는지, 어떤 단지가 빠졌는지, 통계가 갱신됐는지 확인할 수 있다. 실행별 SQLite 레코드를 추가한다면 쓰기 실패, 중복 종료 이벤트, 백업·마이그레이션과 오래된 DB를 검증해야 한다. 진단에는 상태·건수·식별 범위만 담고 응답 원문과 연락처는 제외한다.
- **완료·검증** — 성공·부분·건너뜀·DB 쓰기 실패·앱 종료 미확인을 가짜 엔진으로 만들고 재시작 후 상태가 구별되는지 확인한다. 중복 종료 시 실행 1건, 레거시 DB 복원 후 기존 단지 기록 조회 및 시세 이동, 새 백업의 복원까지 확인한다.

### E6. 대량 내보내기 응답성 계측과 개선

- **확인** — 파일 저장이 GUI 저장 핸들러에서 동기 실행되며, Excel은 일반 워크북에 셀과 스타일을 생성한다. 기존 [성능 스크립트](scripts/perf_baseline.py)는 파서·캐시·렌더·시작 시간을 다루지만 대량 내보내기를 포함하지 않는다. **가설** — 수만 건 내보내기에서 Qt 이벤트 루프와 메모리 사용량이 사용자 체감에 영향을 줄 수 있다. 본 점검에서 해당 지연을 수치로 확인하지는 않았다.
- **구현·재사용** — 1천·1만·5만 건 합성 결과로 Excel과 CSV의 총 소요·최대 메모리·이벤트 루프 지연을 같은 조건에서 반복 측정한다. 큰 저장이 실제로 UI를 막으면 E2에서 확정한 결과 스냅샷과 기존 `DataExporter`를 백그라운드 작업에 넘기고 진행·실패·완료를 UI에서 표시한다. 측정 전 포맷이나 캐시 저장 구조를 바꾸지 않는다. [io_actions.py](src/ui/widgets/crawler_tab_parts/io_actions.py#L128) · [export.py](src/core/export.py#L282) · [perf_baseline.py](scripts/perf_baseline.py)
- **효과·위험** — 대량 저장 중 앱이 멈춘 것처럼 보이는 상황을 줄일 수 있다. 작업 중 종료, 파일 충돌, 스냅샷 복사에 드는 메모리가 추가 비용이다. 1차 구현은 중복 저장과 종료 처리에 집중하며 취소는 요구가 확인되면 추가한다.
- **완료·검증** — 합성 1만 건 저장에서 Qt 이벤트 지연이 반복적으로 500ms를 넘을 때 개선을 진행한다. 구현 시 같은 환경에서 저장 중 이벤트 지연 95백분위가 100ms 이내인지 확인하고, 행·열·값·스타일과 실패 시 기존 파일이 보존되는지 회귀 테스트한다. 임계값은 구현 착수 전에 기준 장비와 함께 확정할 초기 목표다.

### V1. 지원 하한 확인과 문서 정합성

- **확인** — 현재 Windows CI는 Python 3.15 코어 테스트와 사전 점검을 실행한다. README 지원 하한은 3.11이며 v15.15에서 Windows ARM64 조건부 의존성 검사가 보강됐다. 실제 ARM64 패키지 동작이나 3.11 설치·실행을 이 분석에서 확인하지 않았다. 문서 인덱스와 수집 기록 설명에는 위의 차이가 있다.
- **구현·재사용** — 기존 검사 단계는 유지하고 3.11에서 의존성 설치·사전 점검·진입점 및 핵심 수집/DB 회귀를 작은 작업으로 확인한다. 지원 범위 변경은 결과와 배포 정책을 보고 결정한다. 문서 인덱스와 기록·JSON·미관측 매물 설명을 코드에 맞춘다. [CI](.github/workflows/ci.yml) · [로컬 CI](scripts/ci_check.ps1) · [requirements.txt](requirements.txt) · [docs/README.md](docs/README.md)
- **효과·위험** — 사용자는 어떤 환경을 실제로 검증했는지 알 수 있다. 작업을 추가하면 CI와 의존성 핀 관리 비용이 증가하므로 최소 버전 시험을 전체 빌드 매트릭스로 확대하기 전에 비용을 확인한다.
- **완료·검증** — 3.11 지원 문구를 유지한다면 실제 Windows 3.11에서 설치·진입·핵심 회귀가 성공해야 한다. 3.15 품질 검사와 패키징 경로를 별도 확인하고 README의 용어와 최신 문서 링크를 대조한다.

## 4. 신규 기능

### N1. 지도에서 발견한 단지를 묶음으로 저장

- **확인** — 지도 탐색은 발견 단지를 표시하고 안전 조건을 충족하면 내 단지에 등록한다. 묶음은 별도 화면에서 단지를 골라 추가할 수 있고, 매물 수집의 불러오기와 예약에서 재사용할 수 있다. 발견 목록에서 선택한 단지를 곧바로 묶음에 추가하는 연결은 확인되지 않았다.
- **구현·재사용** — 발견 단지 표에 「선택한 단지를 묶음에 넣기」를 제공한다. 첫 버전은 기존 묶음 선택부터 시작한다. 등록이 확인된 행의 `(asset_type, complex_id)`를 DB 내부 ID로 해석해 기존 묶음 추가 함수를 호출하고, 신규 추가·이미 포함·추가 불가를 보여 준다. 안전 모드에서 저장을 보류한 행은 그 상태를 표시한다. 그룹 갱신 시그널로 예약 대상 목록도 갱신한다. [geo_crawler_tab.py](src/ui/widgets/geo_crawler_tab.py#L693) · [group_tab.py](src/ui/widgets/group_tab.py#L286) · [complex_group_ops.py](src/core/database_parts/complex_group_ops.py#L434) · [tab_setup.py](src/ui/app_parts/tab_setup.py)
- **효과·위험** — 관심 지역을 한 번 탐색한 뒤 선택한 단지만 반복 수집할 수 있다. 같은 숫자 ID인 아파트와 빌라의 혼동, 등록 보류 중 우회 저장, 현재 예약 묶음의 대상 범위 변경이 주요 위험이다. 추가 전 묶음명·건수를 표시하고 그 묶음을 쓰는 예약이 있으면 영향 범위를 안내한다.
- **완료·검증** — 혼합 아파트·빌라 묶음에 선택한 행만 추가되고 같은 작업을 반복해도 중복이 없어야 한다. 부분 탐색의 미등록 행, 삭제된 묶음, DB 오류를 표시한다. 임시 DB에서 지도 선택 → 묶음 → 수동 불러오기·예약 대상 조회를 검증한다.

### N2. 로컬 작업환경 백업 묶음

- **확인** — DB 백업은 단지·묶음·즐겨찾기와 DB에 있는 가격 알림 규칙 등을 보존한다. 예약 설정, 내보내기 설정, 필터 프리셋은 DB와 별도의 JSON에 있다. PC 교체 시 DB를 복원해도 이 설정을 함께 되살릴 수 있는 흐름은 확인되지 않았다. **가설** — PC 교체 또는 여러 환경 관리가 잦은 사용자에게 가치가 있다.
- **구현·재사용** — 사용자가 고른 경로에 SQLite 백업과 허용 목록의 설정·프리셋을 버전이 있는 로컬 묶음으로 저장한다. 예약은 복원 후 미리보기와 대상 묶음 확인을 거쳐 다시 활성화하고, 마지막 실행 슬롯의 해석은 별도로 검증한다. 먼저 내용·포맷·호환성을 점검하고 기존 환경의 복구 지점을 만든 뒤 DB·JSON 적용을 진행한다. 기기 전용 경로, 로그·캐시와 검색 기록은 초기 구성에서 제외한다. [db_maintenance.py](src/ui/app_parts/db_maintenance.py) · [backup_restore_ops.py](src/core/database_parts/backup_restore_ops.py) · [paths.py](src/utils/paths.py) · [settings_manager.py](src/core/managers_parts/settings_manager.py) · [json_store.py](src/utils/json_store.py)
- **효과·위험** — 파일별 복사와 재설정을 줄일 수 있다. SQLite와 JSON을 함께 바꾸다 중간에 실패하는 경우, 다른 PC의 경로, 예약의 의도치 않은 시작, 구버전 호환이 비용을 결정한다. 먼저 기존 DB 백업 안내에 JSON 설정 위치를 명시하고 반복적인 이전 수요가 확인되면 개발한다.
- **완료·검증** — 두 임시 데이터 경로 사이에서 단지·묶음·즐겨찾기·프리셋·예약 대상 매핑이 일치해야 한다. 손상·지원하지 않는 버전·중간 쓰기 실패에서 원래 환경이 복구되고, 이전 DB 전용 백업도 복원되며, 새 환경에서 예약을 확인하기 전 수집이 시작되지 않아야 한다.

## 5. 단계별 로드맵

| 단계 | 실행 순서 | 단계 완료 기준 |
| --- | --- | --- |
| Phase 1 · 적은 비용으로 신뢰도 개선 | E1·E2의 재현을 회귀 테스트로 고정한다. E3의 상태 전달을 연결하고, V1의 문서 정리와 최소 버전 검증을 진행한다. | 잘린 지도와 중단·부분 수집이 완료로 표시되지 않는다. 표시 목록 저장은 표·카드·0건과 일치한다. |
| Phase 2 · 기존 기능 완성도와 사용성 | E4에서 예약 입력을 명시하고 E5에서 시작부터 최종 결과까지 확인할 수 있게 한다. E6은 합성 데이터로 계측한다. | 수동 탭 조작과 무관하게 예약이 같은 조건으로 동작한다. 앱 재시작 후 실행 결과와 통계 갱신 여부를 확인할 수 있다. |
| Phase 3 · 가치가 높은 신규 기능 | N1을 구현한다. 기존 저장 정책, 묶음, 예약 설정을 이어 하나의 흐름으로 검증한다. | 지도 탐색에서 고른 단지를 기존 묶음으로 보내고 같은 대상만 반복 수집할 수 있다. |
| Phase 4 · 장기 고도화 | E6의 지연이 기준을 넘으면 대량 저장을 개선한다. 이전·복구 수요가 반복 확인되면 N2의 버전·롤백 계약을 먼저 확정한다. | 정해진 재현 조건에서 응답성이 좋아지거나, 다른 임시 환경으로 작업 데이터를 안전하게 이전하고 실패 전 상태로 복구할 수 있다. |

### 최우선 권장 작업

1. **E1** — 정상 완료와 제한된 범위를 구분하는 모의 구역 응답부터 고정한다. 상태 전달에는 E3의 종료 요약을 사용하되 저장 보호 조건은 엔진과 저장 계층에서 별도로 검증한다.
2. **E2** — 전체 행 숨김 재현을 저장 경로의 회귀로 만들고, 표시 목록과 전체 원본의 선택이 파일 내용에 그대로 반영되게 한다.
3. **E3** — 공통 데이터 갱신과 최종 상태 표시의 책임을 정리한다. 그 결과를 E4·E5에서 수동·예약에 공통으로 사용한다.

### 보류하거나 구현하지 않을 항목

| 항목 | 판단 및 재검토 조건 |
| --- | --- |
| 수집 중단 지점 자동 재개, 다중 예약, Windows 외부 스케줄러 | 보류. 현재 일일 단일 예약의 고정 입력과 종료 확인이 먼저다. 장시간 중단이나 여러 독립 예약의 수요가 확인되면 체크포인트 유효 기간·사이트 변경·중복 실행·락 처리를 포함해 다시 평가한다. |
| 전 실행 원본 응답 아카이브, 클라우드 동기화, 외부 알림 서비스 | 현 범위에서 미권장. 광고 원본과 연락처의 보관량, 계정·접근 제어와 운영비가 커진다. 현재 기록·JSON 내보내기·로컬 가격 알림으로 기본 흐름이 성립한다. |
| 실제 거래 완료 판별, 가격 예측·자동 추천 | 현 범위에서 미권장. 관측 중단과 호가 이력만으로 확정할 수 없는 값이다. 목적과 출처가 명확해질 경우 별도 검토가 필요하다. |
| 자동 구역 세분화, 요청·동시성 확대, 엔진 재작성 | 보류. E1의 표시와 보호를 먼저 해결한다. 수집 건수·소요·실패율을 같은 조건에서 계측해야 자동 분할이나 병렬화의 순효과를 평가할 수 있다. 기존 [Rust 성능 조사](docs/FAST_ANYTHING_BOTTLENECK_ANALYSIS_2026-12-02.md)의 CPU 워크로드 배수를 실사이트 수집 시간으로 환산할 수 없고, 목록 파서 포트는 해당 측정에서 느렸다. |
| 전면 UI 재작성·mixin 일괄 분리·새 DB 엔진 | 현 범위에서 미권장. PySide6·Fluent·SQLite 및 기존 테스트를 활용하고, E3·E4·E5를 구현할 때 UI에서 분리할 수 있는 상태·요청 계약만 단계적으로 정리한다. |
| Linux/macOS 배포 확대 | 보류. 일부 경로와 임포트 호환성은 갖췄으나 트레이·브라우저·업데이터·패키징 실기 검증과 지원 비용이 있다. Windows에서 검증 가능한 지원 하한을 먼저 정리한다. |

## 6. 이번 분석의 검증 범위

- 코드 탐색·교차 검증과 별개로 외부 요청 없는 모의 호출을 수행했다. 지도는 상한 또는 누락 커서가 있어도 성공을 반환했고, 표시 목록은 모든 행이 숨겨져도 후보를 반환했다. 공통 수집 완료 콜백의 일반 문구 발행을 확인하고 실제 시그널 연결 순서와 대조했다.
- Windows Python 3.15.3 격리 환경에서 `.venv-ci/Scripts/python.exe -m pytest -q`를 실행했다. `QT_QPA_PLATFORM=offscreen`, `PYTHONNOUSERSITE=1`, `NAVERLAND_SKIP_PLAYWRIGHT_BROWSER_CHECK=1`을 적용했다. **626건 통과, 1건 실패, 1건 건너뜀, 하위 테스트 48건 통과**(7분 42초)였다. Qt 시그널 해제 등 경고 48건도 보고됐다.
- [URL 일괄 등록의 이름 미확인 행 기본값 테스트](tests/test_ui_runtime_smoke.py#L250)는 1차 이름 조회만 모의 처리한다. [현재 코드](src/ui/dialogs/batch.py#L139)는 이름이 미확인일 때 브라우저 보조 조회까지 시도한다. 보조 조회가 빈 문자열을 반환하는 모의 실행에서는 테스트가 통과했고, 이름을 반환하면 전체 실행과 같은 체크 상태 실패가 재현됐다. 전체 실행에서 브라우저가 받은 응답은 확인하지 않았다. V1에서 보조 조회도 테스트로 제어해 이름 확인 성공·실패를 각각 고정할 수 있다.
- live smoke, 새 패키지 빌드, Windows ARM64·Python 3.11, 장시간 예약·절전 복구, 대량 내보내기 계측은 수행 범위에서 제외했다. 제안별 완료 기준은 후속 구현 시 검증할 항목이다.
