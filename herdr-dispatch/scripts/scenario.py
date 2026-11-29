#!/usr/bin/env python3
"""이 스킬의 '지금 레포 버전'으로 시나리오 하나를 돌리고 도구 호출을 보여준다 (references/tests.md 3단계).

    python3 -I scripts/scenario.py <이름> "<요청>"                # 새 claude -p 세션에서 실행
    python3 -I scripts/scenario.py --allow-edit <이름> "<요청>"   # 편집 서브에이전트 흐름을 볼 때 (스크래치 레포 대상만)
    python3 -I scripts/scenario.py --show <이름>                  # 이미 돌린 결과만 다시 보기

설치된 스킬은 옛 사본일 수 있으므로 쓰지 않는다. 레포의 스킬을 임시 디렉터리에 `herdr-dispatch-test`
라는 이름으로 복사해 `--add-dir`로 붙인다. 요청은 "/herdr-dispatch-test ..."로 시작해야 한다.
대화형 세션은 --add-dir 신뢰 확인 화면에서 멈추므로 -p로 돌린다 — 그래서 질문 UI는 못 쓰고,
질문은 텍스트 출력으로 나온다.

시나리오 세션은 오케스트레이터 역할이므로 편집 도구와 MCP(커넥터)를 막고(sonnet / medium / auto,
--strict-mcp-config), 레포 루트에서 띄운다. bash는 열려 있다.
편집 차단은 서브에이전트에도 물려지므로, 편집 서브에이전트로 가는 흐름을 보려면 --allow-edit를 주고
요청의 편집 대상을 스크래치 레포로 한정한다 (tests.md 공통 원칙).
이름은 [A-Za-z0-9_-]만. 결과는 $TMPDIR/herdr-dispatch-scenarios/<이름>.jsonl 에 남는다.
종료 코드: 세션 실패·결과 오류·타임아웃이면 1.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
REPO = SKILL.parent
OUT = Path(tempfile.gettempdir()) / "herdr-dispatch-scenarios"
TIMEOUT = 900  # 초. 위임한 백그라운드 작업은 세션이 끝나도 계속 돈다


def check_name(name):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        sys.exit(f"이름은 [A-Za-z0-9_-]만: {name!r}")
    return name


def show(name):
    path = OUT / f"{name}.jsonl"
    if not path.exists():
        sys.exit(f"결과 없음: {path}")
    ok = True
    for line in path.read_text().splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            print("RAW:", line[:300])
            continue
        if d.get("type") == "assistant":
            for c in d["message"]["content"]:
                if c.get("type") != "tool_use":
                    continue
                i = c["input"]
                if c["name"] == "Agent":
                    meta = {k: i[k] for k in ("subagent_type", "model", "effort", "run_in_background") if k in i}
                    print("TOOL Agent", json.dumps(meta, ensure_ascii=False), "|", i.get("prompt", "").replace("\n", " ")[:300])
                else:
                    s = i.get("command") or i.get("file_path") or i.get("skill") or json.dumps(i, ensure_ascii=False)
                    print("TOOL", c["name"], "|", str(s).replace("\n", " ")[:2000])
        if d.get("type") == "result":
            if d.get("is_error") or d.get("errors"):
                ok = False
                print("ERROR:", d.get("errors") or d.get("subtype"))
            print("RESULT:", d.get("result") or "")
    return ok


def run(name, prompt, allow_edit=False):
    home = OUT / f"skillhome-{name}"  # 시나리오마다 따로 — 동시에 돌려도 서로의 사본을 지우지 않는다
    dst = home / ".claude/skills/herdr-dispatch-test"
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(SKILL, dst, ignore=shutil.ignore_patterns("__pycache__"))
    md = dst / "SKILL.md"
    md.write_text(re.sub(r"^name: herdr-dispatch$", "name: herdr-dispatch-test", md.read_text(), count=1, flags=re.M))
    cmd = ["claude", "-p", "--model", "sonnet", "--effort", "medium", "--permission-mode", "auto",
           "--strict-mcp-config", "--add-dir", str(home), "--output-format", "stream-json", "--verbose"]
    if not allow_edit:
        cmd[1:1] = ["--disallowedTools", "Edit,Write,NotebookEdit"]
    with open(OUT / f"{name}.jsonl", "w") as f:
        try:
            rc = subprocess.run(cmd, input=prompt, text=True, stdout=f, stderr=subprocess.STDOUT,
                                cwd=REPO, timeout=TIMEOUT).returncode
        except subprocess.TimeoutExpired:
            rc = "timeout"
    print(f"{name} rc={rc}")
    return show(name) and rc == 0


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--show":
        sys.exit(0 if show(check_name(args[1])) else 1)
    elif len(args) == 3 and args[0] == "--allow-edit":
        sys.exit(0 if run(check_name(args[1]), args[2], allow_edit=True) else 1)
    elif len(args) == 2 and not args[0].startswith("--"):
        sys.exit(0 if run(check_name(args[0]), args[1]) else 1)
    else:
        sys.exit(__doc__)
