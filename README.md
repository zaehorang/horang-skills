# horang-skills

에이전트에게 넘기는 **Agent Skills** 모음. 공통점은 하나다 — **이해하기 어려운 것을, 사람이 검수할 수 있는 산출물로 바꾼다.**

```bash
npx skills add zaehorang/horang-skills                                     # 골라서 설치
npx skills add zaehorang/horang-skills --skill into                        # 하나만
npx skills add zaehorang/horang-skills --skill report --skill presentation # 여러 개
```

[`skills`](https://github.com/vercel-labs/skills) CLI가 Claude Code · Codex · Cursor 등 설치된 에이전트를 감지해 고르게 한다. `-g`를 붙이면 모든 프로젝트에서 쓴다.

## 어떤 때 쓰나

### 이해한다 — "읽어도 머리에 안 들어온다"

| 스킬 | 하는 일 |
|---|---|
| [`into`](./into) | PR · 논문 · 저장소 · 커뮤니티 글처럼 자료 종류마다 설명의 순서와 칸(뼈대)을 정한다. 말투와 그리기는 다른 스킬에 맡긴다 |
| [`mechanism-explainer`](./mechanism-explainer) | 시스템 하나의 내부 동작을 단계별 상태 다이어그램 + 실제 before/after로 따라가는 단일 HTML |
| [`explorable-world`](./explorable-world) | 아키텍처를 비유 세계관 지도로 바꾸고, 사건 버튼으로 요청의 흐름을 탐험하는 웹 페이지 |
| [`blog-review`](./blog-review) | 테크 블로그를 대화형으로 리뷰한다. 요약 대신 사용자의 이해를 끌어내 교정하고 학습 노트로 남긴다 |

### 진단하고 개발한다 — "에이전트가 이 코드에서 자꾸 헤맨다"

| 스킬 | 하는 일 |
|---|---|
| [`ai-readiness-cartography`](./ai-readiness-cartography) | repo가 코딩 에이전트에게 얼마나 친화적인지 100점 rubric으로 채점한 대시보드 |
| [`behavior-spec-extraction`](./behavior-spec-extraction) | 기존 코드에서 구현 용어를 걷어낸 "관측 가능한 동작" 명세를 reverse-engineer한다 |
| [`enforce`](./enforce) | 글로 준 지시와 교정을 lint · 테스트 · git hook · 하네스 hook으로 바꾸고, 그 장치가 실제 과거 실수를 잡는지 증명한다 |
| [`herdr-dispatch`](./herdr-dispatch) | 작업 · 리뷰를 다른 에이전트에 넘길 때 모델 · 추론 강도 · 권한 · 채널(서브에이전트 · `codex exec` · `claude -p` · herdr pane)을 고르고, 부른 세션은 오케스트레이터만 한다 |

### 전달한다 — "결과를 남에게 보여 줘야 한다"

| 스킬 | 하는 일 |
|---|---|
| [`report`](./report) | "한 쪽 = 한 메시지"인 A4 page-fixed 보고서와 PDF. 넘침 · 줄바꿈을 자동 검사 |
| [`presentation`](./presentation) | 장 배열과 대본을 먼저 승인받고, 화면에는 말의 근거만 옮긴 16:9 HTML 덱 |
| [`animated-svg-diagram`](./animated-svg-diagram) | 블로그 · 문서에 `<img>`로 넣으면 계속 움직이는 JS 없는 SVG 다이어그램. SMIL 실수를 스크립트로 잡는다 |
| [`sketch-diagram`](./sketch-diagram) | 장면 JSON을 손그림 스타일 SVG로 그린다. 한글 손글씨까지 외부 패키지 없이, 넘침 · 겹침을 스크립트로 검사 |

## 설치 뒤

- 스킬은 폴더 전체가 있어야 한다(`SKILL.md`만 복사하지 않는다). 손으로 넣는 법 → [docs/install.md](docs/install.md)
- 필요한 것. 스크립트는 모두 표준 라이브러리만 쓴다.
  - Python 3: 검사 스크립트가 있는 스킬 전부. `ai-readiness-cartography`는 3.11+
  - Node.js: `explorable-world` · `animated-svg-diagram` · `sketch-diagram`
  - 헤드리스 Chromium 계열 브라우저: `report` · `presentation`(검사와 PDF)
  - claude · codex CLI: `herdr-dispatch`. pane 방식만 herdr pane 안(`HERDR_ENV=1`)이 필요하다
  - `into`는 글뿐이라 필요한 것이 없다
- 갱신 `npx skills update` · 지우기 `npx skills remove <이름>`

## 검증

- **repo 전체** — `python3 scripts/check_skills.py`가 frontmatter `name`·`description`, 이 표의 스킬 목록, 상대 링크와 SKILL.md가 가리키는 경로, SKILL.md 본문의 도구 이름 규칙을 검사한다. CI가 push와 PR마다 돌린다. 각 규칙과 그 증명(실제 과거 커밋 `bf099fa` · `2036f67`에서 실패)은 [AGENTS.md](AGENTS.md).
- **`enforce`** — TS · Python · Swift 미니 프로젝트 10개에서 사용자의 교정 한 마디만 보내고(스킬 이름 없이), 에이전트가 만든 장치를 채점 스크립트가 하네스 없이 직접 돌렸다. 실수를 담은 파일이 검사에서 실패하는지, 대안과 현재 저장소는 통과하는지, hook이 거부·허용을 맞게 하는지, 과거 세션에만 남은 교정을 찾는지 본다. 최종 버전에서 10개 모두 description만으로 스킬이 켜졌고 필수 항목 61개를 통과했다. 케이스와 결과 → [enforce/evals](enforce/evals/README.md)

## 더 읽기

- [docs/install.md](docs/install.md) — npx 옵션 · 갱신 · 폴더 복사
- [docs/structure.md](docs/structure.md) — 스킬 폴더 구조
- [docs/principles.md](docs/principles.md) — 이 repo의 원칙

## 라이선스

MIT
