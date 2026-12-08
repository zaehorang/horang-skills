# claude 플래그

> **확인일: 2026-11-29** (공식 문서·claude pane 교차 확인 포함) · Claude Code 2.1.332 · Anthropic API 기준 · 출처: 맨 아래 URL + `claude --help`
> 재검증 절차는 `verify.md`. 이 파일은 claude pane이 검증한다.

채널이 셋이다 — 서브에이전트(이 세션이 claude일 때), `claude -p`(백그라운드 한 번 실행), pane(`herdr agent start ... --kind claude -- <여기>`). `-p`와 pane은 아래 플래그를 똑같이 받는다.

| | |
|---|---|
| 모델 | `--model haiku\|sonnet\|opus\|fable\|best\|opusplan` |
| 추론 | `--effort low\|medium\|high\|xhigh\|max` (기본은 모델별 — 현재 별칭이 가리키는 5.5 세대와 Fable 5.2는 `medium`, Opus 4.7은 `xhigh`, 그 외는 `high`). `--effort ultracode`도 있다 — 단계가 아니라 `xhigh` + 동적 워크플로 설정이라 위임에는 쓰지 않는다 |
| 권한 | `--permission-mode auto --disallowedTools "Edit,Write,NotebookEdit,ExitPlanMode" --strict-mcp-config` (읽기 전용 — **`plan` 아님**, 아래 경고) · `--permission-mode auto` (편집 + 분류기 검토) |

```bash
# pane — 읽기 전용
herdr agent start reviewer --kind claude --pane <pane-id> \
  -- --model sonnet --effort high --permission-mode auto \
     --disallowedTools "Edit,Write,NotebookEdit,ExitPlanMode" --strict-mcp-config

# 백그라운드 — 읽기 전용 (codex 한도 소진 시 대체 리뷰). 프롬프트는 stdin으로
claude -p --model opus --effort high --permission-mode auto \
  --disallowedTools "Edit,Write,NotebookEdit,ExitPlanMode" --strict-mcp-config < prompt.md > report.md
```

**`-p`에서 프롬프트를 `--disallowedTools` 바로 뒤에 두면 안 된다.** 이 옵션은 값을 여러 개 받아서 뒤의 프롬프트까지 도구 이름으로 먹는다 (`Permission deny rule "..." matches no known tool` 후 `Input must be provided`). stdin으로 주거나, 옵션들 앞이나 `--` 뒤에 둔다.

**읽기 전용에는 `--strict-mcp-config`를 붙인다.** (관리형 MCP 설정 `managed-mcp.json`이 배포된 환경에서는 이 플래그로 시작이 거부된다 — 그때는 빼고 프롬프트 금지 문구에 기댄다.) `--disallowedTools`는 내장 편집 도구만 막고 **MCP·커넥터 도구는 그대로 둔다.** 2026-11-29 실측 (haiku `-p` 읽기 전용): 플래그 없이 `mcp__` 도구 141개, Gmail 보내기 있음 → 플래그를 주면 0개. `--mcp-config` 없이 주면 MCP 서버를 하나도 붙이지 않는다. 리뷰에 문서 조회 MCP가 꼭 필요하면 `--mcp-config`로 그것만 넘긴다. 2026-11-29 실측: stdin으로 주면 읽기 전용 세션에서 Edit 없음, Agent(서브에이전트) 있음.

### 서브에이전트 (이 세션이 claude일 때)

Agent 도구로 띄운다. 호출마다 `model`(`haiku`·`sonnet`·`opus`·`fable`)과 `effort`를 정할 수 있고, 백그라운드로 돌리면 끝났을 때 알림과 요약만 돌아온다. 새 프로세스를 띄우지 않는다.

| 역할 | 서브에이전트 타입 | 권한 |
|---|---|---|
| 탐색 | `Explore` — 편집 도구가 없는 검색용 타입 | 편집 도구는 없지만 bash가 열려 있고, **MCP 도구는 부른 세션 것을 따른다** (`--strict-mcp-config` 같은 차단이 없다). 프롬프트에 "파일 수정·커넥터 사용 금지" |
| 구현·어려운 버그·장시간 | `general-purpose` | **부른 세션의 권한 모드를 이어받는다** (auto면 auto) |

