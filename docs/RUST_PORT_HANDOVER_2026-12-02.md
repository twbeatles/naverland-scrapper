# 에이전트 인수인계서 — fast-anything Rust 이식 (2026-12-02 개시)

## 한 줄 상태

완료. 2·3·4호 + `map_geometry.build_grid_sweep_coords` 활성(bench 1.7배, 514ms → 319ms),
1호 정확도 통과·속도 미달(0.8배)로 미활성, 5호 벽시계 필드(`수집시각`)로 verify 불가·미활성.
`src/core/services/fin_land_codec.py`(스왑 블록 3건)와
`src/core/services/map_geometry.py`(스왑 블록 1건)가 수정됨.

## 핵심 파일 지도

- 계획·수치: `docs/RUST_PORT_PLAN_2026-12-02.md`
- CPU 프로브(반드시 루트 유지): `.fast_probe_workload.py` (untracked, bench 재실행에 필요)
- 타이밍 측정(참고용): `$env:TEMP\fast_workload.py`, `$env:TEMP\fast_timing.py`
- 포트 산출물: `.fast/ports/<모듈경로.함수>/` — `TASK.md`(원본 코드+규칙), `src/lib.rs`(작성 대상),
  `recordings.jsonl`(리플레이 데이터), `Cargo.toml`(pyo3 0.30, abi3-py310)
- 스킬 본문: fast-anything 스킬 (`scan → port → (lib.rs 작성) → verify → enable → bench → report`)

## Port ID 목록 (그대로 복사 사용)

- `src.core.services.fin_article_api.parse_fin_article_list` (기록 완료, 0.8배로 미활성)
- `src.core.services.fin_land_codec.lz_decompress_from_uri` (21배, 활성)
- `src.core.services.fin_land_codec.decode_layer_stack` (15배, 활성)
- `src.core.services.fin_land_codec.parse_fin_map_link` (30배, 활성)
- `src.core.services.map_geometry.build_grid_sweep_coords` (13배, 317/317, 활성)
- `src.core.services.response_capture.normalize_article_payload` (수집시각 필드로 verify 불가, 미활성)

## 재개 명령 (순서대로)

```powershell
fast-anything status
fast-anything verify <id>     # 1호·5호는 사유 확인 후에도 실패가 정상 (아래 참조)
fast-anything enable <id>     # 2·3·4호만. 1호(--force 금지, 느려짐)·5호(verify 미통과) 금지
fast-anything bench; fast-anything report
python -m pytest -q
```

## 회귀

- 관련 3종 33 passed (`test_map_geometry`·`test_fin_land`·`test_response_capture_normalize`).
- CI 서브셋 440 passed + subtests 33 passed (686초). 코덱 3종 + 그리드 스왑 후 회귀 없음.
- pyright: 스왑 블록에 per-line `ignore[reportRedeclaration, reportMissingImports]` 추가
  (생성 블록 내 주석이라 `disable` 시 함께 제거됨, 재`enable` 시 다시 필요).
- 되돌리기: `fast-anything disable <id>` (fin_land_codec 3종·map_geometry 1종 개별 가능).

## 후속 (v15.13): frozen EXE 번들

- spec이 활성 스왑 4종의 `.pyd`를 `.fast/lib`으로 번들 (미빌드 시 경고 후 폴백).
- `build_local.ps1`·`release.yml`에 `fast-anything build` 단계 추가.
- `preflight.rust_port_status()` + `--preflight` 출력 + `test_preflight` 상태 테스트.
- 검증: 아카이브 4개 `.pyd`, 격리 프로브로 frozen `__file__` 경로 확인,
  동일 인터프리터 import, onefile·onedir preflight exit 0.
- `build_local.ps1` 신규 EXE 선택 버그 수정.
- CI 교훈: `build`는 `.fast/state.json`(머신별, 미추적) 목록만 본다.
  릴리즈 워크플로는 `scan → port`(활성 4종, 구현 보존 확인) → `build`로 재생성.
  `state.json` 커밋 대신 재생성을 택함. 워크로드 머신 경로 하드코딩도 제거.

## 확인된 사실 (재측정 불필요)

- 브릿지는 PyO3 `&Bound<'_, PyAny>` 직접 전달, JSON 경계 비용 없음.
- `verify`는 기록 호출 전수(held-out 60건 포함) 리플레이. 불일치 시 해당 호출값 보고됨 — recordings 수정 금지.
- `enable` 전 `verify` 통과 필수. 실패 포트는 `enable` 금지.
- 기록 데이터는 테스트 샘플 기반 합성값이라 민감정보 없음.
- PowerShell 출력에 한글 깨짐(U+FFFD)이 섞여도 exit_code·수치는 정상.

## 중단 시점 판단 기준

- `verify` 2회 연속 동일 불일치 → TASK.md 규칙(유니코드 `.chars()`, float 1e-9, -0.0 구분) 대조 후 수정.
- cargo crates.io 접근 차단 시: 네트워크 정책 문제로 보고하고 중단 (우회 시도 금지).
- `enable` 후 pytest 실패 → `fast-anything disable <id>`로 즉시 원복 후 원인 분석.
