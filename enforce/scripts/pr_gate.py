#!/usr/bin/env python3
"""PR을 만들기 전에 enforce의 브랜치 점검을 요구하는 hook.

hook (stdin에 하네스의 PreToolUse JSON):
  PR 생성 명령이 아니면 통과. 이 커밋(HEAD)에 점검 기록이 있으면 통과.
  없으면 collect_context.py로 자료를 모으고, 종료 코드 2와 사유로 거부한다.
점검 기록:  pr_gate.py --mark   # 점검을 마친 뒤, 마지막 커밋 다음에 실행
"""
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
PR_CREATE = re.compile(r"(^|[;&|(\s])gh\s+pr\s+create\b")
# 실행되지 않는 글자는 판정에서 뺀다: heredoc 본문과 따옴표 안의 문자열
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2\s*(\n|$)", re.S)
QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")


def runs_pr_create(command):
    return bool(PR_CREATE.search(QUOTED.sub("''", HEREDOC.sub("\n", command))))


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout.strip()


def marker():
    return Path(git("rev-parse", "--absolute-git-dir")) / "enforce/checked" / git("rev-parse", "HEAD")


def main():
    if sys.argv[1:] == ["--mark"]:
        m = marker()
        m.parent.mkdir(parents=True, exist_ok=True)
        m.write_text(datetime.now().astimezone().isoformat() + "\n")
        print(f"점검 기록: {m.name[:12]}")
        return

    try:
        command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    except json.JSONDecodeError:
        return
    if not runs_pr_create(command) or marker().exists():
        return

    gathered = subprocess.run([sys.executable, str(HERE / "collect_context.py")], capture_output=True, text=True)
    sys.stderr.write(
        "이 커밋에는 enforce 브랜치 점검 기록이 없다. PR을 만들기 전에 enforce 스킬의 '브랜치 점검'을 한다.\n"
        "자료는 아래에 모아 두었다:\n"
        f"{gathered.stdout or gathered.stderr}\n"
        f"점검과 그 커밋을 마친 뒤 `python3 {HERE / 'pr_gate.py'} --mark`로 기록을 남기고 PR을 다시 만든다.\n"
    )
    sys.exit(2)


if __name__ == "__main__":
    main()
