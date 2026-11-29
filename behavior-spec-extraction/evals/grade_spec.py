#!/usr/bin/env python3
"""eval 채점기. 기계적으로 정확히 판정되는 두 가지만 본다. stdlib only.

    python3 grade_spec.py <spec.md> [--rubric rubric.json]

1. 구현 용어: lint_spec 에러가 0이다
2. 코드 식별자 누출: 픽스처 코드의 함수·클래스·변수·소문자 사전 키 이름이 명세에 없다

"관측 가능한 동작만 남았는가"와 "빠진 동작이 없는가"는 키워드로 판정하지 않는다(표현이 달라지면 오판한다).
rubric.json의 체크리스트를 사람이나 새 컨텍스트 에이전트가 읽고 판정한다 (cases.md E1).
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
    ids |= {i.lstrip("_") for i in ids}  # 밑줄 붙은 꼴과 뗀 꼴을 둘 다 찾는다
    return {i for i in ids if len(i) >= 4}  # 3자 이하("key" 등)는 일반 영어와 겹쳐 뺀다


def _mentions(text: str, ident: str) -> bool:
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(ident) + r"(?![A-Za-z0-9_])", text, re.I) is not None


def grade(spec_path: Path, rubric_path: Path) -> dict:
    lint = _load_lint()
    rubric = json.loads(rubric_path.read_text(encoding="utf-8"))
    text = spec_path.read_text(encoding="utf-8")
    fixture = (rubric_path.parent / rubric["fixture"]).resolve()

    lint_errors = [f for f in lint.lint_file(spec_path) if f.level == "ERROR"]
    leaked = sorted(i for i in fixture_identifiers(fixture) if _mentions(text, i))
    return {
        "lint_errors": [f"L{f.line} {f.message}" for f in lint_errors],
        "leaked_identifiers": leaked,
        "pass": not (lint_errors or leaked),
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
