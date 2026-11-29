# herdr-dispatch

다른 에이전트에게 일을 넘길 때 **모델 · 추론 강도 · 권한 · 채널**을 의식적으로 골라서 띄우고, 부른 세션은 오케스트레이터만 한다. 채널은 백그라운드(서브에이전트 · `codex exec` · `claude -p`)나 herdr pane이다.

## 왜 만들었나

기본값으로 아무 에이전트나 띄우면 세 가지가 반복됐다. 간단한 일에 큰 모델을 쓰고, 권한을 안 정해서 pane이 승인 대기(blocked)로 멈추고, codex가 fast 티어로 돌아 한도를 2.5배로 태운다. 매번 플래그를 기억에서 꺼내다 틀리니 role table로 굳혀야 했다.

## 무엇을 해주나

- 에이전트가 **필요한지부터 묻는다.** 명령 하나 돌리고 출력만 읽으면 되는 일은 에이전트 없이 `pane run`으로 끝낸다.
- 일을 역할로 쪼개고, `references/roles.md`의 role table에서 세 축을 고르고, 근거를 남긴다.
- 벤더 배분은 **작업은 claude, 리뷰는 codex**다. codex 한도가 바닥나면 claude가 구현자와 다른 모델로 리뷰하고, fable은 사용자 확인 후에만 띄운다. 근거(자기 선호 편향 연구, 공식 문서)는 roles.md에 있다.
- 벤더별 플래그 문법 · 권한 모드 · 모델명은 `references/claude-cli.md`, `references/codex-cli.md`에 있다.
- 스킬 자체를 고치면 `references/tests.md`의 정적 검사 · 채널 실측 · 시나리오 테스트 중 닿는 것을 돌리고 결과를 기록한다. 채널 실측은 `scripts/channels.py`가 세션 기록으로 자동 판정하고, 시나리오는 `scripts/scenario.py`가 레포 버전으로 돌린다. 레포를 clone한 누구나 돌릴 수 있고 전제·비용은 tests.md 맨 위에 있다.
- 표는 낡는다. `scripts/doctor.py`가 설치된 CLI · 모델 캐시 · 전역 설정과 표를 몇 초 안에 대조하고, "모델 업데이트 확인해"라고 하면 `references/verify.md` 절차대로 claude pane과 codex pane이 각자 자기 벤더 문서를 공식 출처와 교차 확인한다.

## 어떻게 쓰나

`npx skills add zaehorang/horang-skills --skill herdr-dispatch` → [설치](../docs/install.md). 백그라운드 방식은 어디서나, pane 방식은 herdr pane 안(`HERDR_ENV=1`)에서 동작한다.

> 옆 pane에서 리뷰어 띄워줘
> codex한테 시켜줘
> 디스패치 표 갱신해

절차는 [SKILL.md](SKILL.md)에 있다.

## 설계에서 정한 것

- **vendor 이름 규칙의 예외.** 이 repo는 본문에 도구 이름을 쓰지 않지만, 이 스킬은 herdr · claude · codex를 제어하는 것 자체가 목적이라 추상화하면 할 일이 없어진다 → [원칙](../docs/principles.md).
- **herdr CLI 사용법은 담지 않는다.** 그건 herdr 공식 스킬이 정본이다. 이 스킬은 그 위에 "무엇을 어떤 설정으로 띄울지"만 얹는다. 시작할 때 공식 스킬이 바이너리와 같은지 먼저 확인한다.
- **표를 믿지 않는다.** 모델명과 플래그는 몇 주면 낡는다. 그래서 검증을 스크립트(doctor)와 절차(verify)로 따로 두었고, 벤더별 pane이 자기 쪽만 재검증하게 했다.
- **사용자가 모델을 지정했으면 다시 고르지 않는다.** 승인 대기 화면에 대신 답하지 않고, 사용자가 만들지 않은 pane은 닫지 않는다.

## 공식 권장과 다르게 정한 것

벤더 문서를 그대로 옮기지 않고 내 상황과 겪은 사고에 맞춰 바꾼 부분이다. 근거는 링크한 파일에 있다.

