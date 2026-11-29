#!/usr/bin/env python3
"""이 repo의 글 규칙 중 기계로 판정할 수 있는 것을 검사한다. 규칙과 그 이유는 AGENTS.md의 강제 규칙 표.

usage: python3 scripts/check_skills.py [repo_root]
"""
import re
import sys
from pathlib import Path

VENDORS = re.compile(r"\b(Claude Code|Codex|Cursor|Gemini CLI)\b", re.I)
# docs/principles.md: 특정 도구를 제어하는 것 자체가 목적인 스킬은 예외
VENDOR_EXCEPTIONS = {"herdr-dispatch"}
SKILL_PATH = re.compile(r"`((?:references|scripts|assets|formats|outputs|examples)/[^`\s*<>]+)`")
MD_LINK = re.compile(r"\]\(([^)\s]+)\)")
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}, text
    fields = dict(re.findall(r"^(\w[\w-]*):\s*(.*)$", m.group(1), re.M))
    return fields, text[m.end():]


def check(root):
    errors = []
    skills = sorted(p.parent for p in root.glob("*/SKILL.md"))
    readme = (root / "README.md").read_text()

    for skill in skills:
        name = skill.name
        fields, body = frontmatter((skill / "SKILL.md").read_text())
        if fields.get("name") != name:
            errors.append(f"{name}/SKILL.md: frontmatter name이 '{fields.get('name')}'다. 폴더 이름 '{name}'과 같게 쓴다 (docs/structure.md)")
        if not fields.get("description"):
            errors.append(f"{name}/SKILL.md: description이 없다. 언제 쓰는지 trigger 문구를 적는다 (docs/structure.md)")
        if f"(./{name})" not in readme:
            errors.append(f"README.md: '{name}' 스킬이 목록에 없다. '어떤 때 쓰나' 표에 [`{name}`](./{name}) 행을 더한다")
        if name not in VENDOR_EXCEPTIONS:
            for m in VENDORS.finditer(body):
                errors.append(f"{name}/SKILL.md: 본문에 도구 이름 '{m.group(0)}'. 능력으로 쓰고 도구별 내용은 references/로 뺀다 (docs/principles.md)")
        for m in SKILL_PATH.finditer(body):
            if not (skill / m.group(1)).exists():
                errors.append(f"{name}/SKILL.md: `{m.group(1)}`가 없다. 파일을 만들거나 언급을 고친다")
        cases = skill / "evals/cases"
        if cases.is_dir():
            listed = (skill / "evals/README.md").read_text() if (skill / "evals/README.md").exists() else ""
            for case in sorted(p.name for p in cases.iterdir() if p.is_dir()):
                if f"`{case}`" not in listed:
                    errors.append(f"{name}/evals/README.md: 케이스 '{case}'가 케이스 표에 없다. 행을 더한다")

    for md in root.rglob("*.md"):
        rel = md.relative_to(root)
        if rel.parts[0].startswith(".") or "node_modules" in rel.parts or "evals" in rel.parts:
            continue
        for m in MD_LINK.finditer(CODE.sub("", md.read_text(errors="replace"))):
            target = m.group(1).split("#")[0]
            if not target or re.match(r"^[a-z]+:", target):
                continue
            if not (md.parent / target).exists():
                errors.append(f"{rel}: 링크 '{m.group(1)}'가 가리키는 파일이 없다")

    if (root / "CLAUDE.md").exists():
        errors.append("CLAUDE.md: 이 repo의 지시 파일은 AGENTS.md 하나다. 내용을 AGENTS.md로 옮기고 지운다")
    return errors


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent)
    errors = check(root)
    for e in errors:
        print(e)
    print(f"check_skills: {len(errors)}개 위반" if errors else "check_skills: 통과")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
