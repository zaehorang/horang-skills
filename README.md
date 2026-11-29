# horang-skills

에이전트에게 넘기는 **Agent Skills** 모음. 공통점은 하나다 — **이해하기 어려운 것을, 사람이 검수할 수 있는 산출물로 바꾼다.**

## 설치

[`skills`](https://github.com/vercel-labs/skills) CLI로 설치한다. Claude Code · Codex · Cursor 등 설치된 에이전트를 감지해 고르게 한다.

```bash
npx skills add zaehorang/horang-skills                  # 목록에서 골라 설치
npx skills add zaehorang/horang-skills --skill into     # 하나만
npx skills add zaehorang/horang-skills --skill into -g  # 모든 프로젝트에서 쓰기
```

갱신은 `npx skills update`. 자세한 옵션과 폴더 복사 → [docs/install.md](docs/install.md)

## study — 이해하기

```bash
npx skills add zaehorang/horang-skills --skill into --skill mechanism-explainer --skill explorable-world --skill blog-review
```

| 스킬 | 하는 일 |
|---|---|
| [`into`](./into) | PR · 논문 · 저장소 · 커뮤니티 글처럼 자료 종류마다 설명의 순서와 칸(뼈대)을 정한다. 말투와 그리기는 다른 스킬에 맡긴다 |
| [`mechanism-explainer`](./mechanism-explainer) | 시스템 하나의 내부 동작을 단계별 상태 다이어그램 + 실제 before/after로 따라가는 단일 HTML |
| [`explorable-world`](./explorable-world) | 아키텍처를 비유 세계관 지도로 바꾸고, 사건 버튼으로 요청의 흐름을 탐험하는 웹 페이지 |
| [`blog-review`](./blog-review) | 테크 블로그를 대화형으로 리뷰한다. 요약 대신 사용자의 이해를 끌어내 교정하고 학습 노트로 남긴다 |

## dev — 진단 · 개발하기

```bash
npx skills add zaehorang/horang-skills --skill ai-readiness-cartography --skill behavior-spec-extraction
```

| 스킬 | 하는 일 |
|---|---|
| [`ai-readiness-cartography`](./ai-readiness-cartography) | repo가 코딩 에이전트에게 얼마나 친화적인지 100점 rubric으로 채점한 대시보드 |
| [`behavior-spec-extraction`](./behavior-spec-extraction) | 기존 코드에서 구현 용어를 걷어낸 "관측 가능한 동작" 명세를 reverse-engineer한다 |
| [`herdr-dispatch`](./herdr-dispatch) | 옆 pane에 일을 넘길 때 모델 · 추론 강도 · 권한을 role table로 고른다. herdr 사용자만 |

## deliver — 전달하기

```bash
npx skills add zaehorang/horang-skills --skill report --skill presentation
```

| 스킬 | 하는 일 |
|---|---|
| [`report`](./report) | "한 쪽 = 한 메시지"인 A4 page-fixed 보고서와 PDF. 넘침 · 줄바꿈을 자동 검사 |
| [`presentation`](./presentation) | 장 배열과 대본을 먼저 승인받고, 화면에는 말의 근거만 옮긴 16:9 HTML 덱 |

## 더 읽기

- [docs/install.md](docs/install.md) — npx 옵션 · 갱신 · 폴더 복사
- [docs/structure.md](docs/structure.md) — 스킬 폴더 구조
- [docs/principles.md](docs/principles.md) — 이 repo의 원칙

## 라이선스

MIT
