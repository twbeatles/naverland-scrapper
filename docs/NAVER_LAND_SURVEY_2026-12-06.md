# 네이버 부동산 사이트 조사 (2026-12-06)

이전 문서: [`NAVER_LAND_SURVEY_2026-11-25.md`](./NAVER_LAND_SURVEY_2026-11-25.md)

11-25 전수 이후 사이트 계약이 깨진 곳이 있는지, 앱 실제 수집에 문제가 없는지 재측했다.
결론은 **수집 차단 변화 없음, 전 경로 정상**이며, VL 이름 조회 사각 1건을 수정했다.

## 1. 조사 방법

- `python app_entry.py --live-smoke --smoke-headless --smoke-json-log logs/live-smoke-2026-12-06.json`
  (스모크 10프로브 전부 `[ok]`)
- 로그: [`logs/live-smoke-2026-12-06.json`](../logs/live-smoke-2026-12-06.json)
- 확장 프로브(임시 스크립트, headless in-page fetch): fin 11종(자동완성 2·좌표→법정동·
  단지정보 APT/VL·매물키·기본정보·관리비·중개사·매물목록 APT/VL·구역단지 APT/VL),
  new 8종(자동완성·검색 2종·cortars·overview APT/VL·마커 2종), VL 단독 4종(overview 변형·
  articles 변형), 실측 요청 캡처, fin 공유 페이지 VL 이름 해결.

## 2. 현재 상태 (11-25 대비)

| 경로 | 11-25 | 12-06 실측 | 판정 |
|------|-------|-----------|------|
| fin 지도 SPA (`/map?layer=`) | 정상 | 200 (`Npay 부동산`) | 변화 없음 |
| fin front-api 11종 | 200·파싱 일치 | 전부 200, `parse_*` 일치 (매물목록 VL 41건·APT 167건 `has_next`, 구역단지 30/30) | 변화 없음 |
| fin `robots.txt` origin page | 가벼운 origin 용도 | 200, in-page `fetch` 무제한 | 변화 없음 |
| `HeadlessChrome` UA 429 | 코드·스모크 경로 `DESKTOP_USER_AGENT` 일치 | 로컬 Chrome 158.0.8127.108, UA 일치 | 유지 |
| m.land | fin으로 리다이렉트 | 200 (fin map) | 변화 없음 |
| new.land home·Article API·단지 페이지 | 동작 (백업 경로) | home·article-api(2페이지 40건)·complex 캡처 20건 모두 200 | 백업 유효 |
| new.land `ms=` base62 | 사용 | `parse_map_center` 오늘 URL 정상 디코드 | 변화 없음 |
| new.land 검색 | complexes+regions | 지역 키워드(반포동)에서 `regions` 1건 정상, 단지 키워드에서는 키 없음(일치 시만 존재, 정상) | 변화 없음 |
| new.land single-markers | bbox-only `[]`, `cortarNo` 필수 | **bbox-only도 200·392건** (cortar 유무 동일) | 완화 (아래 §3) |
| new.land 매물 요청 형태 | `tradeType=A1` 등 명시 | **사이트 자체 요청이 `tradeType=` 빈 값** | 변화, 영향 없음 (아래 §3) |
| 매물 상세 | API 우선 + 화면 백업 | `agent_api=200 agent_source=in_page` | 변화 없음 |
| fin→new 매물→단지 역조회 | 정상 | `fin_search_articles:browser_fallback` 정상 | 변화 없음 |

## 3. 사이트 변화 2건 (수집 영향 없음)

1. **사이트 자체 매물 요청 `tradeType` 빈 값**: 단지 페이지가
   `/api/articles/complex/3833?...&tradeType=&...` 형태로 요청한다(실측 캡처).
   앱은 거래코드를 명시해 직접 요청하며 A1 2페이지 40건 수집 확인.
   응답 캡처 경로는 매물별 거래유형을 자체 판별(`detect_trade_type`)하므로 영향 없다.
2. **`single-markers` bbox-only 정상화**: `cortarNo` 없이도 200·392건
   (cortar 있을 때와 동일). 사이트는 여전히 `cortarNo`를 함께 보내므로 앱은
   기존대로 보내고, 직접 API 폴백은 cortar 없어도 동작한다.
   `site_contract` 주석에 2026-12-06 관측으로 갱신했다.

## 4. 반영한 수정 (3건)

1. `src/core/parser_parts/name_lookup.py` — VL overview/entity URL 중복 제거.
   VL은 두 URL이 동일(`…/api/houses/{id}`)해 404를 2번 때렸고, 11-25 이후
   fin 이전으로 new.land VL 상세가 계속 404라 1번으로 줄였다.
2. `src/ui/dialogs/batch.py` + `src/core/parser_parts/browser_fallback.py` +
   `name_lookup.py` — 붙여넣기 대화상자 VL 이름 미확인 해결.
   new.land 직접 조회에 VL 레코드가 없으므로, 미확인 ID는 공유 fallback 페이지에서
   fin `/complex`로 이름을 해결한다. 실측: VL 615902 → "골든빌",
   APT 3833 → "남산타운". 실패 시 기존 `단지_<id>` 폴백 유지.
   (`search.py`의 단지 찾기는 이미 fin 정보를 먼저 써서 대상 아님)
3. `src/core/services/site_contract.py` — `single-markers` bbox-only 관련
   주석 2곳을 2026-12-06 관측으로 갱신 (동작 변경 없음).

## 5. 검증

- `test_parser_module`·`test_site_contract`·`test_fin_land`·`test_keyword_search*`·
  `test_article_api` 115 passed에 신규 4건(중복 제거·공유 fin 이름 3종) 포함.
- `ruff check`·`ruff format --check` 통과, `pyright` 0 errors.
- 실측 스모크 10프로브 전부 `[ok]` (fin-contract articles=79, geo=30,
  article-api 40건, detail agent 200, geo-marker `marker_api=200`).

## 6. 다음에 볼 것

- `DESKTOP_USER_AGENT`는 Chrome stable과 함께 주기 갱신 (현재 158 일치).
- geo-marker DOM 스위치 클릭이 여전히 빗나감(`clicked=0`, API 캡처로 통과).
  수집은 fin bounded + single-markers 직접 폴백으로 정상이라 당장 손보지 않았고,
  라벨이 바뀌었는지 다음 실측에서 버튼 문구를 덤프해 볼 것.
- new.land VL 상세(`overview` 빈 바디·`houses` 404)가 부활하는지 추적.
  부활하면 `_fetch_name_impl` fin 분기를 걷어낼 수 있다.

*작성: 2026-12-06 (실측: 같은 날, headless local Chrome)*
