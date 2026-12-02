# fast-anything 병목 분석과 Rust 전환 이득 (2026-12-02)

결론: 순수 CPU 워크로드 기준 엔드투엔드 1.7배 (514ms → 319ms). 코덱 3종 + 그리드 1종을 Rust로 활성화했고,
딕셔너리 재조형 2종은 전환 이득이 없어 원본을 유지한다.

## 대상 프로젝트

Python 데스크톱 크롤러. `app_entry.py`가 진입점이고 `src/main.py`가 GUI를 띄운다.
실행 시 경로는 `Playwright`/`Selenium` 엔진 → `fin_article_api`·`fin_land_codec`·`response_capture` 파싱 →
`database`·`export` 저장 순이다. 네트워크와 브라우저 구간이 전체 실행 시간을 지배하므로,
이번 분석은 순수 CPU 파싱 경로만 분리한 대표 워크로드로 수행했다.

- 대표 워크로드: `.fast_probe_workload.py` (프로젝트 루트, 300회 반복, 네트워크·GUI 없음)
- 측정 명령: `fast-anything scan -- python .fast_probe_workload.py`
- 스캔 당시 프로파일 실행 시간: 950ms

## 스캔 결과 (이번 세션 실측)

| 순위 | 함수 | total | self | 호출 | 판정 |
|---|---|---|---|---|---|
| 1 | `src.core.services.fin_article_api.parse_fin_article_list` | 67.4% | 2.8% | 300 | port it (이미 검증, 미활성) |
| 2 | `src.core.services.response_capture.normalize_article_payload` | 11.9% | 3.7% | 1,200 | port it (verify 불일치, 미활성) |
| 3 | `src.core.services.map_geometry.build_grid_sweep_coords` | 2.7% | 0.8% | 300 | port it (이번에 이식·활성) |
| 4 | `src.core.services.fin_land_codec.parse_map_center` | 1.3% | 0.2% | 300 | too small |
| 5 | `src.core.services.map_geometry.viewport_bounds` | 0.9% | 0.3% | 300 | too small |
| 6 | `src.core.services.gap_analysis.enrich_gap_fields` | 0.8% | 0.4% | 1,500 | too small |
| 7 | `src.utils.helpers.PriceConverter.to_int` | 0.7% | 0.4% | 2,100 | too small |
| 8 | `src.core.services.fin_land_codec.encode_base62_coord` | 0.4% | 0.2% | 300 | too small |

스킬 규칙대로 점유율 2% 미만은 전환해도 체감 효과가 없어 제외한다.
1~3위가 전체의 약 82%를 차지하므로 분석은 이 3개에 집중했다.

## CodeGraph 호출 구조

- `parse_fin_article_list` (`src/core/services/fin_article_api.py:153`): 호출 7곳
  (`src/utils/live_smoke_parts/probes.py`, `complex_mode_parts/fin_api.py`, `playwright_engine.py`).
  내부에서 `_dict`·`fin_article_to_legacy`·`_group_price_range`·`won_to_man`·`format_man_price`를 함께 호출한다.
  테스트: `tests/test_fin_land.py`.
- `fin_article_to_legacy` (`src/core/services/fin_article_api.py:91`): 호출 5곳
  (`fin_article_api.py`, `parser_parts/browser_fallback.py`). 위 함수의 self 2.8% 중 상당 부분이 여기 있다.
- `normalize_article_payload` (`src/core/services/response_capture.py:139`): 호출 17곳
  (`complex_mode_parts/article_api.py`, `playwright_engine.py`).
  내부에서 `_first`·`_to_float`·`detect_asset_type`·`PriceConverter.to_int`·`AreaConverter.sqm_to_pyeong`을 호출한다.
  테스트: `tests/test_collection_integrity.py`, `tests/test_fin_land.py`,
  `tests/test_response_capture_normalize.py`.
- `build_grid_sweep_coords` (`src/core/services/map_geometry.py:61`): 호출 7곳
  (`geo_mode_parts/fin_markers.py`, `geo_mode_parts/scan.py`, `playwright_engine.py`).
  내부에서 `ll_to_pixel`·`pixel_to_ll`·`clamp_korea`만 호출하는 순수 부동소수점 수학 함수다.
  테스트: `tests/test_map_geometry.py`.
- `parse_fin_map_link → decode_layer_stack → lz_decompress_from_uri`
  (`src/core/services/fin_land_codec.py`): 디코딩 체인. 호출자는 `parser_parts/url_extract.py`.

핵심 관찰: 1·2위는 딕셔너리 키 탐색·문자열 정형화 위주라 Python C-API 경계 비용이 크고,
3위와 코덱 체인은 비트 연산·삼각함수 위주라 Rust 이득이 크다.

## 전환 결과

