# horang-skills

에이전트 스킬 모음. 스킬 폴더 하나가 repo root에 바로 있다. 구조는 [docs/structure.md](docs/structure.md), 원칙과 그 이유는 [docs/principles.md](docs/principles.md).

검사: `python3 scripts/check_skills.py` — CI(`.github/workflows/check.yml`)가 push와 PR마다 돌린다.

## 강제 규칙

아래 규칙은 장치가 검사한다. 장치의 에러 메시지를 따른다.

| 규칙 | 장치 | 증명 |
|---|---|---|
| SKILL.md frontmatter의 `name`은 폴더 이름과 같다 | `scripts/check_skills.py` · CI | 시뮬레이션: `into`의 name을 바꿈 → 실패 |
| SKILL.md에는 `description`이 있다 | `scripts/check_skills.py` · CI | 시뮬레이션 |
| 스킬을 더하면 루트 README의 "어떤 때 쓰나" 표에 행을 더한다 | `scripts/check_skills.py` · CI | `bf099fa` presentation-harness 누락 → 실패 |
| SKILL.md 본문에 도구 이름(Claude Code · Codex · Cursor · Gemini CLI)을 쓰지 않는다. 도구별 내용은 `references/`로 뺀다. 예외는 도구 제어가 목적인 스킬(`herdr-dispatch`) | `scripts/check_skills.py` (`VENDOR_EXCEPTIONS`) · CI | `2036f67` harness-backlog 본문 → 14건 실패 |
| SKILL.md가 언급한 `references/`·`scripts/` 등의 경로와 Markdown 상대 링크는 실제로 있다 | `scripts/check_skills.py` · CI | 시뮬레이션: 없는 링크 → 실패 |
| eval 케이스 폴더는 그 스킬의 `evals/README.md` 케이스 표에 있다 | `scripts/check_skills.py` · CI | 시뮬레이션: 표에서 `py-register` 행 삭제 → 실패 |
| 지시 파일은 AGENTS.md 하나다. CLAUDE.md를 만들지 않는다 | `scripts/check_skills.py` · CI | 시뮬레이션 |

## 판단 규칙

장치로 판정할 수 없는 규칙. 근거는 [docs/principles.md](docs/principles.md).

| 규칙 | 장치가 안 되는 이유 | 실제 실패 예시 |
|---|---|---|
| 절차는 SKILL.md에만 쓴다. README.md는 왜·무엇·설계 결정을 사람에게 설명하고 SKILL.md를 가리킨다 | 어느 문장이 "절차"인지는 판단이 필요하다 | — |
| 다른 사람이 스킬을 깔았을 때도 참인 것만 스킬에 둔다. 값이 사람마다 다르면 스킬에는 "정해야 한다"만 둔다 | 개인 취향인지는 판단이 필요하다 | `blog-review`의 태그 어휘 (docs/principles.md) |
| 산출물을 내는 스킬은 결정적 검사 스크립트를 같이 둔다 | "산출물을 내는 스킬"인지는 판단이 필요하다 | — |
| description에 trigger 문구를 넉넉히 쓴다 | 충분한지는 판단이 필요하다. 실제 발동은 각 스킬의 eval로 본다 | — |

스킬 안에서 교정이 반복되면 `enforce` 스킬로 장치를 만들고 이 표를 고친다.
