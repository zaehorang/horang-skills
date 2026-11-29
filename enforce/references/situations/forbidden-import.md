# 금지된 import (모듈 경계)

**닮은 교정:** "renderer에서 main 코드 import하지 마", "UI 계층이 DB를 직접 부르면 안 돼", "feature끼리 서로 참조하지 마"

**종류:** 코드 규칙

## 단계

1. **구조** — 경계 너머의 내부를 숨긴다. 공개 진입점(`index`, 공개 모듈, 패키지)만 export하고 나머지는 패키지 내부로 둔다. 두 쪽이 같이 쓰는 타입은 공용 디렉터리(`shared/`)로 옮긴다. 언어가 모듈 단위 가시성을 지원하면(Swift 모듈·`internal`, Go `internal/`, Rust `pub(crate)`) 이걸로 끝난다.
2. **lint** — 같은 패키지 안의 디렉터리 경계라 구조로 숨길 수 없으면 import 규칙으로 막는다. **타입만 import하는 것도 막는다.** 타입 import가 다음 에이전트에게 "여기서 가져와도 된다"는 예시가 된다.

## 도구

| 스택 | 도구 |
|---|---|
| JS·TS | ESLint `no-restricted-imports`(파일별 `files` 블록 + `patterns` + `message`), 경계가 많으면 `eslint-plugin-boundaries`·dependency-cruiser |
| Python | Ruff `flake8-tidy-imports`의 `banned-api`(모듈 단위), 계층 규칙은 import-linter |
| Swift | 모듈(타깃) 분리 + `internal`. 같은 타깃 안이면 SwiftLint `custom_rules`의 정규식(`included`로 경로를 좁힌다) |
| 아무 언어 | ast-grep 규칙 + 경로 필터, 의존성 그래프를 읽는 짧은 스크립트 |

## 메시지 예

```
renderer에서 main을 import하지 않는다. 같이 쓰는 타입은 src/shared/로 옮기고 거기서 import한다.
```

## 증명

- 잡는다: 과거에 경계를 넘었던 커밋의 import 줄을 그대로 다시 넣고 검사 명령을 돌린다. 상대 경로(`../main/x`)와 별칭 경로(`@main/x`) 둘 다.
- 통과시킨다: `shared/`에서 import하는 코드, 현재 저장소 전체.

## 함정

- 상대 경로만 막고 별칭 경로·동적 `import()`·`require`를 놓친다.
- 규칙을 경계 한쪽에만 걸어서 반대 방향이 열려 있다. 교정이 한 방향이라도 반대 방향이 허용되는지 확인한다.
