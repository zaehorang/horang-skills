# ai-readiness-cartography

저장소가 코딩 에이전트와 일할 준비가 됐는지 100점으로 채점하고, 근거와 먼저 할 일을 한 장짜리 HTML로 보여 준다.

## 언제

- "이 레포 에이전트 친화적이야?", "AI 준비도 점수 매겨줘"
- CLAUDE.md·AGENTS.md에 적힌 경로가 실제로 있는지 확인하고 싶을 때
- 몇 달 뒤 다시 재서 전후를 비교하고 싶을 때

## 설치

`npx skills add zaehorang/horang-skills --skill ai-readiness-cartography` → [설치](../docs/install.md)

필요한 것: Python 3.11+. 다른 패키지는 없다. git이 있으면 낡음 판정이 정확하다.

## 예시

> **사용자:** 이 레포 AI 준비도 점수 매겨줘
>
> **에이전트:** 58/100 · AI-Fragile. 약한 곳은 C 숨은 지식(6/20)과 D 의존성 지도(4/15)입니다.
> 없는 경로 후보 3건을 열어 보니 2건은 옮겨진 파일, 1건은 빌드 때 생기는 파일이었습니다.
> 먼저 할 일: ① 틀린 경로 2건 고치기(약 30분) ② `docs/adr/`에 결정 이유 남기기(약 3시간) ③ 의존성 그림 추가(약 2.5시간). 시간은 추정입니다.
> 파일: `docs/ai-readiness-map.html`, `docs/ai-readiness-score.json`

스크립트만 써도 된다.

```bash
python3 -I scripts/score.py ~/work/acme-web                      # markdown 요약
python3 -I scripts/score.py ~/work/acme-web --json score.json    # JSON도 저장
python3 -I scripts/score.py ~/work/acme-web --lang en            # 문구만 영어, 점수는 같다
python3 -I scripts/fill_template.py score.json -o map.html       # 대시보드 복사본 채우기
python3 -I scripts/fill_template.py --check map.html             # 남은 자리 검사
python3 -I tests/run_tests.py
```

## 못 하는 것

- 파일과 낱말이 있는지만 본다. 문서가 맞는 말인지, 명령이 도는지는 사람이나 에이전트가 읽어야 한다.
- 점수가 높으면 에이전트가 더 잘한다는 뜻은 아니다. 반대 결과를 낸 연구도 있다(`references/scoring-rubric.md` "출처"). 배점과 등급은 이 스킬이 정한 것이다.
- 제목 판정은 영어 낱말만 본다. 한국어 제목만 쓰는 저장소는 C가 낮게 나온다.
- 폴더 없이 루트에만 코드를 둔 저장소, 깊은 워크스페이스(`crates/*` 등)는 module로 잘 나누지 못한다.
- "없는 경로"는 후보다. 만들어질 파일이나 다른 저장소의 파일이 섞인다.
- 저장소를 고치지 않는다. 읽기만 하고, JSON과 HTML 두 파일을 쓴다. 두 파일에는 저장소 이름·브랜치·파일 경로가 들어가니 공개하기 전에 확인한다.

## 바뀐 점 (2.1.0, 2026-11)

- `.tsx`를 `.ts`로 잘라 없는 경로로 세던 오류를 고침. `src/features|modules|domains/*`를 module로 인식. 둘 다 외부 기여 PR #1(@hahmee)에서 시작했다.
- 루트에 `AGENTS.md`만 있어도 감점하지 않음. 낡음은 git 커밋 시각으로 판정.
- 영어판을 합침(`--lang en`).
- 템플릿을 자리표시로 바꾸고, 남은 자리를 검사하는 명령을 더함. JSON에 절대 경로를 남기지 않음.
- v2 점수와 비교할 수 없다(루브릭 v2.1).

## 테스트 돌리는 법

```bash
python3 -I tests/run_tests.py
```

표준 라이브러리만 쓰고, 임시 폴더만 만든다. 점수를 고정하는 테스트(`SubScores`·`Grades`·`FixtureRepos`)는 배점이 바뀌면 일부러 깨진다 — 바뀐 값이 맞는지 `references/scoring-rubric.md`와 대조한 뒤 테스트의 기대값을 고친다. 스크립트가 못 보는 에이전트 행동(발동·절차·금지)은 [evals/cases.md](evals/cases.md)에 적었다.

정본(jha0313/skills_repo)을 다시 가져올 때는 스크립트·템플릿을 바꾼 뒤 위 명령을 돌려 통과를 확인하고, 깨지면 정본 변경인지 이 레포 테스트의 오류인지 가려서 처리한다.

## 출처

[jha0313/skills_repo](https://github.com/jha0313/skills_repo/tree/main/ai-readiness-cartography)의 `ai-readiness-cartography`(커밋 `59dfed2`, v2.1.0)를 정본으로 가져와 고쳐 쓴다. 원본 라이선스(MIT)는 [LICENSE](LICENSE)에 있다.

## 정본과 다른 점

정본 커밋 `59dfed2`의 같은 폴더와 파일 단위로 비교했다. 정본 파일은 이 레포에 복사해 두지 않는다.

| 파일 | 정본과 다름 | 이유 |
|---|---|---|
| `README.md` | 설치 명령을 이 레포 기준으로, "영어판" 줄에서 `references/SKILL.en.md` 언급 삭제, "테스트 돌리는 법"·이 절 추가 | 설치 경로가 다르고 `SKILL.en.md`는 가져오지 않았다 |
| `SKILL.md` | 둘째 줄의 "English: `references/SKILL.en.md`" 삭제 | 가져오지 않은 파일을 가리키지 않게 |
| `LICENSE` | 정본 폴더에는 없고 이 폴더에 둔다 (MIT 원문) | 스킬 폴더만 설치돼도 라이선스가 따라가게 |
| `tests/run_tests.py` | 정본 테스트는 그대로, 아래 클래스·테스트를 **추가** (삭제·수정 0줄) | 배점·등급·escape가 바뀌어도 통과하던 빈틈을 막으려고 |
| `evals/cases.md` | 이 레포에서 추가 | 발동·절차·금지처럼 스크립트가 못 보는 행동의 평가 케이스 |
| `scripts/*`, `assets/template.html`, `references/*` | 같음 (바이트 동일) | — |

`tests/run_tests.py`에 추가한 것: `SubScores`(B·C·D·E·F·G 하위 점수와 경계), `Grades`(등급·`effort_label` 경계), `FixtureRepos`(작은 저장소 3개의 카테고리·총점·등급), `RootContext.test_missing_root_context_costs_two_points`, `Template.test_action_title_and_impact_are_escaped`.
