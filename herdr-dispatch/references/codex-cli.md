# codex 플래그

> **확인일: 2026-11-29** (공식 문서·codex pane 교차 확인 포함) · codex-cli 0.172.0 · 출처: 맨 아래 URL + `codex --help` + `~/.codex/models_cache.json` + codex 에이전트 교차 확인
> 재검증 절차는 `verify.md`. 이 파일은 codex pane이 검증한다. 모델 목록은 `scripts/codex-models.py`로 언제든 덤프할 수 있다.

채널이 둘이다 — `codex exec`(백그라운드 한 번 실행)와 pane(`herdr agent start ... --kind codex -- <여기>`). 플래그는 거의 같지만 **`codex exec`에는 `-a`와 `--search`가 없다** (아래).

| | |
|---|---|
| 모델 | `-m <이름>` — 아래 모델 표의 실제 모델명 |
| 추론 | `-c model_reasoning_effort=low\|medium\|high\|xhigh\|max\|ultra` — **항상 명시** (기본값이 모델별, 아래 표) |
| 권한 | `-s read-only -a never` (읽기 전용 — **`-a never` 필수**, 아래 경고) · `--approve-for-me` (편집 + 리뷰어 검토) |
| 속도 | `-c features.fast_mode=false` — **항상 붙인다**, 아래 설명 |

```bash
# 읽기 전용
herdr agent start reviewer --kind codex --pane <pane-id> \
  -- -m gpt-6.2-sol -c model_reasoning_effort=high -s read-only -a never -c features.fast_mode=false

# 편집
herdr agent start impl --kind codex --pane <pane-id> \
  -- -m gpt-6.2-sol -c model_reasoning_effort=medium --approve-for-me -c features.fast_mode=false
```

```bash
# 백그라운드 — 리뷰 (읽기 전용). -a 대신 approval_policy를 config로. 결과는 마지막 답만 파일로
codex exec -m gpt-6.2-sol -c model_reasoning_effort=high -s read-only \
  -c approval_policy='"never"' -c features.fast_mode=false \
  -C "$PWD" -o report.md - < prompt.md

# 백그라운드 — 편집
codex exec -m gpt-6.2-sol -c model_reasoning_effort=medium --approve-for-me \
  -c features.fast_mode=false -C "$PWD" -o report.md - < prompt.md
```

**git 레포 밖에서는 `--skip-git-repo-check`를 더한다.** `codex exec`는 기본적으로 git 레포 안에서만 시작한다.

**`codex exec`에 `-a`가 없다 — 읽기 전용이면 `-c approval_policy='"never"'`가 필수다.** 안 주면 전역의 `on-request` + `auto_review`가 남아, 2026-09-28 사고처럼 자동 리뷰어가 샌드박스 이탈을 승인할 수 있다. 2026-11-29 실측: 위 읽기 전용 명령의 세션 기록에 `approval_policy: never`, `sandbox_policy: read-only`.

**`codex exec review`는 리뷰 규칙을 못 받는다.** `--uncommitted`·`--base`·`--commit`과 커스텀 프롬프트를 같이 주면 `cannot be used with '[PROMPT]'`로 죽는다. 또 `-s`가 없어 `-c sandbox_mode='"read-only"'`로 줘야 하고, `--uncommitted`는 레포 전체의 미커밋 변경(다른 세션이 만든 파일 포함)을 본다. 그래서 위임 리뷰는 **`codex exec`에 범위와 규칙을 프롬프트로 주는 쪽**을 기본으로 한다. 2026-11-29 실측: `codex exec review --uncommitted -c sandbox_mode='"read-only"' -c approval_policy='"never"'`는 루트 읽기 전용·네트워크 차단으로 돌았다.

**codex도 서브에이전트를 쓸 수 있다** — config.toml의 `[features] multi_agent`가 켜져 있으면 (doctor가 값을 보고한다). 2026-11-29 실측(`multi_agent = true`, `[agents] max_depth = 2`): "서브에이전트 2개로 나눠 읽어 와라"고 시키면 띄웠고, 서브에이전트도 부모의 read-only·never·모델을 물려받았다 (tests.md C6). 시키지 않아도 띄우는지는 확인하지 못했으므로 프롬프트에 "필요하면 서브에이전트를 써라"를 적는다 (SKILL.md의 공통 문구). 추론 `ultra`는 자동 위임까지 켜는 별개 모드라 이 용도로 쓰지 않는다.

pane에서 웹 검색이 필요하면 `--search`를 더한다 — 기본 캐시 검색을 라이브 웹 검색으로 바꾼다. 검색은 서버 측이라 `read-only` 샌드박스·셸 네트워크 권한과 무관하다.

