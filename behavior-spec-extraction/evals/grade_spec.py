#!/usr/bin/env python3
"""eval 채점기. 명세 하나를 세 축으로 채점한다. stdlib only.

    python3 grade_spec.py <spec.md> [--rubric rubric.json]

1. 구현 용어: lint_spec 에러가 0이고, 픽스처 코드의 식별자가 명세에 한 글자도 없다
2. 관측 가능한 동작만: rubric의 must_not_include 용어가 없다
3. 빠진 동작 없음: rubric의 must_cover 항목마다 "한 줄 안에서" 키워드 묶음이 모두 맞는다 ("re:" 접두사는 정규식)
키워드 채점은 거친 근사다. 통과해도 의미가 맞다는 보장은 없어서 결과 기록에 사람이 읽은 판정을 따로 적는다.
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LINT = HERE.parent / "scripts" / "lint_spec.py"


def _load_lint():
    spec = importlib.util.spec_from_file_location("lint_spec", LINT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["lint_spec"] = mod
    spec.loader.exec_module(mod)
    return mod


def fixture_identifiers(fixture: Path) -> set[str]:
    """픽스처 .py의 이름을 모두 모은다: 함수·클래스·매개변수·대입 대상 이름과,
    소문자 식별자 꼴의 문자열 키(사전 키). 대문자 문자열(쿠폰 코드처럼 사용자가 치는 값)은 뺀다."""
    ids: set[str] = set()
    for py in fixture.rglob("*.py"):
        for node in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                ids.add(node.name)
            elif isinstance(node, ast.arg):
                ids.add(node.arg)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                ids.add(node.id)
            elif isinstance(node, ast.Dict):
                ids.update(
                    k.value for k in node.keys
                    if isinstance(k, ast.Constant) and isinstance(k.value, str)
                    and re.fullmatch(r"[a-z_][a-z0-9_]*", k.value)
                )
    ids = {i.lstrip("_") for i in ids}
    return {i for i in ids if len(i) >= 4}  # 3자 이하("key" 등)는 일반 영어와 겹쳐 뺀다


def _mentions(text: str, ident: str) -> bool:
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(ident) + r"(?![A-Za-z0-9_])", text, re.I) is not None


def _kw_hit(line: str, kw: str) -> bool:
    if kw.startswith("re:"):
        return re.search(kw[3:], line) is not None
    return kw in line


def covers(text: str, all_of: list[list[str]]) -> bool:
    """한 줄 안에서 모든 묶음이 하나 이상 맞아야 그 동작을 적은 것으로 본다.
    줄 단위로 보는 이유: 다른 동작을 적은 문장의 단어에 우연히 맞아 통과하는 것을 막는다."""
    return any(
        all(any(_kw_hit(line, kw) for kw in group) for group in all_of)
        for line in text.splitlines()
    )


def grade(spec_path: Path, rubric_path: Path) -> dict:
    lint = _load_lint()
    rubric = json.loads(rubric_path.read_text(encoding="utf-8"))
    text = spec_path.read_text(encoding="utf-8")
    fixture = (rubric_path.parent / rubric["fixture"]).resolve()

    lint_errors = [f for f in lint.lint_file(spec_path) if f.level == "ERROR"]
    leaked = sorted(i for i in fixture_identifiers(fixture) if _mentions(text, i))
    forbidden = [
        r["name"] for r in rubric["must_not_include"]
        if any(w.lower() in text.lower() for w in r["any_of"])
    ]
    missing = [
        r["name"] for r in rubric["must_cover"]
        if not covers(text, r["all_of"])
    ]
    return {
        "lint_errors": [f"L{f.line} {f.message}" for f in lint_errors],
        "leaked_identifiers": leaked,
        "forbidden_present": forbidden,
        "missing_behaviors": missing,
        "covered": len(rubric["must_cover"]) - len(missing),
        "total": len(rubric["must_cover"]),
        "pass": not (lint_errors or leaked or forbidden or missing),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--rubric", default=str(HERE / "rubric.json"))
    args = ap.parse_args()
    r = grade(Path(args.spec), Path(args.rubric))
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if r["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
