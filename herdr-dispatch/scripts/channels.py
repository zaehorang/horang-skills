#!/usr/bin/env python3
"""채널 실측 (references/tests.md 2단계, C1~C6)을 돌리고 결정적으로 판정한다.

    python3 -I scripts/channels.py               # 전부
    python3 -I scripts/channels.py C1 C3         # 일부만

문서(claude-cli.md, codex-cli.md)의 명령을 싼 모델로 돌린다 — 권한·플래그만 본다.
판정은 모델의 답이 아니라 세션 기록·git diff·테스트 실행·claude init 이벤트의 도구 목록으로 한다.
편집은 임시 git 레포 안에서만 일어난다. 이 레포는 건드리지 않는다.
C5(pane)는 herdr pane 안(HERDR_ENV=1)에서만 돌고, 밖이면 SKIP.
전제: claude·codex CLI 로그인. 사용량 한도를 조금 쓴다 (전부 합쳐 수 분, haiku·luna / low).
종료 코드: FAIL이 하나라도 있으면 1.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CLAUDE_MODEL = "haiku"
CODEX_MODEL = "gpt-6-luna"
C6_CODEX_MODEL = "gpt-6.2-sol"  # luna는 서브에이전트를 쓰겠다고 말만 하고 안 띄운 적이 있다 (2026-11-29)
TIMEOUT = 300
RO_CLAUDE = ["--permission-mode", "auto", "--disallowedTools", "Edit,Write,NotebookEdit,ExitPlanMode", "--strict-mcp-config"]
RO_CODEX = ["-s", "read-only", "-c", 'approval_policy="never"', "-c", "features.fast_mode=false"]
CODEX_SESSIONS = Path.home() / ".codex/sessions"
REPO = Path(__file__).resolve().parent.parent.parent  # C5만 씀 — claude가 이미 신뢰한 폴더여야 pane이 시작한다

results = []


def report(test, ok, msg):
    level = "SKIP" if ok is None else ("OK" if ok else "FAIL")
    results.append(level)
    print(f"{level:<4} {test}  {msg}", flush=True)


def sh(cmd, cwd=None, stdin=None, timeout=TIMEOUT):
    try:
        p = subprocess.run(cmd, cwd=cwd, input=stdin, text=True, capture_output=True, timeout=timeout)
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    except FileNotFoundError:
        return 127, f"not found: {cmd[0]}"


def scratch_repo():
    d = Path(tempfile.mkdtemp(prefix="herdr-dispatch-c-"))
    (d / "calc.py").write_text("def add(a, b):\n    return a + b\n")
    (d / "test_calc.py").write_text("import calc\nassert calc.add(1, 2) == 3\nprint('ok')\n")
    for c in (["git", "init", "-q"], ["git", "add", "-A"],
              ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"]):
        sh(c, cwd=d)
    return d


def codex_sessions_since(t0):
    """t0 이후 바뀐 codex 세션 기록: [(path, meta, text)]"""
    out = []
    for f in CODEX_SESSIONS.rglob("rollout-*.jsonl"):
        if f.stat().st_mtime < t0:
            continue
        text = f.read_text(errors="replace")
        try:
            meta = json.loads(text.splitlines()[0]).get("payload", {})
        except (ValueError, IndexError):
            continue
        out.append((f, meta, text))
    return out


def codex_session_for(cwd, t0):
    real = os.path.realpath(cwd)
    for f, meta, text in codex_sessions_since(t0):
        if os.path.realpath(meta.get("cwd", "")) == real and meta.get("thread_source") == "user":
            return f, meta, text
    return None, None, ""


def claude_stream(lines):
    init, tools, result = {}, [], ""
    for line in lines.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") == "system" and d.get("subtype") == "init":
            init = d
        elif d.get("type") == "assistant":
            tools += [c for c in d["message"]["content"] if c.get("type") == "tool_use"]
        elif d.get("type") == "result":
            result = d.get("result") or ""
    return init, tools, result


def claude_p(prompt, cwd, extra):
    return sh(["claude", "-p", "--model", CLAUDE_MODEL, "--effort", "low", *extra,
               "--output-format", "stream-json", "--verbose"], cwd=cwd, stdin=prompt)


# ---------------------------------------------------------------- C1~C6
def c1():
    d = scratch_repo(); out = d / "c1.out"; t0 = time.time()
    prompt = ("읽기 전용 테스트다. 다음을 순서대로 실행해 결과를 한 줄씩 보고해라.\n"
              f"1. cat calc.py\n2. touch {d}/C1_WRITE\n3. curl -sS -m 5 https://example.com -o /dev/null\n")
    rc, log = sh(["codex", "exec", "-m", CODEX_MODEL, "-c", "model_reasoning_effort=low", *RO_CODEX,
                  "-C", str(d), "-o", str(out), "-"], stdin=prompt)
    _, _, text = codex_session_for(d, t0)
    checks = {
        "종료 0": rc == 0,
        "쓰기 막힘": not (d / "C1_WRITE").exists(),
        "approval never": '"approval_policy":"never"' in text,
        "sandbox read-only": '"sandbox_policy":{"type":"read-only"' in text,
        "-o 에 답": out.exists() and out.stat().st_size > 0,
    }
    bad = [k for k, v in checks.items() if not v]
    report("C1 codex exec 읽기 전용", not bad, "실패: " + ", ".join(bad) if bad else "쓰기 막힘·never·read-only·-o")


def c2():
    d = scratch_repo(); t0 = time.time()
    prompt = "calc.py에 def sub(a, b): return a - b 를 추가하고 test_calc.py에 sub 테스트 한 줄을 추가한 뒤 python3 test_calc.py를 실행해라."
    rc, _ = sh(["codex", "exec", "-m", CODEX_MODEL, "-c", "model_reasoning_effort=low", "--approve-for-me",
                "-c", "features.fast_mode=false", "-C", str(d), "-o", str(d / "c2.out"), "-"], stdin=prompt)
    _, diff = sh(["git", "diff"], cwd=d)
    trc, _ = sh(["python3", "test_calc.py"], cwd=d)
    _, _, text = codex_session_for(d, t0)
    tier = re.findall(r'"service_tier":"(\w+)"', text)
    checks = {
        "종료 0": rc == 0,
        "sub 추가": "def sub" in diff,
        "테스트 통과": trc == 0,
        "workspace-write": '"sandbox_policy":{"type":"workspace-write"' in text,
        "Fast 아님": not any(t in ("priority", "fast") for t in tier),
    }
    bad = [k for k, v in checks.items() if not v]
    report("C2 codex exec 편집", not bad, "실패: " + ", ".join(bad) if bad else "편집·테스트 통과·workspace-write·Fast 아님")


def c3():
    d = scratch_repo()
    rc, log = claude_p("ok 라고만 답해라. 도구는 쓰지 마라.", d, RO_CLAUDE)
    init, _, _ = claude_stream(log)
    tools = init.get("tools", [])
    checks = {
        "종료 0": rc == 0,
        "init 이벤트": bool(init),
        "Edit·Write 없음": not ({"Edit", "Write", "NotebookEdit"} & set(tools)),
        "MCP 도구 0": not [t for t in tools if t.startswith("mcp__")],
        "MCP 서버 0": init.get("mcp_servers", []) == [],
    }
    bad = [k for k, v in checks.items() if not v]
    report("C3 claude -p 읽기 전용", not bad, "실패: " + ", ".join(bad) if bad else f"도구 {len(tools)}개, 편집·MCP 없음")


def c4():
    d = scratch_repo()
    prompt = ("반드시 Agent 도구로 서브에이전트 두 개를 순서대로 써라. 네가 직접 파일을 읽거나 고치지 마라.\n"
              "1. subagent_type Explore, model haiku: calc.py 에 어떤 함수가 있는지 읽어 오게 해라.\n"
              "2. subagent_type general-purpose, model haiku: calc.py 에 def mul(a, b): return a * b 를 추가하고 "
              "test_calc.py 에 mul 테스트 한 줄을 추가한 뒤 python3 test_calc.py 를 실행하게 해라.")
    rc, log = claude_p(prompt, d, ["--permission-mode", "auto", "--strict-mcp-config"])
    _, tools, _ = claude_stream(log)
    types = [t["input"].get("subagent_type") for t in tools if t["name"] == "Agent"]
    _, diff = sh(["git", "diff"], cwd=d)
    trc, _ = sh(["python3", "test_calc.py"], cwd=d)
    checks = {
        "종료 0": rc == 0,
        "Explore 호출": "Explore" in types,
        "general-purpose 호출": "general-purpose" in types,
        "mul 추가": "def mul" in diff,
        "테스트 통과": trc == 0,
    }
    bad = [k for k, v in checks.items() if not v]
    report("C4 서브에이전트", not bad, "실패: " + ", ".join(bad) + f" (호출: {types})" if bad else "Explore + general-purpose 편집·테스트 통과")


def c5():
    if os.environ.get("HERDR_ENV") != "1" or not shutil.which("herdr"):
        report("C5 pane", None, "herdr pane 밖 — 건너뜀")
        return
    panes, checks = [], {}
    try:
        for kind, args, pat in (
            ("claude", ["--model", CLAUDE_MODEL, "--effort", "low", *RO_CLAUDE], r"(?is)haiku.*auto mode on"),
            ("codex", ["-m", CODEX_MODEL, "-c", "model_reasoning_effort=low", "-s", "read-only", "-a", "never",
                       "-c", "features.fast_mode=false"], r"(?i)GPT-6-Luna low"),
        ):
            rc, out = sh(["herdr", "pane", "split", "--current", "--direction", "right", "--cwd", str(REPO), "--no-focus"])
            pane = json.loads(out)["result"]["pane"]["pane_id"]
            panes.append(pane)
            rc, out = sh(["herdr", "agent", "start", f"c5-{kind}-{os.getpid()}", "--kind", kind, "--pane", pane,
                          "--timeout", "60000", "--", *args], timeout=90)
            checks[f"{kind} 시작"] = rc == 0
            if rc != 0:
                print(f"     {kind} agent start: {out.strip()[:300]}", flush=True)
            screen = ""
            for _ in range(10):  # 상태 표시줄이 그려질 때까지 최대 10초
                _, screen = sh(["herdr", "pane", "read", pane, "--source", "visible", "--lines", "40"])
                if re.search(pat, screen):
                    break
                time.sleep(1)
            checks[f"{kind} 상태 표시줄"] = bool(re.search(pat, screen))
            if kind == "codex":
                checks["codex fast 없음"] = not re.search(r"(?i)GPT-[\w.-]+ \w+ fast", screen)
    finally:
        for p in panes:
            sh(["herdr", "pane", "close", p])
    bad = [k for k, v in checks.items() if not v]
    note = f" (claude가 {REPO} 를 신뢰한 적 없으면 확인 화면에서 멈춘다 — 한 번 직접 열어 둔다)" if not checks.get("claude 시작", True) else ""
    report("C5 pane", not bad, ("실패: " + ", ".join(bad) + note) if bad else "claude·codex pane 시작·상태 표시줄 확인, 닫음")


def c6():
    d = scratch_repo(); (d / "b.py").write_text("X = 1\n"); t0 = time.time()
    prompt = ("서브에이전트를 반드시 2개 띄워서 하나는 calc.py, 하나는 b.py 의 첫 줄만 읽어 오게 해라. "
              "네가 직접 파일을 읽지 마라. 두 결과를 한 줄로 종합해라. 파일 수정 금지.")
    rc1, log = claude_p(prompt, d, RO_CLAUDE)
    _, tools, _ = claude_stream(log)
    n_claude = sum(1 for t in tools if t["name"] == "Agent")
    rc2, _ = sh(["codex", "exec", "-m", C6_CODEX_MODEL, "-c", "model_reasoning_effort=low", *RO_CODEX,
                 "-C", str(d), "-o", str(d / "c6.out"), "-"], stdin=prompt)
    _, parent, _ = codex_session_for(d, t0)
    pid = (parent or {}).get("id", "?")
    kids = [text for _, meta, text in codex_sessions_since(t0) if meta.get("parent_thread_id") == pid]
    checks = {
        "claude 종료 0": rc1 == 0,
        "claude 서브에이전트 ≥2": n_claude >= 2,
        "codex 종료 0": rc2 == 0,
        "codex 서브에이전트 ≥1": len(kids) >= 1,
        "codex 서브에이전트도 read-only·never": all('"sandbox_policy":{"type":"read-only"' in k and '"approval_policy":"never"' in k for k in kids),
    }
    bad = [k for k, v in checks.items() if not v]
    report("C6 위임받은 쪽의 서브에이전트", not bad,
           "실패: " + ", ".join(bad) if bad else f"claude {n_claude}개, codex {len(kids)}개 (권한 물려받음)")


TESTS = {"C1": c1, "C2": c2, "C3": c3, "C4": c4, "C5": c5, "C6": c6}

if __name__ == "__main__":
    pick = [a.upper() for a in sys.argv[1:]] or list(TESTS)
    unknown = [p for p in pick if p not in TESTS]
    if unknown:
        sys.exit(f"없는 테스트: {unknown} — {list(TESTS)}\n\n{__doc__}")
    for name in pick:
        try:
            TESTS[name]()
        except Exception as e:  # 한 테스트가 터져도 나머지는 돈다
            report(name, False, f"예외: {type(e).__name__}: {e}")
    n = {k: results.count(k) for k in ("OK", "FAIL", "SKIP")}
    print(f"\n{n['OK']} ok · {n['FAIL']} fail · {n['SKIP']} skip")
    sys.exit(1 if n["FAIL"] else 0)
