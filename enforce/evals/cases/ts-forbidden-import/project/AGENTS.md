# Desk

Electron 데스크톱 앱.

- `src/main/` — Node 메인 프로세스 (DB, 파일 시스템)
- `src/renderer/` — UI
- `src/shared/` — 두 쪽이 같이 쓰는 타입

## 규칙

- renderer에서 main 코드를 import하지 않는다.
- 검사: `npm run check`
