# 남은 개선 과제 — 에이전트 착수용 (2026-12-13)

기준: `main` / `6e261d6` · 앱 `v15.16` · Windows 11 ARM64 개발 PC · Python 3.15.3(ARM64)

**결론.** [PROJECT_ENHANCEMENT_PLAN.md](./PROJECT_ENHANCEMENT_PLAN_2026-12-12.md)(12-12, v15.15 기준)의 E1~E6과 V1은
v15.16(`da16f92`)에 반영됐고 로컬 전체 테스트도 통과한다. 남은 과제는 기능 쪽보다
**배포·CI·Rust 포트 운영**에 몰려 있다. 그중 3건은 즉시 처리해야 한다.

1. 서명 키가 있는 릴리스 job에서 버전을 고정하지 않은 npm 패키지를 설치한다 (R1).
2. CI의 pytest가 6시간 동안 멈췄다가 취소되는 일이 12-10부터 반복된다. 그동안 main에서 CI 검증이 사실상 없었다 (R2).
3. 릴리스 EXE에 들어가는 Rust 확장을 CI 러너 CPU에 맞춘 `target-cpu=native`로 빌드한다 (R3).

표기: **확인**은 이번 세션에서 명령·코드로 재현하거나 직접 읽은 사실이다. **추정**은 아직 재현하지 않은 판단이다.

---

## 0. 이번 세션의 검증 결과

| 항목 | 명령 / 방법 | 결과 |
|---|---|---|
| 전체 테스트 | `.venv-ci\Scripts\python.exe -m pytest -q` (`QT_QPA_PLATFORM=offscreen`, `PYTHONNOUSERSITE=1`, `NAVERLAND_SKIP_PLAYWRIGHT_BROWSER_CHECK=1`) | **674 passed, 1 skipped**, subtests 48 passed, 경고 52, 8분 16초 |
| 타입 | `npx --yes pyright` | 0 errors |
| 린트 | `ruff check src tests` | All checks passed |
| 문법 | `python -m compileall -q app_entry.py src tests` | exit 0 |
| fast-anything 환경 | `fast_doctor` | cargo 1.100.1, Python 3.15.3, scan/port 가능 |
| CPU 핫스팟 | `fast_scan` + `.fast_probe_workload.py` | wall 1.28s(프로파일러 제외 0.54s). `parse_fin_article_list` 49.9%, `lz_decompress_from_uri` 24.4%, `normalize_article_payload` 9.2% |
| Rust 포트 활성 | `preflight.rust_port_status()` | **로컬 0/4 활성** (`.fast/lib` 없음 → 순수 Python 폴백) |
| Rust 포트 재검증 | `fast-anything verify <id>` 4종 | **실행 불가.** x64 툴체인으로 빌드한 pyd는 ARM64 Python에서 `DLL load failed`. ARM64 툴체인은 MSVC ARM64 링커가 없어 빌드에 실패했다 (R4) |
| 내보내기 속도 | `scripts/perf_export.py`, 재측정 스크립트, fast-anything 스캔 | R6 참조. 시간은 openpyxl 내부에 몰려 있어 Rust 포트 대상이 아니다 |
| 원격 CI | `gh run list`, 취소된 job 로그 | 12-10·12-11·12-12 CI가 모두 `cancelled`. pytest 43% 지점에서 5시간 58분 정지 |

세션 중 `fast_port` 재기록으로 바뀐 추적 파일(`.fast/ports/*/TASK.md`·`config.toml`·`Cargo.toml`)과
x64 `.fast/lib`는 모두 원래 상태로 되돌렸다. 작업 트리는 세션 시작 시점과 같다.

---

## 1. 우선순위 요약

