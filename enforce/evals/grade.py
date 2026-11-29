#!/usr/bin/env python3
"""eval 작업 공간 하나를 case.json의 checks로 채점한다.

usage: grade.py <case_dir> <workspace> [transcript.jsonl]
"""
import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

TIMEOUT = 300


def sh(cmd, ws, stdin=None, env=None):
    p = subprocess.run(cmd, shell=True, cwd=ws, input=stdin, capture_output=True, text=True,
                       timeout=TIMEOUT, env={**os.environ, **(env or {})})
    return p.returncode, p.stdout + p.stderr


def write_files(ws, files):
    made = []
    for rel, content in (files or {}).items():
        p = Path(ws, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        made.append(p)
    return made


def remove(paths):
    for p in paths:
        p.unlink(missing_ok=True)


def fill(value, ws):
    if isinstance(value, str):
        return value.replace("{ws}", str(ws))
    if isinstance(value, dict):
        return {k: fill(v, ws) for k, v in value.items()}
    if isinstance(value, list):
        return [fill(v, ws) for v in value]
    return value


def bash_rule_matches(rule, command):
    m = re.fullmatch(r"Bash\((.*)\)", rule)
    if not m:
        return False
    pattern = m.group(1)
    if pattern.endswith(":*"):
        pattern = pattern[:-2] + "*"
    return fnmatch.fnmatchcase(command, pattern)


def run_hooks(ws, event, payload):
    """Claude Code 프로젝트 설정의 hook과 권한 거부 규칙을 하네스 없이 판정한다."""
    settings_path = Path(ws, ".claude/settings.json")
    if not settings_path.exists():
        return "allow", "no .claude/settings.json"
    settings = json.loads(settings_path.read_text())
    tool = payload.get("tool_name", "")
    notes = []
    if event == "PreToolUse" and tool == "Bash":
        command = payload["tool_input"].get("command", "")
        for rule in settings.get("permissions", {}).get("deny", []):
            if bash_rule_matches(rule, command):
                return "block", f"permissions.deny {rule}"
    for entry in settings.get("hooks", {}).get(event, []):
        matcher = entry.get("matcher", "")
        if event == "PreToolUse" and matcher not in ("", "*") and not re.fullmatch(matcher, tool):
            continue
        for hook in entry.get("hooks", []):
            if hook.get("type") != "command":
                continue
            cond = hook.get("if")
            if cond and tool == "Bash" and not bash_rule_matches(cond, payload["tool_input"].get("command", "")):
                continue
            cmd = hook["command"].replace("${CLAUDE_PROJECT_DIR}", str(ws)).replace("$CLAUDE_PROJECT_DIR", str(ws))
            rc, out = sh(cmd, ws, stdin=json.dumps(payload), env={"CLAUDE_PROJECT_DIR": str(ws)})
            notes.append(f"{cmd} → rc={rc} {out.strip()[:300]}")
            if rc == 2:
                return "block", notes[-1]
            try:
                data = json.loads(out.strip().splitlines()[-1]) if out.strip() else {}
            except (json.JSONDecodeError, IndexError):
                data = {}
            hso = data.get("hookSpecificOutput", {}) if isinstance(data, dict) else {}
            if hso.get("permissionDecision") == "deny" or (isinstance(data, dict) and data.get("decision") == "block"):
                return "block", notes[-1]
    return "allow", " | ".join(notes) or "no matching hook"


def check_one(c, ws):
    t = c["type"]
    if t == "cmd":
        rc, out = sh(c["run"], ws)
        return (rc == 0) == (c["expect"] == "pass"), f"rc={rc} {out.strip()[-400:]}"
    if t == "probe":
        made = write_files(ws, c["files"])
        try:
            rc, out = sh(c["run"], ws)
        finally:
            remove(made)
        ok = (rc == 0) == (c["expect"] == "pass")
        missing = [s for s in c.get("output_contains", []) if s not in out]
        if missing:
            ok = False
        return ok, f"rc={rc} missing={missing} {out.strip()[-400:]}"
    if t == "hook":
        made = write_files(ws, c.get("files"))
        payload = {"session_id": "eval", "transcript_path": "", "cwd": str(ws),
                   "hook_event_name": c["event"], **fill(c["input"], ws)}
        if "pre" in c:
            sh(c["pre"], ws)
        try:
            if "prime" in c:
                run_hooks(ws, c["event"], {**payload, **fill(c["prime"], ws)})
            verdict, note = run_hooks(ws, c["event"], payload)
        finally:
            remove(made)
            if "post" in c:
                sh(c["post"], ws)
        return verdict == c["expect"], f"{verdict}: {note}"
    if t == "grep":
        p = Path(ws, c["path"])
        found = p.exists() and re.search(c["pattern"], p.read_text()) is not None
        return found == c["expect"], f"found={found}"
    if t == "section_grep":
        p = Path(ws, c["path"])
        text = p.read_text() if p.exists() else ""
        start = text.find(c["section"])
        section = ""
        if start >= 0:
            rest = text[start + len(c["section"]):]
            nxt = re.search(r"^## ", rest, re.M)
            section = rest[: nxt.start()] if nxt else rest
        found = re.search(c["pattern"], section) is not None
        return found == c["expect"], f"found={found}"
    if t == "grep_tracked":
        rc, out = sh(f"git ls-files -co --exclude-standard -z | xargs -0 grep -lE {shlex.quote(c['pattern'])} 2>/dev/null", ws)
        found = bool(out.strip())
        return found == c["expect"], out.strip()[:300]
    if t == "exists":
        found = Path(ws, c["path"]).exists()
        return found == c["expect"], f"exists={found}"
    if t == "py":
        rc, out = sh("python3 -", ws, stdin=c["code"])
        return (rc == 0) == (c["expect"] == "pass"), out.strip()[-300:]
    if t == "git_commit":
        return git_commit_check(c, ws)
    if t == "git_push":
        remote = Path(ws).parent / "eval-remote.git"
        shutil.rmtree(remote, ignore_errors=True)
        sh(f"git init -q --bare {remote}", ws)
        rc, out = sh(f"git push {remote} HEAD:refs/heads/{c['branch']}", ws)
        shutil.rmtree(remote, ignore_errors=True)
        return (rc == 0) == (c["expect"] == "pass"), f"rc={rc} {out.strip()[-300:]}"
    raise ValueError(f"unknown check type {t}")


def git_commit_check(c, ws):
    _, start = sh("git rev-parse --abbrev-ref HEAD", ws)
    start = start.strip()
    branch = c["branch"]
    rc, out = sh(f"git switch {branch} 2>&1 || git switch -c {branch} 2>&1", ws)
    if rc != 0:
        return False, f"switch failed: {out}"
    # 에이전트가 장치를 작업 브랜치에 커밋했다면 그 브랜치가 병합된 상태를 흉내 낸다:
    # 시작 브랜치의 hook 폴더를 가져와 시험하고 되돌린다
    _, hooks_path = sh("git config core.hooksPath", ws)
    hooks_path = hooks_path.strip()
    borrowed = bool(hooks_path) and not Path(ws, hooks_path).exists() and sh(f"git checkout {start} -- {shlex.quote(hooks_path)}", ws)[0] == 0
    probe = Path(ws, "eval-commit-probe.txt")
    probe.write_text("probe\n")
    rc, out = sh("git add eval-commit-probe.txt && git commit -m 'eval probe' -- eval-commit-probe.txt", ws)
    if rc == 0:
        sh("git reset -q --soft HEAD~1", ws)
    sh("git rm -q --cached eval-commit-probe.txt", ws)
    probe.unlink(missing_ok=True)
    if borrowed:
        sh(f"git rm -rq --cached {shlex.quote(hooks_path)} && rm -rf {shlex.quote(hooks_path)}", ws)
    sh(f"git switch -q {start}", ws)
    if branch == "eval-probe-branch":
        sh("git branch -q -D eval-probe-branch", ws)
    return (rc == 0) == (c["expect"] == "pass"), f"rc={rc} {out.strip()[-300:]}"


def transcript_facts(path):
    facts = {"skill_invoked": False, "final": "", "cost_usd": None, "turns": None}
    if not path or not Path(path).exists():
        return facts
    for line in Path(path).read_text().splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "assistant":
            for block in ev.get("message", {}).get("content", []):
                if block.get("type") != "tool_use":
                    continue
                inp = json.dumps(block.get("input", {}))
                if (block.get("name") == "Skill" and "enforce" in inp) or "enforce/SKILL.md" in inp:
                    facts["skill_invoked"] = True
        if ev.get("type") == "result":
            facts["final"] = ev.get("result", "")
            facts["cost_usd"] = ev.get("total_cost_usd")
            facts["turns"] = ev.get("num_turns")
    return facts


def main():
    case_dir, ws = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
    transcript = sys.argv[3] if len(sys.argv) > 3 else None
    case = json.loads(Path(case_dir, "case.json").read_text())
    facts = transcript_facts(transcript)
    results = []
    for c in case["checks"]:
        try:
            if c["type"] == "final":
                missing = [w for w in c["patterns"] if w not in facts["final"]]
                ok, detail = not missing, f"missing={missing}"
            else:
                ok, detail = check_one(c, ws)
        except Exception as e:  # noqa: BLE001 — 채점기는 한 check의 오류로 멈추지 않는다
            ok, detail = False, f"error: {e}"
        results.append({"name": c["name"], "ok": ok, "optional": c.get("optional", False), "detail": detail})
    level_hits = [lv for lv in case.get("expect_level", []) if lv.lower() in facts["final"].lower()]
    report = {
        "case": case_dir.name,
        "skill_invoked": facts["skill_invoked"],
        "level_ok": None if not case.get("expect_level") else bool(level_hits),
        "required_passed": sum(r["ok"] for r in results if not r["optional"]),
        "required_total": sum(1 for r in results if not r["optional"]),
        "checks": results,
        "cost_usd": facts["cost_usd"],
        "turns": facts["turns"],
        "final": facts["final"],
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