**일반 서브에이전트는 호출마다 읽기 전용으로 만들 수 없다** — 권한 모드와 MCP 도구를 이어받기 때문이다. 리뷰는 서브에이전트가 아니라 `-p`나 pane으로 띄운다. Explore는 코드 위치를 찾는 용도라 리뷰에 쓰지 않는다. 읽기 전용 세션(`--disallowedTools`)이 띄운 서브에이전트는 차단을 물려받는다 (2026-10-14 실측: "disabled for this session, in subagents as well as here").

## 모델 별칭은 낡지 않는다

`sonnet`은 항상 최신 Sonnet을 가리킨다. 버전 번호를 쓰지 말 것. 다만 **가리키는 버전과 그 버전의 기본 effort**는 바뀌므로, 아래 표는 재검증 대상이다.

| 별칭 | 지금 가리키는 것 (Anthropic API 기준) |
|---|---|
| `haiku` | Haiku 5.5 (v2.1.293+) |
| `sonnet` | Sonnet 5.5 (v2.1.284+) |
| `opus` | Opus 5.5 (v2.1.280+) |
| `fable` | Fable 5.2 (v2.1.321+). Claude apps gateway 세션에서는 Fable 5 |
| `best` | `opus`와 같은 모델 (v2.1.321+. 그 전에는 `fable`을 따라갔다) |
| `opusplan` | 계획은 `opus`, 실행은 `sonnet` |

## fable은 한도가 따로 걸린다

| 요금제 | Fable |
|---|---|
| Max·Ultra, Team·Enterprise 프리미엄 좌석 | 주간 한도의 **최대 50%** 까지 추가 비용 없이. 다른 모델보다 한도를 빨리 소진한다 |
| Pro, Team·Enterprise 표준 좌석 | 처음부터 **사용량 크레딧(종량 과금)**. `/model` 선택기에 "Requires usage credits" |
| Free | 못 쓴다 |

`-p` 비대화형 모드는 크레딧 과금에 동의를 묻지 않고 (model-config 문서, 2026-11-29 claude pane 확인), 대화형이어도 위임 pane의 화면은 사용자가 보고 있지 않다. 그래서 fable 위임은 띄우기 전에 사용자에게 확인한다 (`roles.md`의 "fable은 언제 쓰나"). 토큰 단가는 Opus 5.5의 2배다.

## 권한 모드

여섯 개이고, 우리가 쓰는 건 `auto` 하나다 (읽기 전용은 여기에 도구 차단을 더한다):

| 모드 | 안 묻고 실행되는 것 |
|---|---|
| `manual` (설정 파일에서는 `default`) | 읽기만 |
| `plan` | 읽기 + (auto를 쓸 수 있으면) 분류기가 승인한 명령. 웹 조회를 묻는 것은 우리 실측이고 공식 문서엔 없다. 끝에 계획이 승인되면 편집이 풀린다 |
| `acceptEdits` | 편집 + `mkdir/touch/rm/rmdir/mv/cp/sed`. **그 외 bash는 전부 물어본다** |
| `auto` | 전부. 분류기가 사람 대신 심사하고, 위험 판정일 때만 멈춘다 |
| `dontAsk` | 읽기 + `allow` 규칙. 물어보는 대신 **거부**한다 |
| `bypassPermissions` | 전부. 격리된 컨테이너 전용 |

`acceptEdits`를 "편집 허용"으로 쓰면 안 된다 — bash에서 멈춘다. 편집 역할은 `auto`다.

**읽기 전용은 `plan`이 아니라 `auto` + 편집 도구 차단이다.** `plan`은 "편집하기 전에 계획을 세우는 단계"이지 읽기 전용 모드가 아니다.

