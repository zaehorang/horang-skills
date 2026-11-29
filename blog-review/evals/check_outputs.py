#!/usr/bin/env python3
"""리뷰가 끝난 뒤 노트 · 개념 사전 · raw JSONL 세 가지가 남았는지 구조만 본다.

내용이 맞는지(교정이 정확한지, 개념을 제대로 뺐는지)는 보지 않는다 — cases.md 체크리스트로 사람이 판정한다.

usage: python3 -I evals/check_outputs.py <프로젝트 폴더> <review-id>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def check(project: Path, review_id: str) -> list[str]:
    errors: list[str] = []
    note = project / "reviews" / f"{review_id}.md"
    raw = project / "raw" / f"{review_id}.jsonl"
    concepts = project / "concepts"

    if not note.is_file():
        errors.append(f"note missing: {note}")
    else:
        text = note.read_text(encoding="utf-8")
        m = re.match(r"\A---\s*\n(.*?)\n---", text, re.DOTALL)
        found = re.findall(r"(?m)^raw:\s*([^\s#]+)", m.group(1)) if m else []
        if found != [f"../raw/{review_id}.jsonl"]:
            errors.append(f"note frontmatter raw must be ../raw/{review_id}.jsonl, got {found}")

    if not raw.is_file():
        errors.append(f"raw missing: {raw}")
    else:
        lines = raw.read_text(encoding="utf-8").splitlines()
        if not lines:
            errors.append("raw is empty")
        for i, line in enumerate(lines, start=1):
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                errors.append(f"raw line {i} is not JSON")
                continue
            if rec.get("schema_version") != 1:
                errors.append(f"raw line {i}: schema_version must be 1")
            if rec.get("review_id") != review_id:
                errors.append(f"raw line {i}: review_id mismatch")
            if rec.get("sequence") != i:
                errors.append(f"raw line {i}: sequence must be {i}")
            kinds = rec.get("kinds")
            if not isinstance(kinds, list) or not kinds:
                errors.append(f"raw line {i}: kinds must be a non-empty array")
            if not isinstance(rec.get("text"), str) or not rec["text"].strip():
                errors.append(f"raw line {i}: text must be a non-empty string")
            if not isinstance(rec.get("redacted"), bool):
                errors.append(f"raw line {i}: redacted must be true or false")

    files = sorted(p for p in concepts.glob("*.md") if p.name != "README.md") if concepts.is_dir() else []
    if not files:
        errors.append("concepts: no concept file")
    index = concepts / "README.md"
    if not index.is_file():
        errors.append("concepts/README.md missing")
    else:
        # 링크 대상 경로가 정확히 그 파일이어야 한다 (#fragment·"title"은 떼고 비교, 부분 문자열·다른 파일은 불가)
        targets = {t.strip().removeprefix("./") for t in re.findall(r"\]\(\s*<?([^)\s>#]+)[^)]*\)", index.read_text(encoding="utf-8"))}
        for p in files:
            if p.name not in targets:
                errors.append(f"concepts/README.md does not list {p.name}")
    return errors


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    errors = check(Path(sys.argv[1]), sys.argv[2])
    for e in errors:
        print(f"FAIL: {e}")
    if not errors:
        print("ok: note, raw, concepts all present")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