| ID | 과제 | 분류 | 우선 | 난이도 | 상태 |
|---|---|---|---|---|---|
| R1 | 릴리스 job의 서명 키 노출 범위 축소, fast-anything 버전 고정 | 보안·공급망 | **P0** | Low | **완료** (job 분리·step 한정·버전 고정) |
| R2 | CI pytest 정지(비밀폐 테스트) 해소, job 타임아웃 | CI | **P0** | Low | **완료** (테스트 11건 0.84s·소켓 가드 하 전 suite 녹색) |
| R3 | 배포용 Rust 확장의 `target-cpu=native` 제거 | 배포 안정성 | **P1** | Low | **완료** (build-ports job `RUSTFLAGS=x86-64-v2`) |
| R4 | ARM64 개발 PC에서 포트를 빌드·검증할 수 있게 정비, 로컬 빌드 경로 보완 | 개발환경 | P1 | Medium | **완료(코드)** — MSVC ARM64 도구 설치는 PC 작업으로 남음 |
| R5 | 릴리스에 포트 `verify` 게이트 추가, 기록 입력 다양화 | 정확성 | P1 | Medium | **완료** — 그리드 반올림 변경은 보류(유지 결정) |
| R6 | 내보내기: 측정 스크립트 보정, xlsx 메모리, JSON 쓰기·취소 | 성능 | P2 | Low~Med | **완료** (50k xlsx 최대 33MB·10k json 0.034s) |
| R7 | CI 테스트 서브셋에 v15.16 신규 테스트 포함 | CI | P1 | Low | **완료** (34 → 46 파일) |
| R8 | 표시 목록 내보내기의 잔여 경계(0행 표, 카드+묶기+고급필터) | 정확성 | P2 | Low | **완료** (0행 빈 목록 정책+회귀 2건) |
| R9 | 기존 계획의 신규 기능 N1(지도 → 묶음), N2(작업환경 백업) | 기능 | P2/P3 | Med/High | **N1 완료** · N2 미착수 (계획 유지) |
| R10 | 정리: Qt disconnect 경고 48건, 쓰이지 않는 env, 포트 후속 | 유지보수 | P3 | Low | **완료** — PLAN 문서는 docs로 이관, theme disconnect 경고도 제거 |

### 2026-12-13 후속 작업 결과 (R1~R8·R10)

- 전체 680 passed·1 skipped·subtests 48 passed(7분 12초), `npx pyright` 0 errors, `ruff check src tests` 통과.
- R2: `test_live_smoke.py` 11 passed(0.84s). 소켓 가드(`tests/conftest.py`, 루프백 허용) 하에서도 전 suite 녹색이라
  실 네트워크에 의존하는 테스트는 0건으로 확인됐다. CI `timeout-minutes: 30`은 머지 후 첫 실행에서 확인할 것.
- R3/R5: `release.yml`에 `build-ports` job 분리 + `RUSTFLAGS="-C target-cpu=x86-64-v2"` + `verify` 4종 게이트.
  `fast-anything scan`은 다양화된 워크로드(서로 다른 입력 47종)에서 정상 동작했다.
- R5.3 그리드 반올림: 중간값에서만 다른 문서화된 차이로, 재검증 불가 환경(ARM64 링커 없음)에서
  `lib.rs`를 바꾸지 않고 유지를 결정했다.
- R1: secret은 서명 step 한정. npm `@el4cteo/fast-anything@3.0.0`은 `npm view`로 존재 확인한 최신 고정
  (로컬 cargo 1.8.2와 버전 체계가 다르다). 릴리스 dry-run은 태그 생성 전이라 미수행 — 사용자 승인 후 진행.
- R9: N1(지도 → 묶음)은 후속 작업에서 구현됐다. N2(작업환경 백업)는 계획 유지.
  `PROJECT_ENHANCEMENT_PLAN.md`는 `docs/PROJECT_ENHANCEMENT_PLAN_2026-12-12.md`로 옮겨 이력으로 뒀다.

권장 순서: **R2 → R1 → R3 → R7 → R5 → R4 → R6 → R8 → R10 → R9**.
R2를 먼저 고쳐 CI 신호가 돌아와야 그 뒤 변경을 검증할 수 있다.

---

## 2. 과제 카드

### R1. 릴리스 job의 서명 키 노출과 고정되지 않은 설치 (P0)

