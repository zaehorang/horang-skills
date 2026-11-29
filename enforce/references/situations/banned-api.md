# 금지된 API

**닮은 교정:** "`useEffect` 쓰지 마", "requests 직접 쓰지 말고 우리 http 클라이언트 써", "force unwrap(`!`) 쓰지 마", "`setTimeout`으로 타이밍 맞추지 마"

**종류:** 코드 규칙

## 단계

1. **구조** — 대안 Y가 있는가? 없으면 먼저 만든다. 금지만 하고 대안이 없으면 에이전트는 다른 우회로를 찾는다. 래퍼를 만들었다면 원래 API를 직접 쓰는 곳을 래퍼로 옮긴다.
2. **타입** — 원래 API에 닿는 경로를 타입으로 없앨 수 있으면(의존성을 래퍼 타입으로만 주입) 그렇게 한다.
3. **lint** — 대부분 여기서 끝난다. **허용 위치를 명시한다.** 래퍼 구현 파일이나 프레임워크 내부처럼 원래 API가 꼭 필요한 곳은 경로로 예외를 준다. 파일 단위 비활성화 주석으로 예외를 주지 않는다.

뉘앙스가 필요한 API(올바르게 쓰려면 판단이 필요한 API)는 제품 코드에서 금지하고, 판단을 감당할 수 있는 좁은 위치에서만 허용한다.

## 도구

| 스택 | 도구 |
|---|---|
| JS·TS | ESLint `no-restricted-imports`(import 이름 단위 `importNames`), `no-restricted-syntax`(AST 선택자), `no-restricted-globals` |
| Python | Ruff `banned-api`(`[lint.flake8-tidy-imports.banned-api]`), Ruff가 없으면 `ast`로 import·호출을 찾는 테스트 |
| Swift | SwiftLint 내장 opt-in 규칙(`force_unwrapping`, `force_cast`, `force_try`)을 먼저 찾고, 없으면 `custom_rules` |
| 아무 언어 | ast-grep 규칙 |

linter에 이미 같은 규칙이 있으면(opt-in 규칙 포함) 새로 쓰지 않고 켠다.

## 메시지 예

```
requests를 직접 import하지 않는다. app/http.py의 get_json()을 쓴다. 타임아웃과 재시도가 거기 있다.
```

## 증명

- 잡는다: 과거 커밋에서 금지 API를 쓴 코드를 다시 넣는다. import 형태가 여러 가지면(`import x`, `from x import y`, 별칭) 모두.
- 통과시킨다: 대안을 쓴 코드, 허용 위치의 원래 API 사용, 현재 저장소 전체.

## 함정

- 기존 사용처가 많아 규칙을 켜자마자 실패한다 → baseline을 두고 늘어날 때만 실패시킨다. 기존 사용처는 복사될 예시이므로 범위 안에서 옮길 수 있는 만큼 옮긴다.
- 문자열 검색(grep)으로 막아 주석·문자열 속 단어까지 잡는다. 가능하면 AST 기반 도구를 쓴다.
