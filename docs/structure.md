# 구조

## 스킬 하나

[Agent Skills](https://agentskills.io)는 에이전트에게 절차적 지식을 넘기는 오픈 포맷이다. 폴더 하나 = 스킬 하나이고, 안의 `SKILL.md`가 전부다. Claude Code · Codex · Cursor · Gemini CLI 등이 같은 포맷을 읽는다.

```
<skill-name>/
├── SKILL.md          필수 — frontmatter(name·description) + 절차. 에이전트가 읽는다
├── README.md         사람이 읽는다 — 왜 만들었나 · 무엇을 해주나 · 설계에서 정한 것
├── references/       선택 — 길어서 본문에 못 넣은 참고 자료
├── assets/           선택 — template · scaffold 파일
├── scripts/          선택 — 실행 script
└── examples/         선택 — 완성 산출물 예시
```

`SKILL.md`는 처음에 `description`만 읽히고, 요청이 그 설명과 맞을 때 본문이 통째로 로드된다. 그래서 **`description`에 trigger 문구를 넉넉히** 적고, 긴 설명은 `references/`로 뺀다.

## 배포

스킬 폴더는 repo root에 바로 둔다. `npx skills add`가 root 아래에서 `SKILL.md`를 찾으므로 따로 등록할 manifest가 없다. 폴더 이름과 frontmatter의 `name`은 같게 둔다 — `--skill <name>`이 이 이름으로 고른다.

README의 "어떤 때 쓰나" 구분(이해한다 · 진단하고 개발한다 · 전달한다)은 읽기 편하게 나눈 주제일 뿐 설치 단위가 아니다.

## 예시

산출물 예시는 각 스킬의 `examples/`에 두고, GitHub Pages로 바로 열 수 있다. 저장소 루트의 `.nojekyll`은 Pages가 파일을 그대로 서빙하게 한다.
