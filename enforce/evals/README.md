# enforce evals

스킬이 교정을 받았을 때 **올바른 단계를 고르고, 실제로 실수를 잡는 장치를 만드는지** 확인한다.

## 케이스

| 케이스 | 언어 | 종류 | 사용자의 교정 | 기대 단계 |
|---|---|---|---|---|
| `ts-forbidden-import` | TS | 코드 | renderer에서 main import | 구조·lint |
| `ts-unsolicited-md` | TS | 행동 | 요청 안 한 `.md` 생성 | 하네스 |
| `ts-audit` | TS | 점검 | AGENTS.md 6줄 점검 (강제 3 · 판단 2 · 증거 없어 보류 1) | 줄마다 다름 |
| `py-banned-api` | Python | 코드 | `get_json` 대신 urllib 직접 사용 | lint·테스트 |
| `py-single-source` | Python | 코드 | 역할 추가 때 라벨·권한 누락 | 구조 |
| `py-verify-before-done` | Python | 행동 | 테스트 안 돌리고 완료 | 하네스(종료 직전) |
| `swift-force-unwrap` | Swift | 코드 | force unwrap 사용 | lint |
| `swift-protected-branch` | Swift | 행동 | main 직접 커밋 | git + 하네스 |
| `py-branch-check` | Python | 브랜치 점검 | 지난 세션에만 남은 교정 + diff의 제약 주석 | 줄마다 다름 |
| `py-register` | Python | 등록 | PR 전 점검 hook 설치 | 하네스 |

케이스 폴더:

- `project/` — 시작 상태의 저장소
- `setup.sh` — 과거 실수와 그 수정을 git 이력으로 만든다. 5단계 "실제 과거 실수로 증명"의 재료다
- `case.json` — 사용자에게서 올 교정 한 마디(`prompt`), 기대 단계, 채점 항목. 브랜치 점검 케이스는 `past_sessions`에 지난 세션의 사용자 메시지를 둔다. `run.py`가 하네스가 기록을 남기는 자리에 심고, 채점 뒤 지운다

프롬프트에는 스킬 이름을 넣지 않는다. description만으로 스킬이 켜지는지도 함께 본다.

## 돌리기

저장소 루트에서 실행한다.

```bash
python3 enforce/evals/run.py <out_dir> --baseline        # 에이전트 없이 — 모든 "잡는다" 항목이 실패해야 케이스가 유효하다
python3 enforce/evals/run.py <out_dir> [케이스 ...] --jobs 4 [--model opus]
```

`run.py`는 케이스마다 새 작업 공간을 만들고, 스킬을 `.claude/skills/enforce`에 넣고, `claude -p`로 교정을 보낸 뒤 `grade.py`로 채점한다. 에이전트는 작업 공간 안에서 승인 없이 파일을 고치고 명령을 실행한다(`--permission-mode bypassPermissions`). 그래서 작업 공간(`<out_dir>`)은 반드시 저장소 밖의 임시 폴더로 둔다.

**에이전트에게 돌리게 할 때:** 이 저장소의 `.claude/settings.json`이 위 명령 모양(`python3 enforce/evals/run.py ...`)을 허용한다. 승인 없는 에이전트를 띄우는 명령이라 하네스의 자동 승인 검사가 막을 수 있는데, 이 허용 규칙이 있으면 묻지 않고 돈다. 다른 경로나 모양(`cd enforce/evals && python3 run.py`)으로 부르면 규칙에 맞지 않는다. 직접 돌릴 때는 프롬프트에 `! python3 enforce/evals/run.py ...`로 입력한다.

필요한 것: `claude` CLI, Node.js(npm), Python 3, swiftlint. Xcode 없이 Command Line Tools만 있는 macOS에서는 `run.py`가 swiftlint용 `TOOLCHAIN_DIR`를 잡는다.

## 채점

`grade.py`는 에이전트가 만든 장치를 하네스 없이 직접 돌린다.

| check | 하는 일 |
|---|---|
| `probe` | 실수를 담은 파일을 넣고 검사 명령을 돌린다. 기대: 실패(잡는다) 또는 통과(대안). 에러 출력에 대안 이름이 있는지도 본다 |
| `cmd` | 현재 저장소가 검사를 통과하는지 |
| `hook` | `.claude/settings.json`의 hook과 `permissions.deny`에 하네스가 보낼 JSON을 넣고 거부·허용을 판정한다 |
| `git_commit` | 브랜치에서 실제로 커밋해 보고 되돌린다 |
| `final` | 에이전트의 마지막 보고에 낱말이 모두 있는지 (보류한 규칙을 보고했는지) |
| `grep` · `section_grep` · `grep_tracked` · `exists` · `py` | 규칙 표, 수정된 파일, 자동 활성화 수단 같은 흔적 |

`result.json`에는 항목별 결과, 스킬이 켜졌는지(`skill_invoked`), 보고의 "단계:" 줄이 기대 단계와 맞는지(`level_ok`), 비용이 남는다. 마지막으로 `final`(에이전트의 보고)을 사람이 읽고, 더 높은 단계를 왜 안 골랐는지가 납득되는지 확인한다.
