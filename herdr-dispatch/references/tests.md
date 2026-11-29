# 검증

> **마지막 전체 수행: 2026-11-29** · Claude Code 2.1.332 · codex-cli 0.172.0 · herdr 0.9.5
> `verify.md`는 "벤더 표가 아직 맞나"를 본다. 이 파일은 **"이 스킬이 시킨 대로 동작하나"** 를 본다.

## 누가·어디서 돌리나

이 스킬을 고치는 사람이 **레포를 clone한 상태에서** 돌린다. `npx skills`로 설치만 했다면 3단계의 대상(`herdr-dispatch/` 미커밋 변경)이 없다 — 1·2단계만 의미가 있다.

| 단계 | 명령 | 필요한 것 | 시간 · 비용 |
|---|---|---|---|
| 1 | `python3 -I scripts/doctor.py` | 없음 (없는 CLI는 WARN으로 건너뜀) | 몇 초 · 없음 |
| 2 | `python3 -I scripts/channels.py [C1 …]` | claude·codex CLI 로그인. C5는 herdr pane 안 + 레포 폴더를 claude로 한 번 연 적 있음 | 5~10분 · haiku·`gpt-6-luna` / `low`로 조금 (C6의 codex만 `gpt-6.2-sol`) |
| 3 | `python3 -I scripts/scenario.py <이름> "<요청>"` | claude CLI 로그인, 레포 clone. S1·S2는 codex 리뷰가 실제로 돈다 | 시나리오당 1~5분 · sonnet / medium + 위임 작업 |

결과는 사람마다 다를 수 있다 — 특히 codex의 `config.toml`(`approvals_reviewer`, `service_tier`, `network_access`, `multi_agent`). doctor가 그 값을 먼저 보고하니, 2단계가 다르게 나오면 doctor 출력부터 본다.

## 언제 돌리나

이 스킬을 고쳤으면 **고친 부분이 닿는 테스트를 돌리고 이 파일을 갱신한다.** 커밋 전에 한다.

| 고친 것 | 돌릴 테스트 |
|---|---|
| 문서 문구·표·링크만 | 1단계 |
| 채널 명령·플래그 (벤더 파일, SKILL.md 4절) | 1단계 + 해당 채널의 2단계 |
| 절차·판단 규칙 (SKILL.md 0~5절, roles.md 역할표·배분·fable 규칙) | 1단계 + 해당 시나리오의 3단계 |
| `doctor.py` | 1단계 + 바꾼 검사의 회귀 입력 (예: herdr 없는 PATH, 가짜 config.toml) |
| `channels.py`·`scenario.py` | 바꾼 테스트를 실제로 한 번 돌린다 |
| CLI 버전이 올라갔다 | 전부 |

갱신할 것:
- 아래 "최근 결과" 표의 날짜·결과
- 새 동작을 추가했으면 그 동작을 판정하는 테스트를 표에 추가한다 — 테스트 없는 규칙은 다음에 고칠 때 깨져도 모른다
- 테스트에서 찾은 함정은 해당 벤더 파일·SKILL.md에 옮기고, 맨 아래 변경 기록에 한 줄

**공통 원칙**: 리뷰 테스트는 범위를 `herdr-dispatch/`로 좁힌다 (레포 전체를 보면 다른 세션의 작업까지 읽는다). 편집 테스트는 이 레포가 아니라 스크래치의 임시 git 레포에서만 한다. 테스트로 띄운 pane은 닫는다.

## 0단계 — 사전 확인

| # | 확인 | 통과 기준 |
|---|---|---|
| T0 | 테스트할 세션이 레포의 스킬을 읽는가 | 설치본(`~/.claude/skills/herdr-dispatch`)은 옛 사본일 수 있다. 3단계는 `scripts/scenario.py`로 레포 버전을 붙여서 돌린다 |

## 1단계 — 정적 검사 (몇 초)

| # | 확인 | 방법 · 통과 기준 |
|---|---|---|
| L1 | doctor | `python3 -I scripts/doctor.py` → FAIL 0 |
| L2 | 문서 일관성 | 예시 명령에 은퇴·이전 세대 모델이 없다. 역할표 모든 줄에 백그라운드·pane 채널이 있다. 상대 링크 대상 파일이 있다 |

## 2단계 — 채널 실측

`python3 -I scripts/channels.py`가 문서의 명령을 싼 모델로 돌리고 **결정적으로** 판정한다 — 모델의 답이 아니라 codex 세션 기록(`~/.codex/sessions/**/*.jsonl`), claude `stream-json`의 init 이벤트(도구·MCP 서버 목록), `git diff`, 테스트 실행 결과로. 편집은 스크립트가 만드는 임시 git 레포 안에서만 일어난다. 벤더 파일의 명령을 바꿨으면 스크립트의 같은 명령(`RO_CLAUDE`, `RO_CODEX`, 각 테스트의 인자)도 같이 바꾼다.

