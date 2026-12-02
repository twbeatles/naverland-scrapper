# Rust 이식 계획·진행 기록 (fast-anything, 2026-12-02)

## 목표

CPU 병목 5종을 Rust로 이식해 파싱 단계 속도를 올린다. 네트워크(Playwright) 구간은 대상 아님.

## 근거 (scan 2회)

- 1차 `fast-anything scan -- python scripts/perf_baseline.py`: `ItemParser.parse_element` 18.1%,
  `_first_text` 13.7% — BeautifulSoup 객체 인자라 이식 불가(판정).
- 2차 `fast-anything scan -- python .fast_probe_workload.py` (순수 CPU 프로브, 프로젝트 루트 배치):
  `parse_fin_article_list` 51.3%, `lz_decompress_from_uri` 22.6%,
  `decode_layer_stack` 16.1%, `parse_fin_map_link` 9.8%, `normalize_article_payload` 9.4% — 전부 `port it`.
- 무프로파일 실측(50매물 페이지): 파싱 0.389ms/call, lz 복원 0.19ms/call, 레이어 디코딩 0.20ms/call.
- 브릿지는 PyO3 직접 객체 전달(`&Bound<PyAny>` 입출력, JSON 직렬화 없음)이라 per-call 이득이 그대로 남는다.

## 대상 (우선순위순)

| # | 함수 | 포함 헬퍼 | 결과 |
|---|---|---|---|
| 1 | `src.core.services.fin_article_api.parse_fin_article_list` | `_dict`, `fin_article_to_legacy`, `_group_price_range`, `won_to_man`, `format_man_price` | 정확도 300/300 통과, 그러나 Rust가 1.3배 느림 → 미활성 (dict-shuffling은 Python C-API가 이미 빠름) |
| 2 | `src.core.services.fin_land_codec.lz_decompress_from_uri` | 내부 `read_bits` | 708/708 통과, 21배 → 활성 |
| 3 | `src.core.services.fin_land_codec.decode_layer_stack` | `lz_decompress_from_uri` 호출 | 708/708 통과, 15배 → 활성 |
| 4 | `src.core.services.fin_land_codec.parse_fin_map_link` | `decode_layer_stack` 호출 | 508/508 통과, 30배 → 활성 |
| 5 | `src.core.services.response_capture.normalize_article_payload` | `_first`, `_to_float`, `detect_asset_type` 등 | 수집시각(벽시계) 외 전 필드 일치 확인, verify는 시각 필드 때문에 불가 → 미활성 |

최종: `bench` CPU 워크로드 1.6배 단축(522ms → 322ms), `report`는 `.fast/report.md` + `.fast/report.svg`.

## 후속 (2026-12-02 Gases): 그리드 함수 추가

- `map_geometry.build_grid_sweep_coords` 13배(317/317) → `enable`, bench 1.7배(514ms → 319ms).
- 스왑 블록 4건에 pyright per-line ignore 추가 (`reportRedeclaration`·`reportMissingImports`).
- 미활성 2종은 유지: `parse_fin_article_list` 0.8배, `normalize_article_payload`는
  `수집시각` 벽시계 필드(`response_capture.py:290`)로 verify 불가.

## 표준 루프 (후보별)

```powershell
fast-anything port <id>            # 실호출 기록, .fast/ports/<id>/ TASK.md 생성
# .fast/ports/<id>/src/lib.rs 작성 (편집 가능 파일은 TASK.md 지정)
cargo check --manifest-path .fast/ports/<id>/Cargo.toml  # 또는 해당 폴더에서 cargo check
fast-anything verify <id>          # release 빌드 + 전수 리플레이
fast-anything enable <id>          # 원본 모듈에 스왑 블록 추가 (되돌리기 가능)
```

마무리:

```powershell
fast-anything bench                # 원본 vs Rust 실측
fast-anything report               # 공유용 markdown + SVG 카드
python -m pytest -q                # 회귀 검증 (enable 후 필수)
```

## 되돌리기

- 개별: `fast-anything disable <id>`
- 1회성: `FAST_ANYTHING_DISABLE=1 python ...`
- 판정 실패 포트는 `enable` 금지 (스킬 규칙).

## 주의

- 프로브 `.fast_probe_workload.py`는 반드시 프로젝트 루트에 있어야 `port it` 판정이 나온다
  (TEMP·scripts 하위에서는 "can't be imported from the app's folder"로 뜬다).
- `enable`은 원본 `.py`에 스왑 블록을 추가한다. 공개 import 경로는 유지된다.
- 끝난 뒤 `bench`+`report`로 최종 수치 확정, pytest 전체 통과 확인.
