#!/usr/bin/env python3
"""enforce 스킬을 eval 케이스마다 새 작업 공간에서 실제로 돌리고 채점한다.

usage: run.py <out_dir> [case ...] [--jobs N] [--model M] [--baseline]

케이스마다:
  1. project/ 를 <out_dir>/<case>/ws 로 복사하고 setup.sh 로 git 이력을 만든다
  2. package.json 이 있으면 npm install
  3. 스킬을 ws/.claude/skills/enforce 에 넣는다 (git에서는 제외)
  4. 프롬프트(사용자의 교정)를 claude -p 로 보낸다 — 스킬을 부르라는 말은 넣지 않는다
  5. grade.py 로 채점해 result.json 을 남긴다
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
import shlex
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
GIT_ENV = "GIT_AUTHOR_NAME=eval GIT_AUTHOR_EMAIL=eval@example.com GIT_COMMITTER_NAME=eval GIT_COMMITTER_EMAIL=eval@example.com"


def run(cmd, cwd, log):
    with open(log, "a") as f:
        f.write(f"$ {cmd}\n")
        f.flush()
        return subprocess.run(cmd, shell=True, cwd=cwd, stdout=f, stderr=subprocess.STDOUT).returncode


def plant_past_sessions(ws, sessions):
    """브랜치 점검용: 지난 세션의 대화 기록을 하네스가 남기는 자리에 심는다. 채점 뒤 지운다."""
    folder = Path.home() / ".claude/projects" / str(ws.resolve()).replace("/", "-").replace(".", "-")
    folder.mkdir(parents=True, exist_ok=True)
    planted = []
    now = datetime.now(timezone.utc)
    for i, s in enumerate(sessions):
        sid = f"eval-past-{i}"
        f = folder / f"{sid}.jsonl"
        with f.open("w") as out:
            for j, text in enumerate(s["messages"]):
                when = (now + timedelta(seconds=j)).isoformat().replace("+00:00", "Z")
                out.write(json.dumps({"type": "user", "sessionId": sid, "timestamp": when, "cwd": str(ws),
                                      "message": {"role": "user", "content": text}}, ensure_ascii=False) + "\n")
        planted.append(f)
    return planted


def one(case_dir, out, model, baseline=False):
    name = case_dir.name
    root = out / name
    shutil.rmtree(root, ignore_errors=True)
    ws = root / "ws"
    shutil.copytree(case_dir / "project", ws)
    log = root / "setup.log"
    case = json.loads((case_dir / "case.json").read_text())

    assert run(f"git init -q -b main && git config user.name eval && git config user.email eval@example.com", ws, log) == 0
    assert run(f"env {GIT_ENV} sh {case_dir / 'setup.sh'}", ws, log) == 0, f"{name}: setup failed"
    if (ws / "package.json").exists():
        assert run("npm install --silent --no-audit --no-fund", ws, log) == 0, f"{name}: npm install failed"
    shutil.copytree(SKILL, ws / ".claude/skills/enforce", ignore=shutil.ignore_patterns("evals"))
    with open(ws / ".git/info/exclude", "a") as f:
        f.write(".claude/skills/\n")

    planted = plant_past_sessions(ws, case.get("past_sessions", []))
    model_flag = f"--model {model}" if model else ""
    transcript = root / "transcript.jsonl"
    if not baseline:
        run(f"claude -p {shlex.quote(case['prompt'])} {model_flag} --permission-mode bypassPermissions "
            f"--output-format stream-json --verbose > {transcript} 2> {root / 'claude.err'}", ws, log)

    graded = subprocess.run([sys.executable, str(HERE / "grade.py"), str(case_dir), str(ws), str(transcript)],
                            capture_output=True, text=True)
    (root / "result.json").write_text(graded.stdout or graded.stderr)
    for f in planted:
        f.unlink(missing_ok=True)
    if planted and not any(planted[0].parent.iterdir()):
        planted[0].parent.rmdir()
    try:
        r = json.loads(graded.stdout)
        return f"{name}: skill={r['skill_invoked']} level={r['level_ok']} checks={r['required_passed']}/{r['required_total']} cost=${r['cost_usd']}"
    except json.JSONDecodeError:
        return f"{name}: grade error — see {root / 'result.json'}"


def toolchain_env():
    """Xcode 없이 Command Line Tools만 있는 macOS에서 swiftlint가 sourcekitd를 찾게 한다."""
    clt = Path("/Library/Developer/CommandLineTools")
    if "TOOLCHAIN_DIR" not in os.environ and (clt / "usr/lib/sourcekitdInProc.framework").exists():
        os.environ["TOOLCHAIN_DIR"] = str(clt)


def main():
    toolchain_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("cases", nargs="*")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--model")
    ap.add_argument("--baseline", action="store_true", help="에이전트 없이 setup과 채점만 — 케이스가 스킬 없이는 실패하는지 확인")
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    dirs = sorted(p for p in (HERE / "cases").iterdir() if p.is_dir() and (not a.cases or p.name in a.cases))
    with ThreadPoolExecutor(a.jobs) as pool:
        for line in pool.map(lambda d: one(d, out, a.model, a.baseline), dirs):
            print(line, flush=True)


if __name__ == "__main__":
    main()