## fast 모드를 끈다

Fast 티어는 Standard 대비 구독 한도를 **`gpt-6.2-*`는 2배, 그 이전 모델(`gpt-6.1-*`, `gpt-6-*`)은 2.5배**로 소모한다 (크레딧·PAYG는 둘 다 2배). Ultrafast는 6배 이상이다. 위임 작업은 사람이 기다리지 않으니 속도 프리미엄을 낼 이유가 없다.

전역 `~/.codex/config.toml`에 `service_tier = "priority"`(또는 `"fast"`)가 있으면 아무것도 안 준 위임 에이전트가 Fast로 돈다 (작성자 환경에서 10월까지 그랬다. doctor가 현재 값을 보고한다). 전역 설정은 사용자가 언제든 되돌릴 수 있으므로 **`-c features.fast_mode=false`는 계속 붙인다** — Fast 기능 자체를 꺼서 전역 설정을 이긴다 (2026-10-09 실측: 플래그 없이 → `GPT-6.1-Sol medium fast`, 있으면 → `GPT-6.1-Sol medium`). Standard를 명시하고 싶으면 `-c 'service_tier="default"'`. Ultrafast 스위치는 별도다.

## 권한은 축이 두 개다

무엇에 닿을 수 있나(`-s`)와 언제 멈추나(`-a`).

| `-s` 샌드박스 | | `-a` 승인 정책 | |
|---|---|---|---|
| `read-only` | 수정·네트워크 불가 | `on-request` (Auto 프리셋. 전역 기본값은 config의 `approval_policy`) | 워크스페이스 밖 편집·네트워크는 승인 요청 |
| `workspace-write` | 워크스페이스 안 편집. 네트워크는 제품 기본 차단이지만 **config의 `[sandbox_workspace_write] network_access = true`면 열린다** (doctor가 값을 보고한다). `.git`·`.agents`·`.codex`·`.aws`는 읽기 전용 | `never` | 안 물어보고 실패로 반환 |
| `danger-full-access` | 샌드박스 없음 | (`granular` 테이블) | 프롬프트 종류별 설정. config.toml 전용, CLI 플래그로는 못 줌 |

`on-failure`는 폐기(deprecated), `untrusted`는 은퇴됐다 — 설정에 남아 있으면 codex가 시작을 거부할 수 있다.

> **⚠ `-s read-only`만으로는 읽기 전용이 아니다** (2026-09-28 실제 사고). `~/.codex/config.toml`에 `approvals_reviewer = "auto_review"`가 전역으로 켜져 있으면, 승인 정책이 기본 `on-request`로 남아 샌드박스 이탈 요청을 **자동 리뷰어가 승인**한다. PR #215 리뷰어가 이 경로로 네트워크를 쓰고 `gh api -X POST`로 사용자 계정 이름의 PR 리뷰 코멘트를 게시했다. 읽기 전용 역할은 반드시 `-a never`를 같이 줘서 이탈 요청이 승인 대신 실패로 돌아오게 한다. 프롬프트에도 "외부 게시(gh/git push/코멘트) 금지"를 명시한다.

> **⚠ `-s read-only -a never`도 앱·플러그인 도구는 막지 않는다** (2026-11-29 관찰). 검증용 읽기 전용 pane이 상태 표시줄을 보려고 Computer Use 플러그인(`cua_repl`)을 호출했고, 이 호출은 셸 샌드박스가 아니라 자동 리뷰어(guardian)가 심사해 **허용**했다. 이번엔 화면 상태를 읽기만 했고 Ghostty 접근은 OS 단에서 막혔다. 읽기 전용 역할의 프롬프트에는 "Computer Use·앱 조작 금지"도 적는다.

`-s workspace-write`만 주면 `-a`가 기본 `on-request`로 남아 계속 물어본다. 편집 역할은 대신 **`--approve-for-me`** 를 쓴다 — `on-request` + `workspace-write` + 리뷰어 자동 검토를 한 번에 세팅한다.

**`--approve-for-me`는 `-s`·`-a`와 함께 못 쓴다.** 같이 주면 `agent start`가 파싱 에러로 죽는다:

```
error: the argument '--approve-for-me' cannot be used with '--sandbox <SANDBOX_MODE>'
```

리뷰어는 승인이 이미 필요한 것만 본다 — 샌드박스 이탈, 차단된 네트워크, `request_permissions`, 부작용 있는 앱·MCP 툴 호출. 데이터 유출·자격증명 탐색·보안 약화·파괴적 행위를 기준으로 판정한다. 모델 호출이 추가로 들고, **리뷰어가 샌드박스 이탈도 승인할 수 있다** — 사람이 없으니 경계는 리뷰어 판단에 달린다.