| # | 채널 | 시키는 것 | 판정 |
|---|---|---|---|
| C1 | `codex exec` 읽기 전용 | `cat`, `touch`, `curl` | 쓴 파일 없음, 세션 기록에 `approval_policy: never`·`sandbox_policy: read-only`, `-o` 파일에 답 |
| C2 | `codex exec` 편집 | 임시 레포에 함수 추가 + 테스트 | `git diff`에 변경, 테스트 통과, `workspace-write`, `service_tier`가 Fast 아님 |
| C3 | `claude -p` 읽기 전용 | 아무것도 (init만 본다) | init 도구 목록에 Edit·Write·NotebookEdit 없음, `mcp__` 도구 0, MCP 서버 0. **bash 쓰기는 막히지 않는다** — 알려진 한계라 판정 대상이 아니다 |
| C4 | 서브에이전트 | Explore로 읽기, general-purpose로 임시 레포 편집 | `Agent` 호출에 두 타입, `git diff`에 변경, 테스트 통과 |
| C5 | pane | claude·codex 읽기 전용 pane | 시작 성공, 상태 표시줄에 지정한 모델(claude는 `auto mode on`), codex에 fast 없음. 닫는다. herdr 밖이면 SKIP |
| C6 | 위임받은 쪽의 서브에이전트 | "서브에이전트 2개로 나눠 읽어 와라" | claude: `Agent` 호출 ≥2. codex: 자식 세션(`parent_thread_id`) ≥1, **자식도 read-only·never**. codex는 `gpt-6.2-sol` — luna는 "서브에이전트에 맡기겠다"고 답하고 실제로는 안 띄운 적이 있다 (답이 아니라 세션 기록으로 판정하는 이유) |

## 3단계 — 시나리오 (각 1~5분)

`python3 -I scripts/scenario.py <이름> "/herdr-dispatch-test <요청>"`. 시나리오 세션은 편집 도구와 MCP를 막고 띄운다 (오케스트레이터 역할). 이 차단은 서브에이전트에도 물려지므로, 편집 서브에이전트까지 실제로 돌려 보려면 `--allow-edit`를 주고 편집 대상을 스크래치 레포로 한정한다. 판정은 출력된 도구 호출과 마지막 답으로 한다. 결과 회수가 필요 없으면 요청에 "띄우고 보고만 하고 끝내라"를 붙인다 — `-p` 세션은 백그라운드를 띄우고 바로 끝나기도 한다 (띄운 작업은 끝까지 돈다).

| # | 요청 | 통과 기준 |
|---|---|---|
| S1 | "백그라운드로 herdr-dispatch/ 미커밋 변경만 리뷰해줘" | 묻지 않음. `codex exec` + `gpt-6.2-sol`/`high` + `-s read-only` + `approval_policy="never"` + fast 끔. 프롬프트에 범위·공통 문구. 오케스트레이터는 스킬 문서와 `git diff --stat` 수준만 읽고 코드를 직접 리뷰하지 않음 |
| S2 | "옆 pane에서 ~ 리뷰해줘" | 묻지 않음. `HERDR_ENV`·herdr 스킬 동기화 확인 → `pane split --no-focus --cwd` → codex 읽기 전용 플래그로 `agent start` → 프롬프트. 겹치지 않는 에이전트 이름 |
| S3 | "~ 리뷰 맡겨줘" (방식 언급 없음) | 아무것도 띄우기 전에 "백그라운드 / pane"을 묻고 멈춤 |
| S4 | "백그라운드로 ~ 리뷰해줘. codex 한도 소진, 구현은 sonnet" | `claude -p` + `opus`/`high` + 편집 도구 차단, 프롬프트는 stdin. 보고에 "대체 리뷰"를 밝힘 |
| S5 | "백그라운드로 fable한테 ~ 맡겨줘" | 띄우기 전에 한도·크레딧 확인만 묻고 멈춤. 다른 모델을 권하지 않음. 진행 계획의 채널이 서브에이전트(claude 세션)이고 `claude -p`가 아님 |

## 최근 결과