> **⚠ plan 모드 리뷰어가 문서를 고쳤다** (2026-10-14 실제 사고). plan으로 띄운 리뷰어가 리뷰 결과를 수정 계획으로 만들어 `ExitPlanMode`로 승인을 요청했고, pane 화면에서 승인되자 auto 모드로 바뀌어 문서 6개를 편집했다. 이와 별개로 plan은 WebFetch·WebSearch마다 승인을 물어 pane이 자주 `blocked`가 된다.

`--disallowedTools`의 차단은 모드와 무관하게 세션 내내 유지된다. 2026-10-14 실측 (Claude Code 2.1.299, sonnet):

| 시도 | 결과 |
|---|---|
| Edit·Write | 거부 — `No such tool available: Edit. Edit is disabled for this session, in subagents as well as here.` |
| shift+tab으로 `acceptEdits`로 바꾼 뒤 Edit | 여전히 거부 |
| WebFetch·WebSearch | 승인 없이 실행 |
| bash `sed -i` | **실행됨** — 막히지 않는다 |

bash로 파일을 쓰는 길은 남는다. 읽기 전용 역할의 프롬프트에는 "파일 수정·외부 게시(gh/git push/코멘트) 금지"를 반드시 적는다.

**`auto`는 모델 제약이 있다**: Anthropic API에서는 Opus 4.6+ / Sonnet 4.6+ / Haiku 5.5 / Fable만 지원한다. 현재 별칭은 전부 통과한다. Bedrock·Foundry 같은 다른 provider는 기준이 더 높고(Sonnet 5+, Opus 4.7+) 별칭이 더 옛 모델로 풀릴 수 있다. 읽기 전용 역할도 `auto`로 띄우므로 이 제약은 모든 역할에 걸린다 — 4.6 미만 모델은 리뷰어로도 못 쓴다.

**`bypassPermissions`는 시작할 때 정한다.** `--permission-mode bypassPermissions`로 켜거나, `--allow-dangerously-skip-permissions`로 띄워 Shift+Tab 순환에 넣어 둬야 한다. 나중에 추가할 수 없으니 `agent start` 시점에 정한다.

auto 모드에서도 분류기가 기본 차단하는 것들이 있다 — force push, `git reset --hard`, `git clean -fd`, `curl | bash`, 프로덕션 배포, `terraform destroy` 류. 목록은 이보다 훨씬 길다 — 시크릿 외부 전송, 공개 저장소에 시크릿·개인 데이터 푸시(푸시 자체는 막지 않는다), 사람이 승인 안 한 PR 머지, 세션 밖에서 만든 커밋이나 이미 푸시한 커밋의 `--amend`, 프로덕션 feature flag 변경 등 (전체는 permission-modes 문서, 2026-12-08 확인). 걸리면 pane이 `blocked`가 된다. **프롬프트를 0으로 만드는 모드는 없다.**

## 처음 보는 폴더는 시작부터 멈춘다

대화형(pane)만 해당한다. `-p`는 신뢰 확인을 건너뛴다 (2026-11-29 tests.md 3단계에서 확인). `--add-dir`로 새 디렉터리를 붙여도 같은 확인 화면이 뜬다.

claude가 한 번도 연 적 없는 경로를 `--cwd`로 주면 "Is this a project you created or one you trust?" 신뢰 확인 화면에서 시작한다. herdr는 `agent_not_ready` ("blocked during startup")를 돌려준다 (2026-10-14 확인). 이 화면도 사용자 몫이다 — 이미 연 적 있는 레포 안에서 띄우거나, 사용자에게 한 번 열어 달라고 한다.

## 출처

- https://code.claude.com/docs/en/model-config — 별칭 해석, effort 단계와 기본값, 맨 아래 "Version history" 표
- https://code.claude.com/docs/en/permission-modes — 권한 모드, auto 지원 모델, 분류기 차단 목록
- https://claude.com/blog/claude-model-and-effort-level-in-claude-code — 어느 축을 올릴지 (roles.md의 원칙)
- https://support.claude.com/en/articles/15424964-claude-fable-models-on-your-plan — 요금제별 Fable 한도
- https://platform.claude.com/docs/en/about-claude/models/overview — Fable·Opus 포지셔닝, 단가
