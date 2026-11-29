#!/usr/bin/env python3
"""eval 채점기. 명세 하나를 세 축으로 채점한다. stdlib only.

    python3 grade_spec.py <spec.md> [--rubric rubric.json]

1. 구현 용어: lint_spec 에러가 0이고, 픽스처 코드의 식별자가 명세에 한 글자도 없다
2. 관측 가능한 동작만: rubric의 must_not_include 용어가 없다
3. 빠진 동작 없음: rubric의 must_cover 항목마다 키워드 묶음이 모두 하나 이상 명세에 있다
키워드 채점은 거친 근사다. 통과해도 의미가 맞다는 보장은 없어서 결과 기록에 사람이 읽은 판정을 따로 적는다.
"""
from __future__ import annotations

import argparse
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
    """픽스처 .py에서 def/class 이름과 모듈 수준 이름, 문자열 키를 뽑는다."""
    ids: set[str] = set()
    for py in fixture.rglob("*.py"):
        src = py.read_text(encoding="utf-8")
        ids.update(re.findall(r"^\s*(?:def|class)\s+([A-Za-z_]\w*)", src, re.M))
        ids.update(re.findall(r"^([A-Za-z_]\w*)\s*=", src, re.M))
    return {i.lstrip("_") for i in ids if len(i.lstrip("_")) >= 4}


def grade(spec_path: Path, rubric_path: Path) -> dict:
    lint = _load_lint()
    rubric = json.loads(rubric_path.read_text(encoding="utf-8"))
    text = spec_path.read_text(encoding="utf-8")
    fixture = (rubric_path.parent / rubric["fixture"]).resolve()

    lint_errors = [f for f in lint.lint_file(spec_path) if f.level == "ERROR"]
    leaked = sorted(i for i in fixture_identifiers(fixture) if i.lower() in text.lower())
    forbidden = [
        r["name"] for r in rubric["must_not_include"]
        if any(w.lower() in text.lower() for w in r["any_of"])
    ]
    missing = [
        r["name"] for r in rubric["must_cover"]
        if not all(any(w in text for w in group) for group in r["all_of"])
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
