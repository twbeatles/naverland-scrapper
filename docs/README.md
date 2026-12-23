# 문서 인덱스

| 문서 | 용도 |
|------|------|
| [`UI_UX_AUDIT_PLAN_2026-12-23.md`](./UI_UX_AUDIT_PLAN_2026-12-23.md) | UI/UX 점검 결과(U1~U25)·후속 과제(F1~F5)와 조치 내용 |
| [`NAVER_LAND_SURVEY_2026-12-06.md`](./NAVER_LAND_SURVEY_2026-12-06.md) | 최신 실측. fin/new/m 진입점·front-api 계약·UA·DOM 상태 확인 |
| [`FIN_LAND_MIGRATION_PLAN_2026-10-22.md`](./FIN_LAND_MIGRATION_PLAN_2026-10-22.md) | fin 전환 설계 원칙 (인페이지 fetch·묶음 펼침·폴백 순서) |
| [`RELEASE_NOTES_v15.18.md`](./RELEASE_NOTES_v15.18.md) | 현 버전 릴리스 노트 |
| [`RELEASE_UPDATES.md`](./RELEASE_UPDATES.md) | 업데이터 관련 안내 |

루트 문서: `README.md`(사용 설명서), `update_history.md`(변경 이력 최신순),
`DESKTOP_UI_DESIGN_RULES.md`(UI 규칙), `AGENTS.md`(작업 규칙).

과거 릴리스 노트·감사 기록·이전 실측·완료된 계획 문서는 2026-12-23에 정리했습니다.
필요하면 git 이력(`v15.18` 태그)에서 볼 수 있고, 과거 릴리스 노트는 GitHub Releases에도 남아 있습니다.

## 남은 과제

- **작업환경 백업 묶음**(DB·설정·프리셋 이전/복구): 미구현. 수요가 확인되면 버전·롤백 방식부터 정합니다.
- **ARM64 개발 PC의 Rust 포트 빌드**: MSVC ARM64 빌드 도구와 win32-arm64용 `fast-anything` 설치가 필요합니다.
  없으면 로컬 빌드는 순수 Python으로 동작합니다(릴리스 빌드는 영향 없음).
- **지도 격자 반올림**: Rust 포트와 Python의 중간값 반올림 차이는 문서화된 상태로 유지합니다.