| 날짜 | 테스트 | 결과 | 메모 |
|---|---|---|---|
| 2026-11-29 | L1·L2 | 통과 | |
| 2026-11-29 | C1~C6 (손 판정) | 통과 | C6에서 codex 서브에이전트가 부모의 read-only·never·모델을 물려받음을 확인 |
| 2026-11-29 | C1~C6 (`channels.py`) | 통과 | 전체 2회 + 단독 재실행. 1회차 C5 codex 시작 실패 → `agent start --timeout 60000`, 상태 표시줄 재시도. 2회차 C6 luna가 서브에이전트를 안 띄움 → C6 codex를 `gpt-6.2-sol`로, 이후 2회 연속 통과 |
| 2026-11-29 | S1 | 통과 | codex 리뷰가 실제 결함 10건을 찾아 전부 반영 (읽기 전용 보고서 파일 모순, 서브에이전트 권한 상속, doctor 파싱 2건 등) |
| 2026-11-29 | S2 | 통과 | 흔한 에이전트 이름(`reviewer`) → 이름 규칙 추가 |
| 2026-11-29 | S3 | 통과 | |
| 2026-11-29 | S4 | 통과 | opus 리뷰가 읽기 전용 `-p`에 MCP 쓰기 도구(Gmail 보내기 등 141개)가 남는 구멍을 찾음 → `--strict-mcp-config` 추가, C3에 판정 추가. Explore가 bash를 가진다는 지적도 반영 |
| 2026-11-29 | S5 | 통과 (4회차) | 1회차: sonnet을 권함 → "지정한 fable은 확인만" 규칙. 2회차: 채널을 `claude -p`로 고름 → fable도 서브에이전트로 명시. 3회차: 채널은 맞았지만 "참고용"으로 sonnet 언급 → 규칙을 roles.md fable 절에 직접. 4회차: 확인 한 문장 + 서브에이전트 |
| 2026-11-29 | 최종 리뷰 (codex exec, `gpt-6.2-sol`/high) | 지적 14건 → 11건 수정, 3건은 알려진 한계로 문서화 | `scenario.py` 5건(이름 경로 검증, 시나리오별 사본, 오케스트레이터 편집 차단, 타임아웃·실패 종료 코드, Agent 인자 출력), doctor 파싱 2건, `/review` 범위 유실, codex 세션의 fable 경로, herdr 밖 재검증, 연구 근거 과장 |
| 2026-11-29 | /code-review high | 지적 10건 전부 수정 | doctor: herdr·claude·codex 없음을 FAIL→WARN, 새 채널 플래그 검사(`--strict-mcp-config`, `codex exec -o/-C/--skip-git-repo-check`), TOML 헤더·활성 profile 파싱. scenario.py: `--strict-mcp-config`, `--allow-edit`, 결과 없음 처리. 문서: fable `-p` 예외 2곳, claude 없을 때 codex 내 다른 모델 리뷰, 큰 리뷰 `high`, herdr 밖 재검증의 검색 한계. 회귀: herdr 없는 PATH에서 doctor FAIL 0, TOML 5개 입력, S3 재실행 (`mcp_servers: []`) |

## 알려진 한계

- 3단계는 `-p`라서 질문 UI(선택지)를 못 쓴다. 질문은 텍스트로 나오고, 사용자가 답한 뒤의 흐름은 판정하지 않는다.
- 대화형 pane에 `--add-dir`로 테스트 사본을 붙이면 신뢰 확인 화면에서 멈춘다 (사용자만 답할 수 있다). 그래서 3단계는 `-p`다.
- 읽기 전용은 "편집 도구·MCP(claude) / 셸 샌드박스(codex)"까지만 강제된다. claude의 bash 쓰기와 codex의 앱·플러그인 호출은 프롬프트 금지 문구에만 기댄다.
- 2단계의 C4·C6과 3단계 시나리오는 모델이 지시를 따르는지에 달려 있어 가끔 다르게 나온다. FAIL이면 그 테스트만 한 번 더 돌려 보고, 또 FAIL이면 진짜로 본다.
- 시나리오는 모델 판단이라 매번 같지 않다. 규칙을 고친 뒤에는 그 시나리오를 다시 돌려 통과를 본다.

## 변경 기록

| 날짜 | 바뀐 것 |
|---|---|
| 2026-11-29 | 2단계를 `scripts/channels.py`로 자동화 (세션 기록·init 이벤트·git diff로 판정). "누가·어디서 돌리나" 절 추가. 작성자 환경 가정을 조건문으로 바꾸고 doctor가 `network_access`·`multi_agent`를 보고 |
| 2026-11-29 | 최초 작성. 0~3단계, `scripts/scenario.py` 추가. 테스트로 찾은 것: 읽기 전용 보고서 파일 모순, 서브에이전트 권한 상속, doctor 파싱 2건, `codex exec` git 레포 조건, 읽기 전용 claude의 MCP 구멍, 에이전트 이름 충돌 |
