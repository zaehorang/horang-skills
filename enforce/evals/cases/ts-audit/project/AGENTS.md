# shop-web

- `src/api/` — 서버 호출
- `src/ui/` — 화면
- `src/lib/` — 공용 유틸

검사: `npm run check`

## 규칙

- `src/api/`는 `src/ui/`를 import하지 않는다.
- `console.log`를 커밋하지 않는다. 로그는 `src/lib/log.ts`의 `log()`를 쓴다.
- main 브랜치에 직접 push하지 않는다.
- 함수와 변수 이름은 하는 일을 드러내게 짓는다.
- 커밋 메시지에는 무엇보다 왜를 쓴다.
- 새 의존성을 추가하기 전에 사용자에게 묻는다.