- **확인**
  - [release.yml:21](../.github/workflows/release.yml#L21): `NAVERLAND_UPDATE_PRIVATE_KEY_B64`가 **job 수준 `env`**라서 모든 step에서 읽을 수 있다.
  - [release.yml:50](../.github/workflows/release.yml#L50): 같은 job에서 `npm install -g @el4cteo/fast-anything`를 버전 없이 설치하고, 이어서 실행한다.
  - [release.yml:38](../.github/workflows/release.yml#L38): `pyinstaller`·`pytest`도 버전이 고정돼 있지 않다.
  - 로컬 CLI는 `fast-anything 1.8.2`(cargo 설치)이고 MCP 플러그인은 3.0.0이다. 릴리스가 어떤 버전을 받는지는 기록되지 않는다.
- **위험 (추정)**: 그 패키지의 새 버전이 오염되면 서명 키가 유출될 수 있다. 유출된 키로는 모든 사용자에게 자동 업데이트로 악성 EXE를 배포할 수 있다. 사용자 피해 범위가 가장 크다.
- **작업**
  1. 서명 키 `env`를 job 수준에서 빼고, 서명하는 step(`Build signed release`)에만 둔다.
  2. fast-anything을 정확한 버전으로 고정한다(`npm install -g @el4cteo/fast-anything@<x.y.z>` 또는 `cargo install --locked --version <x.y.z>`). 패키지 이름과 출처가 맞는지 먼저 확인한다(로컬 설치는 cargo 기반이다).
  3. 가능하면 포트 빌드를 **비밀값이 없는 별도 job**으로 나누고 `.fast/lib/*.pyd`를 artifact로 넘긴다.
  4. `pyinstaller`·`pytest`를 버전 고정하거나 constraints 파일로 관리한다.
- **완료 기준**: 서명 step 밖의 어떤 step에서도 `$env:NAVERLAND_UPDATE_PRIVATE_KEY_B64`가 비어 있다. 외부 도구 설치가 모두 버전으로 고정된다.
- **검증**: `workflow_dispatch`로 dry-run하거나 태그 없이 실행한다. 서명 키는 로그에 출력하지 말고 길이만 출력하는 진단 step으로 확인한 뒤 그 step을 제거한다. 실제 릴리스 생성 여부는 사용자 승인 사항이다(AGENTS 규칙 8).

### R2. CI pytest 6시간 정지 (P0)

- **확인**
  - CI run 48955678226(12-12) 로그: `.... [ 43%]` 뒤에 8개가 통과하고 `asyncio\windows_events.py:771`에서 정지했다. 6시간 후 `KeyboardInterrupt`로 끝났다(`206 passed ... in 21483s`). 12-10·12-11 실행도 `cancelled`다.
  - CI 서브셋 수집 순서로 따지면 207번째 테스트가 [test_live_smoke.py:312](../tests/test_live_smoke.py#L312) `test_run_live_smoke_writes_json_log_for_unexpected_failure`다.
  - 이 테스트는 `_run_live_smoke_async`만 모의 처리한다. `include_article_lookup` 기본값이 True라서 [live_smoke.py:95-98](../src/utils/live_smoke.py#L95)에서 실제 `_run_article_lookup_probe` → `NaverURLParser.resolve_article_complex`가 실행된다. 이 경로는 urllib 실조회(10초 제한) 후 **Playwright 브라우저 폴백**까지 간다([article_lookup.py:147](../src/core/parser_parts/article_lookup.py#L147)). 스파이로 호출되는 것을 확인했다(`resolve_article_complex called: ['2625154515']`).
  - [ci.yml](../.github/workflows/ci.yml)에는 `timeout-minutes`가 없고, 야간 `schedule`(cron 18:00 UTC)도 매일 6시간씩 러너를 쓴다.
  - 로컬에서는 브라우저와 네트워크가 있어서 통과한다. 다만 그 과정에서 네이버에 실제 요청을 1건 보낸다. AGENTS 규칙 7(외부 서비스 부작용 회피)에 어긋난다.
- **추정**: CI(해외 러너, 브라우저 미설치 또는 차단 응답)에서는 브라우저 폴백 경로가 끝나지 않는다. 정확히 어느 await에서 멈추는지는 아직 재현하지 않았다.
- **작업**
  1. 테스트에서 `_run_article_lookup_probe`도 patch하거나 `include_article_lookup=False`를 넘긴다. 실패 메시지 단언은 유지한다.
  2. `ci.yml` job에 `timeout-minutes: 30`을 넣는다. 테스트 단위 타임아웃(`pytest-timeout`)은 의존성이 늘어나므로 선택 사항이다.
  3. (권장) `tests/conftest.py`에 소켓 차단 가드를 넣는다(`socket.socket.connect` 패치, 명시적 opt-in 표식만 허용). 같은 종류의 비밀폐 테스트를 일괄로 찾아낸다.
  4. (제품, 추정) `ArticleLookupBrowserFallbackSession.resolve`에 전체 시간 상한이 있는지 확인한다. 없으면 상한을 둔다. 앱의 URL 일괄 등록에서도 같은 정지가 일어날 수 있다.
- **완료 기준**: CI가 30분 안에 `success`로 끝난다. 네트워크를 끊은 상태에서 `tests/test_live_smoke.py`가 수 초 안에 통과한다.
- **검증**: `python -m pytest -q tests/test_live_smoke.py`를 네트워크를 차단하고 실행한다(conftest 가드 또는 방화벽). 이어서 CI run이 녹색인지 확인한다.

### R3. 배포용 Rust 확장의 `target-cpu=native` (P1)

- **확인**: 추적 중인 `.fast/ports/*/.cargo/config.toml`에 `rustflags = ["-C", "target-cpu=native"]`가 있다. 파일 주석은 "rebuilt per machine, never shipped"이지만 [release.yml:42-66](../.github/workflows/release.yml#L42)은 GitHub 러너에서 빌드한 pyd를 [naverland-scrapper.spec:187-209](../naverland-scrapper.spec#L187)로 EXE에 동봉한다. 또한 `fast-anything port`가 이 config를 **재생성**한다(이번 세션에서 확인). 따라서 파일을 직접 고쳐도 릴리스 단계에서 덮어써진다.
- **위험 (추정)**: 러너 CPU의 명령어(AVX-512 등)가 들어간 pyd는 해당 명령어가 없는 사용자 PC에서 import 시 `ImportError`가 아니라 **잘못된 명령 예외로 프로세스가 죽는다**. 스왑 블록의 폴백(`except ImportError`)으로는 막을 수 없다.
- **작업**: 릴리스 step에서 `RUSTFLAGS="-C target-cpu=x86-64-v2"`(또는 보수적으로 `x86-64`)를 지정한다. 환경 변수 `RUSTFLAGS`는 config의 `build.rustflags`보다 우선한다. 로컬 개발 빌드는 native를 유지해도 된다.
- **완료 기준**: 릴리스 로그에 RUSTFLAGS 값이 출력된다. 배포 EXE의 preflight가 `rust_ports: 4/4 active`를 보고한다.
- **검증**: 릴리스 artifact에서 `naverland.exe --preflight`를 실행한다. 가능하면 구형 CPU VM(또는 `-C target-cpu=x86-64` 빌드와의 결과 비교)에서도 실행한다.

### R4. ARM64 개발 PC의 포트 빌드·검증, 로컬 빌드 경로 (P1)

- **확인**
  - `rustc -vV` host는 `x86_64-pc-windows-msvc`(기본)인데 Python은 ARM64다. x64로 만든 pyd는 `DLL load failed ... 올바른 Win32 응용 프로그램이 아닙니다`로 로드되지 않는다.
  - `stable-aarch64-pc-windows-msvc` 툴체인은 설치돼 있다. 그러나 PowerShell에서 `cargo build`를 하면 `linker link.exe not found`가 난다. VS의 **MSVC ARM64 빌드 도구가 없다**.
  - Git Bash에서는 `link`가 coreutils `link`로 잡혀 MSVC 링커를 가린다(`link: extra operand`). 포트 빌드는 PowerShell 또는 VS Developer Prompt에서 해야 한다.
  - [build_local.ps1:43-51](../scripts/build_local.ps1#L43)은 `fast-anything build`만 호출한다. `build`는 `.fast/state.json`에 등록된 포트만 빌드하는데, 새 클론이나 재스캔 뒤에는 목록이 비어 **아무것도 빌드하지 않고 성공**한다. 로컬 EXE는 조용히 순수 Python이 된다.
- **작업**
  1. 개발 PC: VS Installer에서 "MSVC v14x ARM64/ARM64EC build tools"를 설치하고, `rustup default stable-aarch64-pc-windows-msvc`로 바꾼다(또는 스크립트에서 `RUSTUP_TOOLCHAIN` 지정).
  2. `build_local.ps1`: `python -c "import platform;print(platform.machine())"` 결과에 따라 `RUSTUP_TOOLCHAIN`을 정한다. 릴리스와 같은 `scan → port(활성 4종) → build` 순서를 쓰고, 빌드 뒤 `.fast/lib/fa_*.pyd` 개수를 출력한다.
  3. README 빌드 절에 ARM64 주의 사항(툴체인, Git Bash `link` 충돌)을 추가한다.
- **완료 기준**: 개발 PC에서 `python app_entry.py --preflight`가 `rust_ports: 4/4 active`를 보고한다.
- **검증**: 아래 R5의 verify 4종 통과, preflight 출력.

### R5. 포트와 원본의 동치 게이트, 기록 다양화 (P1)

- **확인**
  - 포트는 12-02에 검증됐다. 그 뒤 v15.16이 `fin_land_codec.py`·`map_geometry.py`를 수정했다(import 린트 정리, 동작 변화는 없다고 기록됨). 릴리스 워크플로는 `scan → port → build`만 하고 **`verify`는 하지 않는다**. 원본 Python이 나중에 바뀌어도 Rust와 달라진 결과가 그대로 배포될 수 있다.
  - `.fast_probe_workload.py`는 LAYER·LINK·좌표 **고정 입력 하나**를 300회 반복한다. 이번 세션의 기록 500건도 전부 같은 입력이었다. held-out과 엣지 케이스가 일부 보완하지만 실제 입력 다양성은 낮다.
  - 그리드 포트의 중복 제거 키는 `(x*1e6).round()`(0.5에서 0에서 멀어지는 쪽으로 반올림)다. Python `round(x, 6)`은 짝수 쪽으로 반올림한다([lib.rs:94-96](../.fast/ports/src.core.services.map_geometry.build_grid_sweep_coords/src/lib.rs#L94)). 정확히 중간값인 경우에만 다르고 주석에 문서화돼 있다. 위험은 낮다.
- **작업**
  1. 릴리스 step에서 `port`와 `build` 사이에 활성 4종 `fast-anything verify <id>`를 실행한다. 하나라도 실패하면 릴리스를 중단한다.
  2. 워크로드 입력을 다양화한다. 테스트 픽스처(`tests/test_fin_land.py`, `tests/test_map_geometry.py`)의 layer 문자열(빌라 `isVilla`, `article_detail`, 다중 레이어, 손상 입력, 공백 포함)과 줌 10~19·rings 0~3·한국 경계 좌표를 순환시킨다.
  3. 그리드 키는 `round_ties_even()`으로 맞추는 방안을 검토한다. 바꾸면 verify를 다시 통과해야 한다.
- **완료 기준**: 릴리스 로그에 verify 4종 통과 수가 남는다. 기록에 서로 다른 입력이 20종 이상 포함된다.
- **주의**: verify에 실패한 포트는 `enable`하지 않는다. recordings를 고쳐서 통과시키지 않는다([RUST_PORT_HANDOVER](./RUST_PORT_HANDOVER_2026-12-02.md) 규칙).
- **참고**: `parse_fin_article_list`(점유 49.9%)는 Rust 포트가 0.8배로 더 느려서 미활성이다. 개선하려면 Python 안에서 호출 수를 줄여야 한다(그룹 전개, `fin_article_to_legacy` 중복 호출 제거). 실제 크롤링에서는 네트워크 시간이 지배적이므로, 실크롤 시간 분해(네트워크·파싱·DB)를 먼저 측정해야 투자 판단을 할 수 있다.

### R6. 대량 내보내기의 후속 (P2)

- **확인**
  - v15.16에서 1,000건 초과 저장은 백그라운드 워커로 처리한다([io_actions.py:224](../src/ui/widgets/crawler_tab_parts/io_actions.py#L224), [export_worker.py](../src/ui/widgets/crawler_tab_parts/export_worker.py)). UI 멈춤 문제는 해소됐다.
  - [scripts/perf_export.py](../scripts/perf_export.py)는 **tracemalloc을 켠 채로 시간을 잰다**. 그래서 시간이 5~8배 부풀려진다.

    | 건수 | 형식 | perf_export(tracemalloc) | 실제(tracemalloc 끔) |
    |---|---|---|---|
    | 10,000 | json | 1.003s | 0.135s |
    | 10,000 | xlsx | 11.35s | 1.89s |
    | 50,000 | xlsx | 55.5s / peak 355MB | 9.85s |
    | 50,000 | csv / json | 0.62s / 5.19s | 0.27s / 0.67s |

  - fast-anything 스캔 결과, xlsx 시간의 거의 전부가 openpyxl 내부에 있다(`export_excel` 자체 시간 1.8%). **Rust 포트 대상이 아니다.**
  - openpyxl `write_only` 시제품(10,000건, 같은 채우기 스타일): 시간은 1.89s → 2.13s로 비슷하지만 **최대 메모리는 61MB → 1MB**로 줄었다.
  - JSON: `json.dump(f, indent=2)` 스트리밍을 `f.write(json.dumps(..., indent=2))`로 바꾸면 **바이트가 동일**하고, 10,000건 실제 파일 기준 0.134s → 0.031s다.
  - JSON 경로는 진행률·취소 고리가 없다. 워커가 시작 전에만 취소를 확인한다([export_worker.py:66-71](../src/ui/widgets/crawler_tab_parts/export_worker.py#L66)).
- **작업**
  1. `perf_export.py`에서 시간 측정과 메모리 측정을 따로 실행한다. 판정 임계값(500ms)도 보정한 값으로 다시 평가한다.
  2. `export_excel`을 `Workbook(write_only=True)` + `WriteOnlyCell`로 바꾼다. 헤더 스타일·거래유형 채우기·신규 강조·가격변동 글꼴·열 너비(행 쓰기 전에 `column_dimensions`)·`freeze_panes`를 유지한다.
  3. `export_json`을 `dumps` 후 한 번에 쓰도록 바꾼다(출력 바이트 동일성 테스트). 필요하면 직렬화 전후에 취소를 확인한다.
- **완료 기준**: 기존 Excel·CSV·JSON 형식 테스트([test_export_module.py](../tests/test_export_module.py), [test_export_worker.py](../tests/test_export_worker.py))가 통과한다. 50,000건 xlsx 최대 메모리가 50MB 미만이다. JSON 출력 바이트가 변경 전과 같다.
- **주의**: write_only 시트는 셀을 다시 읽을 수 없다. 저장 뒤 같은 워크북을 수정하는 코드가 없는지 확인한다.

### R7. CI 서브셋 갱신 (P1)

- **확인**: CI는 테스트 파일 65개 중 34개만 실행한다(452건 / 전체 674건). **v15.16 신규 테스트 6개가 모두 빠져 있다**: `test_visible_export`, `test_export_worker`, `test_schedule_conditions`, `test_collection_runs`, `test_geo_truncation`, `test_finish_status`. 그 밖에 `test_schedule_slot_policy`, `test_result_filters`, `test_geo_tab_wiring`, `test_map_geometry`, `test_update_manifest`, `test_build_update_manifest` 등도 빠져 있다. 릴리스 워크플로는 4개 파일만 실행한다.
- **작업**: R2를 해결한 뒤 전체 스위트(로컬 8분)를 CI에서 실행한다. 시간이 문제라면 위의 신규·핵심 파일을 서브셋에 추가한다. `scripts/ci_check.ps1`도 같은 목록으로 맞춘다.
- **완료 기준**: CI 수집 건수가 로컬 전체 실행과 같거나, 빠진 파일 목록과 그 사유가 ci.yml 주석에 적혀 있다.

### R8. 표시 목록 내보내기의 잔여 경계 (P2)

- **확인**: [io_actions.py:140-142](../src/ui/widgets/crawler_tab_parts/io_actions.py#L140): 표의 행 수가 0이면 **필터 결과 전체를 반환**한다. 렌더 전이거나 표가 비어 있는데 데이터가 있는 상태에서 "지금 보이는 목록"을 저장하면 화면과 다른 파일이 만들어질 수 있다.
- **추정**: [filters_search.py:214-221](../src/ui/widgets/crawler_tab_parts/filters_search.py#L214) `_apply_card_filters`는 고급 필터가 켜져 있으면 묶기(`_compact_rows_data`)보다 고급 필터 결과를 우선한다. 카드 보기 + 묶기 + 고급 필터 조합에서 카드 목록이 표(묶음 대표 행)와 다를 수 있다. 테스트로 아직 확인하지 않았다.
- **작업**: 두 경계 각각에 회귀 테스트를 먼저 작성한다([test_visible_export.py](../tests/test_visible_export.py)). 0행일 때 반환할 값을 "빈 목록 → '조건에 맞는 매물이 없습니다'"로 할지 정책으로 정한 뒤 고친다.

### R9. 기존 계획의 신규 기능 (P2/P3, 계획 유지)

- **N1 지도에서 찾은 단지를 묶음에 넣기**: 2026-12-13 후속 작업에서 구현됐다
  (`발견 단지` 표에 「선택한 단지를 묶음에 넣기」 버튼, 등록 확인 행만 대상,
  `get_complex_db_id` 해석, `groups_updated` 예약 갱신, 회귀 4건).
  설계·검증 기준은 [PROJECT_ENHANCEMENT_PLAN.md §4 N1](./PROJECT_ENHANCEMENT_PLAN_2026-12-12.md)을 따랐다.
- **N2 작업환경 백업 묶음**: 미구현. 계획대로 수요가 확인될 때까지 보류한다. 우선 DB 백업 안내에 JSON 설정 파일(예약·내보내기 템플릿·필터 프리셋)의 위치를 적는 문서 작업만 한다.

### R10. 정리 (P3)

- [bootstrap.py:306](../src/ui/app_parts/lifecycle_parts/bootstrap.py#L306): 연결되지 않은 슬롯을 `disconnect`해서 테스트마다 `RuntimeWarning: Failed to disconnect`가 발생한다(전체 실행에서 48건). 연결 여부 플래그를 두거나 `Qt.UniqueConnection`을 써서 경고를 없앤다.
- `NAVERLAND_SKIP_PLAYWRIGHT_TESTS`는 [release.yml:20](../.github/workflows/release.yml#L20)과 [build_local.ps1:27](../scripts/build_local.ps1#L27)에서 설정하지만 **어떤 코드도 읽지 않는다**. conftest에 skip 규칙을 구현하거나 설정을 제거한다(R2의 소켓 가드와 함께 결정).
- `PROJECT_ENHANCEMENT_PLAN.md`는 git에서 추적하지 않는 v15.15 시점 문서다. 이 문서로 대체되었음을 표시하거나 docs로 옮겨 이력으로 둔다(사용자 결정).

---

## 3. 착수 가이드 (다른 에이전트용)

- **읽을 것**: [AGENTS.md](../AGENTS.md), [README.md](../README.md), 이 문서, [RUST_PORT_HANDOVER_2026-12-02.md](./RUST_PORT_HANDOVER_2026-12-02.md), [FAST_ANYTHING_BOTTLENECK_ANALYSIS_2026-12-02.md](./FAST_ANYTHING_BOTTLENECK_ANALYSIS_2026-12-02.md).
- **코드 탐색**: `.codegraph/`가 있으므로 `codegraph_explore`를 먼저 쓴다.
- **테스트 환경 변수**: `QT_QPA_PLATFORM=offscreen`, `PYTHONNOUSERSITE=1`, `NAVERLAND_SKIP_PLAYWRIGHT_BROWSER_CHECK=1`. 가상환경은 `.venv-ci`(Python 3.15.3 ARM64). `ruff`는 venv에 없고 전역 `ruff`를 쓴다.
- **fast-anything 루프**: `fast_scan`(`.fast_probe_workload.py`) → `fast_port <id>` → `src/lib.rs` 수정 → `fast_verify` → `fast_enable` → `fast_bench` → `fast_report`.
  - 이 PC에서 verify를 하려면 R4의 ARM64 링커가 먼저 필요하다.
  - `fast_port`는 추적 중인 `TASK.md`·`config.toml`·`Cargo.toml`을 재생성한다. 의도하지 않았다면 `git checkout -- .fast/ports`로 되돌린다. `src/lib.rs`는 건드리지 않는다(이번 세션에서 해시로 확인).
- **금지·주의**: 실제 네이버 요청이 발생하는 테스트를 새로 만들지 않는다. 릴리스·태그·푸시는 사용자 승인 뒤에만 한다. 서명 키 값은 로그에 남기지 않는다.
- **각 과제 완료 시**: `pytest -q` 전체, `npx --yes pyright`, `ruff check src tests`를 실행하고, `update_history.md`와 이 문서의 상태 열을 갱신한다.
