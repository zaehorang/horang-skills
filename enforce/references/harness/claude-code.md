# Claude Code

공식 문서: https://code.claude.com/docs/en/hooks · https://code.claude.com/docs/en/permissions

## 어디에 쓰나

`.claude/settings.json` — 프로젝트 설정. 커밋해서 모든 기여자에게 걸리게 한다. `.claude/settings.local.json`과 `~/.claude/settings.json`은 개인 설정이라 쓰지 않는다. 기존 내용은 지우지 않고 키를 합친다.

hook 스크립트는 `.claude/hooks/`나 저장소의 공용 스크립트 폴더에 두고 `${CLAUDE_PROJECT_DIR}`로 부른다. 실행 권한(`chmod +x`)을 준다.

## 권한 거부 규칙

```json
{
  "permissions": {
    "deny": [
      "Bash(git push origin main*)",
      "Bash(git commit --no-verify*)",
      "Edit(/generated/**)"
    ]
  }
}
```

- `deny`가 `ask`·`allow`보다 먼저 판정된다.
- Bash 패턴은 명령의 앞부분을 비교한다. `git -C . push`처럼 모양을 바꾸면 빠져나간다. 확실히 막아야 하면 행동 직전 hook이나 git 단계를 같이 쓴다.
- 파일 경로 규칙은 `Edit(...)`로 쓴다. `Write(...)` 경로 규칙은 판정에 쓰이지 않는다. `/path`는 작업 디렉터리 기준, `//path`는 절대 경로다.

## 행동 직전 hook (PreToolUse)

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          { "type": "command", "command": "${CLAUDE_PROJECT_DIR}/.claude/hooks/no-unsolicited-md.sh" }
        ]
      }
    ]
  }
}
```

- stdin으로 JSON이 들어온다: `tool_name`, `tool_input`(Bash는 `command`, Write·Edit는 `file_path`), `cwd` 등.
- **거부:** 종료 코드 2 + stderr에 사유. 사유가 에이전트에게 그대로 전달되므로 대안을 쓴다.
- 또는 종료 코드 0 + stdout JSON:
  ```json
  {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "..."}}
  ```
- 종료 코드 0 + 출력 없음은 "판단 없음"이다. 평소 권한 흐름으로 간다.
- `matcher`는 도구 이름이다. Bash 명령으로 좁히려면 hook 항목에 `"if": "Bash(git push *)"`를 쓸 수 있다.

## 종료 직전 hook (Stop)

```json
{
  "hooks": {
    "Stop": [
      { "hooks": [ { "type": "command", "command": "${CLAUDE_PROJECT_DIR}/.claude/hooks/verify-before-done.sh" } ] }
    ]
  }
}
```

- 붙잡기: stdout에 `{"decision": "block", "reason": "..."}` (종료 코드 0) 또는 종료 코드 2 + stderr. `reason`이 에이전트에게 다음 할 일로 전달된다.
- 입력의 `stop_hook_active`가 `true`면 이미 이 hook 때문에 계속 일하는 중이다. 같은 조건으로 다시 붙잡으면 반복된다. 조건이 바뀌지 않았으면 놓아 준다. 하네스도 연속 8번 붙잡으면 강제로 끝낸다.
- 검사는 빨라야 한다. 매 응답 끝마다 돈다. 변경이 없으면(`git status --porcelain`이 비었으면) 바로 끝낸다.

## PR 게이트

```json
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "Bash", "hooks": [ { "type": "command", "command": "python3 \"${CLAUDE_PROJECT_DIR}/.enforce/pr_gate.py\"" } ] }
    ]
  }
}
```

`if` 조건으로 좁히지 않는다. `git push && gh pr create`처럼 이어 쓴 명령도 스크립트가 직접 찾는다.

## 직접 시험하기

```bash
echo '{"tool_name":"Write","tool_input":{"file_path":"'"$PWD"'/NOTES.md","content":"x"},"cwd":"'"$PWD"'"}' \
  | CLAUDE_PROJECT_DIR="$PWD" .claude/hooks/no-unsolicited-md.sh; echo "exit=$?"
```

잡는 입력에서 종료 코드 2(또는 deny JSON), 통과시키는 입력에서 0과 빈 출력을 확인한다. settings.json은 `python3 -m json.tool .claude/settings.json`으로 문법을 확인한다.