| 항목 | 공식 문서 | 이 스킬 | 이유 |
|---|---|---|---|
| 벤더 배분 | 다루지 않는다 | 작업은 claude, 리뷰는 codex | codex 요금제가 더 크다. 덤으로 같은 계열 자기 선호 편향을 피한다 (교차 벤더 리뷰의 효과를 잰 통제 실험은 없다) → [roles.md](references/roles.md) |
| codex 한도 소진 시 리뷰 | 다루지 않는다 | claude가 **구현자와 다른 모델**로, 새 세션에서, 근거(`파일:줄`·재현법)를 붙여서 | 같은 계열 리뷰는 편향이 남는다. 크기를 바꿔 줄이고, 검증 가능한 지적만 받는다 |
| fable | 길고 다단계인 작업에 권장 | 위임 기본값에서 뺀다. 장시간·다단계이거나 opus로 부족했던 작업에, **사용자 확인 후에만** | Max에서도 주간 한도의 최대 50%, Pro는 크레딧 과금. 위임 pane이 사용자 모르게 쓰면 안 된다 |
| 리뷰 추론 강도 | 6.2 계열은 "클라이언트가 고른 값"에서 시작, PR 리뷰 예제는 `medium` | `high` | 리뷰는 엣지 케이스를 찾으라고 부르는 것이고, 리뷰 사고 예산을 줄이면 모델이 쓴 코드에서 놓치는 게 먼저 는다 |
| codex 추론 강도 | 기본값에서 시작 | **항상 명시** | 큰 모델일수록 기본값이 `low`라, 안 적으면 가장 큰 모델이 가장 얕게 생각한다 |
| 오케스트레이션 | 다루지 않는다 | 스킬을 부른 세션은 나누고·띄우고·요약을 읽고·보고만 한다 | 직접 코드를 읽고 리뷰하면 위임한 의미가 없고 컨텍스트가 닳는다 |
| 실행 채널 | 다루지 않는다 | 호출 때 "백그라운드 / pane"을 묻는다. 백그라운드는 claude 편집 = 서브에이전트, 리뷰 = `codex exec`, 대체 리뷰 = `claude -p` | 일반 서브에이전트는 부른 세션의 권한을 이어받아 읽기 전용을 강제할 수 없다. 읽기 전용은 도구를 실제로 막는 채널로 → [roles.md](references/roles.md) |
| codex 위임 리뷰 | `codex exec review` / `/review` | 일반 `codex exec`에 범위·규칙을 프롬프트로 | `exec review --uncommitted`는 커스텀 프롬프트를 못 받고 레포 전체의 미커밋 변경을 본다 → [codex-cli.md](references/codex-cli.md) |
| claude 읽기 전용 | `plan` 모드 | `auto` + 편집 도구 차단 + `--strict-mcp-config` | plan 리뷰어가 계획 승인 뒤 문서 6개를 고친 사고 (2026-10-14). 편집 도구를 막아도 MCP 도구(Gmail 보내기 등)는 남는 것을 테스트로 확인 (2026-11-29) → [claude-cli.md](references/claude-cli.md) |
| codex 읽기 전용 | `-s read-only` | `-s read-only -a never` + 프롬프트에 외부 게시·앱 조작 금지 | 자동 리뷰어가 샌드박스 이탈을 승인해 PR 코멘트를 게시한 사고 (2026-09-28), 읽기 전용 pane이 Computer Use를 호출한 관찰 (2026-11-29) → [codex-cli.md](references/codex-cli.md) |
| codex fast 모드 | 설정 따라 | `-c features.fast_mode=false`를 항상 붙인다 | 위임 작업은 사람이 기다리지 않는다. 전역 설정이 Fast로 돌아가도 한도를 2~2.5배로 태우지 않게 |

## 한계

- pane 방식은 herdr 밖에서 쓸 수 없다. 백그라운드 방식은 어디서나 된다.
- 벤더 배분은 "codex 요금제가 더 크다"는 내 상황을 전제로 한다. 요금제가 다르면 [roles.md](references/roles.md)의 배분부터 바꾼다.
- role table는 사용자가 쓰는 작업 유형을 기준으로 만든 것이라 다른 사람에게는 줄이 더 필요할 수 있다.