### 활성화 (4종, bench 반영)

| 함수 | per-call | 검증 |
|---|---|---|
| `fin_land_codec.parse_fin_map_link` | 30배 (328.7µs → 11.1µs) | 508/508 |
| `fin_land_codec.lz_decompress_from_uri` | 21배 (199.1µs → 9.5µs) | 708/708 |
| `fin_land_codec.decode_layer_stack` | 15배 (202.6µs → 13.3µs) | 708/708 |
| `map_geometry.build_grid_sweep_coords` | 13배 (12.0µs → 961ns) | 317/317 (기록 240 + held-out 60 + 엣지 17) |

엔드투엔드: 514ms → 319ms, 중앙값 1.7배 (구간별 1.5~1.8배, CPU 시간 1.7배).
직전 bench(코덱 3종만) 1.6배에서 그리드 추가로 0.1배 상승했다.
그리드 자체는 per-call 13배지만 전체 점유율이 2.7%라 엔드투엔드 기여는 작다. 정당한 결과다.

그리드 이식 메모: `src/lib.rs`에 `clamp_korea`·`ll_to_pixel`·`pixel_to_ll`을 함께 이식했다.
Python `min`·`max`의 NaN 동작(`b < a`일 때만 교체)을 그대로 재현했고,
중복 제거 키는 `round(x, 6)`과 동등한 `(x*1e6).round()` 정수 키를 사용했다.
`cargo check` 통과 후 `verify` 317/317 통과, `enable` 후 관련 테스트 33개 통과했다.

### 미활성 (2종, bench 미반영)

- `parse_fin_article_list`: 정확도는 300/300 통과, 속도는 0.8배로 오히려 느리다
  (Python 약 551µs → Rust 약 704µs). 딕셔너리 재조형은 이미 C로 최적화된 Python C-API 경로라
  PyO3 경계를 넘나드는 비용이 이득을 지운다. `enable`하지 않는다.
- `normalize_article_payload`: `verify`에서 557/557 불일치로 미통과라 `enable` 금지다.
  기존 인수인계서(`docs/RUST_PORT_HANDOVER_2026-12-02.md`)의 벽시계 필드 문제를 포함해
  전 필드 대조가 필요하며, recordings 수정 없이 `TASK.md` 규칙(유니코드 `.chars()`,
  float 1e-9, `-0.0` 구분)부터 다시 맞춰야 한다.

## 전환 제외 목록 (이득 없음)

`parse_map_center`(1.3%), `viewport_bounds`(0.9%), `enrich_gap_fields`(0.8%),
`PriceConverter.to_int`(0.7%), `encode_base62_coord`(0.4%)는 전부 2% 미만이라 제외한다.
이전 스캔에서 나온 `ItemParser.parse_element`(18.1%)·`_first_text`(13.7%)는
BeautifulSoup 객체를 인자로 받아 Rust로 옮길 수 없다는 판정이 이미 있다.
I/O·랜덤·전역 상태를 쓰는 함수는 fast-anything 이식 대상이 아니다.

## 검증과 되돌리기

- `fast-anything verify`는 기록 호출 전수 + held-out + 엣지 케이스를 리플레이한다.
  위 표의 통과 수를 확인했다.
- 회귀: `tests/test_map_geometry.py` + `tests/test_fin_land.py` +
  `tests/test_response_capture_normalize.py` 33 passed.
- 공유 리포트: `.fast/report.md`, `.fast/report.svg` (`fast-anything report` 생성).
- 되돌리기: 개별 `fast-anything disable <id>`, 1회성 `FAST_ANYTHING_DISABLE=1`.
  검증 실패 포트는 `enable`하지 않는 것이 스킬 규칙이다.

## 다음 단계

1. `normalize_article_payload`는 불일치 해소 전에는 손대지 않는다. 해야 한다면 필드별 diff부터 좁힌다.
2. `parse_fin_article_list`는 Rust 이식보다 호출 횟수 자체를 줄이는 쪽이 유효하다
   (그룹 전개·`fin_article_to_legacy` 중복 호출 제거, 상위 캐시).
3. 실제 크롤(네트워크 포함)에서는 파싱 단축분이 전체 시간에 희석되므로, 실크롤 타이밍 분해
   (네트워크 vs 파싱 vs DB)를 먼저 측정한다. DB bulk 인프라는 이미 있다
   (`upsert_article_history_bulk`, `add_price_snapshots_bulk`, `executemany` 기반) —
   신설이 아니라 호출처가 bulk 진입점을 쓰는지 커버리지 감사가 남은 일이다.

관련 문서: `docs/RUST_PORT_PLAN_2026-12-02.md`, `docs/RUST_PORT_HANDOVER_2026-12-02.md`,
측정 원본 `.fast/report.md`.
