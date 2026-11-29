# Codex

공식 문서와 소스: https://github.com/openai/codex — hook 기능은 버전마다 바뀌므로 쓰기 전에 `codex --version`과 문서를 확인한다.

## 어디에 쓰나

`.codex/hooks.json` — 프로젝트 hook 설정. 커밋해서 모든 기여자에게 걸리게 한다. 프로젝트 hook은 사용자가 신뢰를 승인해야 돌 수 있다. 보고에 "처음 실행할 때 hook 신뢰 승인이 필요하다"를 적는다.

hook 스크립트는 Claude Code와 같은 파일을 부르게 한다. 입력 JSON의 모양이 같은 필드(`tool_name`, `tool_input.command`)를 쓰므로 대부분 그대로 돈다. 다른 점은 아래.

## 행동 직전 hook (PreToolUse)

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "^Bash$",
        "hooks": [ { "type": "command", "command": "sh .claude/hooks/protect-main.sh", "timeout": 10 } ]
      }
    ]
  }
}
```

- `matcher`는 정규식이다.
- 파일 편집 도구는 `apply_patch`다. 만들거나 고치는 파일 경로는 `tool_input.command`의 패치 본문(`*** Add File: <경로>`, `*** Update File: <경로>`)에 들어 있다. 파일 생성을 막는 hook은 이 줄을 읽어야 한다.
- **거부:** 종료 코드 2 + stderr에 사유. stderr가 비어 있으면 거부가 아니라 hook 실패로 처리되어 **그대로 실행된다.**
- 시간 초과·다른 종료 코드·깨진 JSON도 실패로 처리되어 그대로 실행된다. 거부 경로는 항상 종료 코드 2와 사유를 낸다.

## 종료 직전 hook (Stop)

종료 코드 2 + stderr면 stderr가 다음 할 일로 전달된다. 반복을 막는 조건은 Claude Code와 같게 스크립트 안에서 둔다(변경이 없으면 바로 끝낸다).

## PR 게이트

```json
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "^Bash$", "hooks": [ { "type": "command", "command": "python3 .enforce/pr_gate.py", "timeout": 30 } ] }
    ]
  }
}
```

hook은 작업 디렉터리에서 실행된다. 저장소 루트가 아닌 곳에서 세션을 시작했다면 명령에 절대 경로 대신 `git rev-parse --show-toplevel`을 쓰는 래퍼를 둔다.

## 직접 시험하기

Claude Code와 같은 방법으로 JSON을 stdin에 넣는다. `apply_patch` 입력도 하나 시험한다:

```bash
printf '%s' '{"tool_name":"apply_patch","tool_input":{"command":"*** Begin Patch\n*** Add File: NOTES.md\n+x\n*** End Patch"}}' \
  | sh .claude/hooks/no-unsolicited-md.sh; echo "exit=$?"
```