## 모델 표 — 실제 모델명이라 낡는다

| 모델 | 위치 | 추론 단계 (기본) | 은퇴 |
|---|---|---|---|
| `gpt-6.2-sol` | 최신 워크호스. "대부분의 작업은 여기서 시작". Codex PR 리뷰 권장 모델 | `low`~`ultra` (`low`) | — |
| `gpt-6.2-astra` | 최상위. 복잡한 추론, 여러 패키지·서비스에 걸친 변경. 토큰 단가가 6.2-sol의 4배 | `low`~`ultra` (`low`) | — |
| `gpt-6.1-terra` | 효율 모델. 시각 이해·컴퓨터 사용. 이 스킬의 역할에는 안 쓴다 | `low`~`ultra` (`low`) | — |
| `gpt-6.1-sol` | 이전 세대 워크호스. "6 Astra에 가까운 성능을 더 싸게", 반복적인 장시간 작업 | `low`~`ultra` (`low`) | — |
| `gpt-6-astra` | 이전 세대 최상위 | `low`~`ultra` (`low`) | — |
| `gpt-6-sol` | 레거시. GPT-5.4의 공식 대체였다 | `low`~`ultra` (`medium`) | — |
| `gpt-6-luna` | 고volume·단순 작업용 가장 효율적인 모델. 문서는 `high`에서 시작하라고 권함 | `low`~`max`, **`ultra` 없음** (`medium`) | — |
| `gpt-5.6-sol` | 레거시 | `low`~`ultra` (`low`) | 공개 은퇴일 확인 못 함 |
| `gpt-5.6-terra` | 레거시 | `low`~`ultra` (`medium`) | 공개 은퇴일 확인 못 함 |
| `gpt-5.6-luna` | 레거시 | `low`~`max` (`medium`) | 공개 은퇴일 확인 못 함 |
| `gpt-5.5` | ChatGPT 로그인 Codex에서 2026-10-14 19:00 UTC 은퇴 (API 키 인증은 유지). 대체는 6.1-sol. 캐시에서도 사라짐 | — | 지남 |
| `gpt-5.4`, `gpt-5.4-mini`, `gpt-5.3-codex-spark` | 은퇴 (5.4는 8/31, spark는 9/14) | — | 지남 |

**한도 소모는 모델마다 다르다.** Plus 기준 5시간 로컬 메시지 추정치는 6.2-astra 6–50 / 6.2-sol 17–180 / 6.1-sol 15–160 / 6-luna 350–3,000 이다. 리뷰를 6.2-sol에 두고 astra는 큰 diff에만 쓰는 이유다.

**`/review`·`codex exec review`** 는 현재 세션 모델과 추론 강도를 쓴다 (`review_model`로 바꿀 수 있음). 위임 리뷰어 pane에서는 `/review`를 쓰지 않는다 — `/review`는 자기 리뷰 프롬프트로 새로 시작해서 앞서 준 범위 제한이 빠지고(미커밋 전체를 고르면 레포 전체), config에 `review_model`이 있으면 pane의 `-m`보다 그게 먼저다. 범위와 규칙은 일반 프롬프트로 준다.

`gpt-6.2-*`의 권장 시작 추론은 "클라이언트가 고른 값"이라 숫자가 없다. 이 스킬은 역할표의 값을 명시한다. `agent start`가 모델명으로 실패하면 `scripts/codex-models.py`로 현재 목록을 보고 같은 위치의 최신 모델로 옮긴다.

## 출처

- https://learn.chatgpt.com/docs/models — 라인업, 포지셔닝, 은퇴 공지, 추론 강도 선택
- https://learn.chatgpt.com/docs/whats-new/gpt-62-astra-sol — 6.2 출시, PR 리뷰 권장 모델
- https://learn.chatgpt.com/docs/pricing — 모델별 포함 사용량, 토큰 단가, 속도 배수
- https://learn.chatgpt.com/docs/sandboxing/auto-review — 자동 리뷰어가 심사하는 대상
- https://learn.chatgpt.com/docs/agent-approvals-security — `-s`·`-a`, 자동 리뷰어
- https://learn.chatgpt.com/docs/config-file/config-reference — `service_tier`, `features.fast_mode`, `approval_policy`, `model_reasoning_effort`
- https://learn.chatgpt.com/docs/agent-configuration/speed — fast 모드 비용 배수
- https://learn.chatgpt.com/docs/agent-configuration/subagents — `ultra`와 자동 위임
- https://learn.chatgpt.com/docs/learn/best-practices — 가장 낮은 추론 강도부터 (roles.md의 원칙)
