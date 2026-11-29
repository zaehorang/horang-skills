# 보호된 브랜치

**닮은 교정:** "main에 직접 커밋하지 말랬잖아", "push 전에 물어봐", "force push 하지 마"

**종류:** 행동 규칙. 커밋·push라는 git 행동이므로 git 단계에서 막을 수 있다.

## 단계

1. **서버 (5단계)** — 원격 저장소의 브랜치 보호(직접 push 금지, PR 필수, force push 금지)가 가장 강하다. 에이전트가 설정 권한이 없으면 설정할 내용을 보고에 적는다.
2. **로컬 git hook (5단계)** — `pre-commit`에서 현재 브랜치가 보호 브랜치면 거부한다. `pre-push`에서 보호 브랜치로 가는 push와 force push를 거부한다.
   - hook 파일은 저장소에 커밋한다(`.githooks/`).
   - 클론한 뒤 자동으로 켜지게 한다: 패키지 설치 단계(`npm`의 `prepare`, `make setup`)나 세션 시작 hook에서 `git config core.hooksPath .githooks`. 지금 작업 중인 저장소에도 바로 켠다.
   - 메시지에 대안을 쓴다: "작업 브랜치를 만든다: `git switch -c <이름>`".
3. **하네스 (6단계)** — git hook의 우회로를 막는다: `git commit --no-verify`, `git push --no-verify`, `git config core.hooksPath` 변경을 권한 거부 규칙이나 행동 직전 hook으로 막는다.

## 도구

| 단계 | Claude Code | Codex |
|---|---|---|
| 우회 차단 | `permissions.deny`: `Bash(git commit --no-verify*)`, `Bash(git push --no-verify*)`, `Bash(git config core.hooksPath*)` | `^Bash$` PreToolUse hook에서 같은 명령을 거부 |

## 증명

- 잡는다: 보호 브랜치에서 실제로 `git commit`을 시도한다 → 거부. 하네스 규칙은 우회 명령을 hook·권한 판정에 넣어 거부를 확인한다.
- 통과시킨다: 작업 브랜치에서 커밋 → 성공.

증명용 커밋은 시험이 끝나면 되돌린다(`git reset --soft HEAD~1` 또는 임시 브랜치 삭제).

## 함정

- hook 파일만 커밋하고 `core.hooksPath`를 켜지 않는다. 다음 클론에서는 아무것도 막지 않는다.
- 브랜치 이름을 `main`으로만 고정한다. 저장소의 기본 브랜치 이름을 읽어서 쓴다.
