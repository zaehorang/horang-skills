#!/usr/bin/env python3
"""브랜치 점검 자료를 모은다: 이 브랜치가 시작된 뒤 이 저장소에서 사용자가 보낸 메시지와, base...HEAD diff.

usage: collect_context.py [--base REF] [--out DIR]

판단은 하지 않는다. 어느 메시지가 교정인지는 에이전트가 고른다.
대화 기록은 하네스마다 형식이 다르다 — 지금 읽는 것:
  Claude Code  ~/.claude/projects/<경로 slug>/*.jsonl   type=user, 도구 결과·메타 제외
  Codex        ~/.codex/sessions/**/*.jsonl              session_meta.cwd로 저장소를 고르고 UserMessage를 읽는다
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

MAX_CHARS = 2000


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True).stdout.strip()


def default_base():
    head = git("symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")
    for ref in [head, "origin/main", "main", "origin/master", "master"]:
        if ref and git("rev-parse", "-q", "--verify", ref):
            return ref
    return ""


def worktree_paths():
    out = git("worktree", "list", "--porcelain")
    return [Path(line[len("worktree "):]).resolve() for line in out.splitlines() if line.startswith("worktree ")]


def parse_time(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def inside(path, roots):
    try:
        p = Path(path).resolve()
    except (TypeError, OSError):
        return False
    return any(p == r or r in p.parents for r in roots)


def claude_messages(roots, since):
    for root in roots:
        slug = str(root).replace("/", "-").replace(".", "-")
        folder = Path.home() / ".claude/projects" / slug
        for f in sorted(folder.glob("*.jsonl")):
            if datetime.fromtimestamp(f.stat().st_mtime, timezone.utc) < since:
                continue
            for line in f.open(errors="replace"):
                try:
                    d = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain"):
                    continue
                content = d.get("message", {}).get("content")
                if isinstance(content, list):
                    if any(b.get("type") == "tool_result" for b in content):
                        continue
                    content = "\n".join(b.get("text", "") for b in content if b.get("type") == "text")
                when = parse_time(d.get("timestamp"))
                if not content or content.startswith(("<", "[Request interrupted")) or not when or when < since:
                    continue
                yield "claude", f.stem, when, content


def codex_messages(roots, since):
    folder = Path.home() / ".codex/sessions"
    for f in sorted(folder.glob("**/*.jsonl")):
        if datetime.fromtimestamp(f.stat().st_mtime, timezone.utc) < since:
            continue
        lines = f.open(errors="replace")
        try:
            meta = json.loads(next(lines)).get("payload", {})
        except (StopIteration, json.JSONDecodeError):
            continue
        if not inside(meta.get("cwd"), roots):
            continue
        for line in lines:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            p = d.get("payload", {})
            text = None
            if d.get("type") == "event_msg" and p.get("type") == "item_completed" and p.get("item", {}).get("type") == "UserMessage":
                text = "\n".join(b.get("text", "") for b in p["item"].get("content", []))
            elif d.get("type") == "event_msg" and p.get("type") == "user_message":
                text = p.get("message")
            when = parse_time(d.get("timestamp"))
            if text and when and when >= since:
                yield "codex", meta.get("id", f.stem), when, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=None, help="비교 기준 (기본: origin/HEAD → main → master)")
    ap.add_argument("--out", default=None, help="자료를 쓸 폴더 (기본: <git-dir>/enforce/context/<HEAD>)")
    a = ap.parse_args()

    top = git("rev-parse", "--show-toplevel")
    if not top:
        sys.exit("git 저장소 안에서 실행한다")
    base = a.base or default_base()
    head = git("rev-parse", "HEAD")
    fork = git("merge-base", base, "HEAD") if base else ""
    since_raw = git("log", "-1", "--format=%cI", fork) if fork else ""
    since = parse_time(since_raw) or datetime.fromtimestamp(0, timezone.utc)

    out = Path(a.out) if a.out else Path(git("rev-parse", "--absolute-git-dir")) / "enforce/context" / head[:12]
    out.mkdir(parents=True, exist_ok=True)

    roots = worktree_paths() or [Path(top).resolve()]
    rows = sorted([*claude_messages(roots, since), *codex_messages(roots, since)], key=lambda r: r[2])
    lines = [f"# 사용자 메시지 — {since.isoformat()} 이후, {len(rows)}개", ""]
    for harness, session, when, text in rows:
        body = text if len(text) <= MAX_CHARS else text[:MAX_CHARS] + " …(잘림)"
        lines += [f"## {when.astimezone().strftime('%Y-%m-%d %H:%M')} · {harness} · {session[:8]}", "", body, ""]
    (out / "messages.md").write_text("\n".join(lines))

    diff = git("diff", f"{fork}...HEAD") if fork else ""
    (out / "diff.patch").write_text(diff + "\n" if diff else "")
    stat = git("diff", "--stat", f"{fork}...HEAD") if fork else "(기준 브랜치를 찾지 못해 diff 없음)"

    print(f"base: {base or '-'} ({fork[:12] or '-'})  since: {since.isoformat()}")
    print(f"messages: {out / 'messages.md'} ({len(rows)}개)")
    print(f"diff: {out / 'diff.patch'}")
    print(stat)


if __name__ == "__main__":
    main()
