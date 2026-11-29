#!/usr/bin/env python3
"""into 구조 검사. 표준 라이브러리 unittest, 네트워크 없음, 임시 폴더만 쓴다.   python3 -I tests/run_tests.py

into에는 실행 스크립트가 없다. 그래서 스킬 파일 자체의 기계적으로 정해지는 약속만 본다:
frontmatter, 링크, 표 모양(단계·칸), 대본 표의 시간 이음새. 설명이 맞는지, 트리거가 켜지는지 같은
의미 판정은 evals/cases.md 에서 사람(또는 새 에이전트)이 본다.
"""
from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGES = ["간단히", "자세히", "아주 자세히"]
STAGE_HEADER = ["단계", "칸", "채울 것"]
SCRIPT_HEADER = ["칸", "시간", "화면", "말"]
DESC_MAX = 1024
SHORTS_MAX = 60            # SKILL.md: "60초 안쪽 세로 영상"
LONGFORM_RANGE = (8 * 60, 15 * 60)   # SKILL.md: "8~15분 가로 영상"
SHORTS_MATERIALS = {"PR", "저장소", "논문", "개념", "커리큘럼", "그 밖"}
SKILL_HEADINGS = ["## 언제 쓰나", "## 포맷", "## 결과 모양", "## 순서", "## 쓰는 법", "## 근거와 하지 말 것"]
TIME = re.compile(r"^(\d+):([0-5]\d)–(\d+):([0-5]\d)$")
LINK = re.compile(r"\]\(((?:formats|outputs)/[\w-]+\.md)\)")


# ── 해석 ────────────────────────────────────────────────────────────────

def frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    return {k: v.strip() for k, v in re.findall(r"^(\w+):\s*(.*)$", m.group(1), re.M)}


def table(text: str, header: list[str]) -> list[list[str]] | None:
    """header 와 정확히 같은 머리글의 표 본문 행(셀 목록). 없으면 None."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if split(line) == header:
            sep = split(lines[i + 1]) if i + 1 < len(lines) else []
            if len(sep) != len(header) or not all(re.fullmatch(r":?-{3,}:?", c) for c in sep):
                return None        # 구분선이 없거나 열 수가 다르면 표로 보지 않는다
            rows = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                rows.append(split(row))
            return rows
    return None


def split(line: str) -> list[str]:
    if not (line.startswith("|") and line.rstrip().endswith("|")):
        return []
    return [c.strip() for c in line.strip()[1:-1].split("|")]


def seconds(t: str) -> int:
    m, s = t.split(":")
    return int(m) * 60 + int(s)


# ── 검사 (오류 문자열 목록을 돌려준다) ──────────────────────────────────

def check_description(desc: str) -> list[str]:
    if not desc:
        return ["description 이 비었다"]
    if len(desc) > DESC_MAX:
        return [f"description {len(desc)}자 > {DESC_MAX}"]
    return []


def check_stage_table(name: str, text: str) -> list[str]:
    rows = table(text, STAGE_HEADER)
    if rows is None:
        return [f"{name}: '| 단계 | 칸 | 채울 것 |' 표가 없다"]
    errs, seen = [], []
    for r in rows:
        if len(r) != 3 or not r[1] or not r[2]:
            errs.append(f"{name}: 칸이나 채울 것이 빈 행 {r}")
            continue
        if r[0]:
            seen.append(r[0])
    if seen != STAGES:
        errs.append(f"{name}: 단계가 {STAGES} 순서가 아니다: {seen}")
    elif rows[0][0] != STAGES[0]:
        errs.append(f"{name}: 첫 행이 간단히가 아니다")
    return errs


def check_script_table(name: str, text: str, lo: int, hi: int) -> list[str]:
    rows = table(text, SCRIPT_HEADER)
    if rows is None:
        return [f"{name}: '| 칸 | 시간 | 화면 | 말 |' 표가 없다"]
    errs, prev_end = [], 0
    for r in rows:
        m = TIME.match(r[1]) if len(r) == 4 else None
        if not m:
            errs.append(f"{name}: 시간 모양이 틀린 행 {r[:2]}")
            return errs
        start, end = seconds(f"{m[1]}:{m[2]}"), seconds(f"{m[3]}:{m[4]}")
        if start != prev_end:
            errs.append(f"{name}: '{r[0]}' 시작 {start}초가 앞 칸 끝 {prev_end}초와 이어지지 않는다")
        if end <= start:
            errs.append(f"{name}: '{r[0]}' 끝이 시작보다 늦지 않다")
        if not r[2] or not r[3]:
            errs.append(f"{name}: '{r[0]}' 화면이나 말이 비었다")
        prev_end = end
    if not (lo <= prev_end <= hi):
        errs.append(f"{name}: 전체 {prev_end}초가 {lo}~{hi}초 밖이다")
    return errs


def check_skill(root: Path) -> list[str]:
    errs: list[str] = []
    skill = (root / "SKILL.md").read_text(encoding="utf-8")
    fm = frontmatter(skill)
    if fm.get("name") != root.name:
        errs.append(f"name {fm.get('name')!r} != 폴더 {root.name!r}")
    errs += check_description(fm.get("description", ""))
    for h in SKILL_HEADINGS:
        if h not in skill:
            errs.append(f"SKILL.md 에 '{h}' 절이 없다")

    files = {f"{d}/{p.name}" for d in ("formats", "outputs") for p in (root / d).glob("*.md")}
    linked = LINK.findall(skill)
    for l in linked:
        if not (root / l).is_file():
            errs.append(f"SKILL.md 링크가 깨졌다: {l}")
    if len(linked) != len(set(linked)):
        errs.append("SKILL.md 가 같은 파일을 두 번 이상 링크한다")
    for f in sorted(files - set(linked)):
        errs.append(f"SKILL.md 표에 없는 파일: {f}")

    formats = {}
    for f in sorted(files):
        text = (root / f).read_text(encoding="utf-8")
        first = text.splitlines()[0] if text else ""
        if not first.startswith("# "):
            errs.append(f"{f}: 첫 줄이 '# 제목'이 아니다")
        errs += check_stage_table(f, text) if not f.endswith(("shorts.md", "longform.md")) else []
        if "- 참고한 구조:" not in text:
            errs.append(f"{f}: '- 참고한 구조:' 줄이 없다")
        if f.startswith("formats/"):
            formats[f] = first
            for key in ("- 그림:", "- 실수:"):
                if key not in text:
                    errs.append(f"{f}: '{key}' 줄이 없다")

    if "outputs/shorts.md" in files:
        t = (root / "outputs/shorts.md").read_text(encoding="utf-8")
        errs += check_script_table("outputs/shorts.md", t, 1, SHORTS_MAX)
        rows = table(t, ["자료", "훅과 답", "예 하나", "버리는 칸"]) or []
        if not rows:
            errs.append("outputs/shorts.md: 자료별 표가 없다")
        for r in rows:
            if len(r) != 4 or not all(r):
                errs.append(f"outputs/shorts.md: 자료별 표 행이 4칸이 아니거나 빈칸이 있다 {r}")
            elif r[0] not in SHORTS_MATERIALS:
                errs.append(f"outputs/shorts.md: 알 수 없는 자료 '{r[0]}'")
            elif not any(r[0] in title for title in formats.values()):
                errs.append(f"outputs/shorts.md: 자료 '{r[0]}' 이 어느 포맷 제목에도 없다")
    if "outputs/longform.md" in files:
        t = (root / "outputs/longform.md").read_text(encoding="utf-8")
        errs += check_script_table("outputs/longform.md", t, *LONGFORM_RANGE)

    readme = (root / "README.md").read_text(encoding="utf-8")
    for f in sorted(files):
        if f"]({f})" not in readme:
            errs.append(f"README.md 가 {f} 를 링크하지 않는다")
    return errs


# ── 테스트 ──────────────────────────────────────────────────────────────

class RealSkill(unittest.TestCase):
    def test_skill_has_no_errors(self):
        self.assertEqual(check_skill(ROOT), [])

    def test_twelve_formats_and_three_outputs(self):
        self.assertEqual(len(list((ROOT / "formats").glob("*.md"))), 12)
        self.assertEqual(len(list((ROOT / "outputs").glob("*.md"))), 3)

    def test_length_limits_match_skill_md(self):
        """SKILL.md 가 말한 길이("60초 안쪽", "8~15분")와 검사 상수가 같다."""
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"{SHORTS_MAX}초 안쪽 세로 영상", skill)
        lo, hi = LONGFORM_RANGE
        self.assertEqual((SHORTS_MAX, lo, hi), (60, 480, 900))
        self.assertIn(f"{lo // 60}~{hi // 60}분 가로 영상", skill)

    def test_readme_count_word_matches(self):
        self.assertIn("## 포맷 열두 가지", (ROOT / "README.md").read_text(encoding="utf-8"))


class Description(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual(check_description("가" * DESC_MAX), [])
        self.assertTrue(check_description("가" * (DESC_MAX + 1)))
        self.assertTrue(check_description(""))


STAGE_OK = """# x

| 단계 | 칸 | 채울 것 |
|---|---|---|
| 간단히 | a | b |
| | c | d |
| 자세히 | e | f |
| 아주 자세히 | g | h |
"""


class StageTable(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(check_stage_table("x", STAGE_OK), [])

    def test_missing_stage(self):
        self.assertTrue(check_stage_table("x", STAGE_OK.replace("| 아주 자세히 | g | h |\n", "")))

    def test_wrong_order(self):
        t = STAGE_OK.replace("| 자세히 | e | f |", "| 아주 자세히 | e | f |").replace("| 아주 자세히 | g | h |", "| 자세히 | g | h |")
        self.assertTrue(check_stage_table("x", t))

    def test_first_row_must_have_stage(self):
        t = STAGE_OK.replace("| 간단히 | a | b |", "| | a | b |\n| 간단히 | a2 | b2 |")
        self.assertTrue(any("첫 행" in e for e in check_stage_table("x", t)))

    def test_empty_cell(self):
        self.assertTrue(check_stage_table("x", STAGE_OK.replace("| c | d |", "| c |  |")))

    def test_missing_table(self):
        self.assertTrue(check_stage_table("x", "# x\n"))

    def test_header_must_match(self):
        self.assertTrue(check_stage_table("x", STAGE_OK.replace("채울 것", "내용")))


def script(rows: list[tuple[str, str]]) -> str:
    out = "| 칸 | 시간 | 화면 | 말 |\n|---|---|---|---|\n"
    return out + "".join(f"| {n} | {t} | 화면 | 말 |\n" for n, t in rows)


class ScriptTable(unittest.TestCase):
    """경계 바로 안/밖 쌍."""

    def test_contiguous_ok(self):
        t = script([("a", "0:00–0:04"), ("b", "0:04–0:10")])
        self.assertEqual(check_script_table("s", t, 1, 60), [])

    def test_gap_one_second_fails(self):
        t = script([("a", "0:00–0:04"), ("b", "0:05–0:10")])
        self.assertTrue(check_script_table("s", t, 1, 60))

    def test_overlap_one_second_fails(self):
        t = script([("a", "0:00–0:04"), ("b", "0:03–0:10")])
        self.assertTrue(check_script_table("s", t, 1, 60))

    def test_must_start_at_zero(self):
        t = script([("a", "0:01–0:10")])
        self.assertTrue(check_script_table("s", t, 1, 60))

    def test_start_seconds_below_60(self):
        self.assertTrue(check_script_table("s", script([("a", "0:00–1:00"), ("b", "0:60–1:10")]), 1, 80))

    def test_end_must_be_after_start(self):
        self.assertTrue(check_script_table("s", script([("a", "0:00–0:00")]), 0, 60))

    def test_total_upper_bound(self):
        self.assertEqual(check_script_table("s", script([("a", "0:00–1:00")]), 1, 60), [])
        self.assertTrue(check_script_table("s", script([("a", "0:00–1:01")]), 1, 60))

    def test_total_lower_bound(self):
        self.assertEqual(check_script_table("s", script([("a", "0:00–8:00")]), 480, 900), [])
        self.assertTrue(check_script_table("s", script([("a", "0:00–7:59")]), 480, 900))

    def test_total_upper_bound_longform(self):
        self.assertEqual(check_script_table("s", script([("a", "0:00–15:00")]), 480, 900), [])
        self.assertTrue(check_script_table("s", script([("a", "0:00–15:01")]), 480, 900))

    def test_minutes_carry(self):
        t = script([("a", "0:00–0:59"), ("b", "0:59–1:15")])
        self.assertEqual(check_script_table("s", t, 1, 90), [])

    def test_bad_time_shape(self):
        self.assertTrue(check_script_table("s", script([("a", "0:00-0:10")]), 1, 60))   # 하이픈
        self.assertTrue(check_script_table("s", script([("a", "0:00–0:70")]), 1, 80))   # 70초

    def test_empty_screen_or_speech(self):
        t = "| 칸 | 시간 | 화면 | 말 |\n|---|---|---|---|\n| a | 0:00–0:10 |  | 말 |\n"
        self.assertTrue(check_script_table("s", t, 1, 60))

    def test_missing_table(self):
        self.assertTrue(check_script_table("s", "# x\n", 1, 60))


class TableSeparator(unittest.TestCase):
    def test_separator_forms(self):
        h = "| 가 | 나 |\n"
        self.assertEqual(table(h + "|---|---|\n| a | b |\n", ["가", "나"]), [["a", "b"]])
        self.assertEqual(table(h + "| :--- | ---: |\n| a | b |\n", ["가", "나"]), [["a", "b"]])
        self.assertIsNone(table(h + "\n| a | b |\n", ["가", "나"]))
        self.assertIsNone(table(h + "|---|\n| a | b |\n", ["가", "나"]))
        self.assertIsNone(table(h + "|--|--|\n| a | b |\n", ["가", "나"]))
        self.assertIsNone(table(h, ["가", "나"]))


class Frontmatter(unittest.TestCase):
    def test_parse(self):
        fm = frontmatter("---\nname: into\ndescription: 가나다 - 'a: b'\n---\n# t\n")
        self.assertEqual(fm, {"name": "into", "description": "가나다 - 'a: b'"})

    def test_none(self):
        self.assertEqual(frontmatter("# t\n"), {})


class WholeSkillMutationsInTemp(unittest.TestCase):
    """실제 폴더 복사본을 하나씩 망가뜨려 check_skill 이 잡는지 본다."""

    def broken(self, rel: str, old: str, new: str) -> list[str]:
        import shutil
        with tempfile.TemporaryDirectory() as t:
            dst = Path(t) / "into"
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns("tests", "evals", "__pycache__"))
            p = dst / rel
            s = p.read_text(encoding="utf-8")
            self.assertEqual(s.count(old), 1, f"{rel}: 바꿀 글이 한 번이 아니다")
            p.write_text(s.replace(old, new), encoding="utf-8")
            return check_skill(dst)

    def test_unlisted_format_file(self):
        import shutil
        with tempfile.TemporaryDirectory() as t:
            dst = Path(t) / "into"
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns("tests", "evals", "__pycache__"))
            (dst / "formats" / "extra.md").write_text((dst / "formats" / "pr.md").read_text(encoding="utf-8"), encoding="utf-8")
            self.assertTrue(any("표에 없는" in e and "extra.md" in e for e in check_skill(dst)))

    def test_broken_link(self):
        errs = self.broken("SKILL.md", "(formats/pr.md)", "(formats/prr.md)")
        self.assertTrue(any("깨졌다" in e for e in errs))
        self.assertTrue(any("표에 없는" in e for e in errs))   # 그 자리에 있던 pr.md 가 고아가 된다

    def test_first_line_must_be_title(self):
        self.assertTrue(any("제목" in e for e in self.broken("formats/pr.md", "# PR\n", "PR\n")))

    # 길이 경계: 실제 대본 표의 마지막 칸 끝을 옮겨 본다 (안/밖 쌍)
    def test_shorts_exactly_one_minute_ok(self):
        self.assertEqual(self.broken("outputs/shorts.md", "| 0:50–0:55 |", "| 0:50–1:00 |"), [])

    def test_duplicate_link(self):
        self.assertTrue(any("두 번" in e for e in self.broken("SKILL.md", "(formats/pr.md)", "(formats/paper.md)")))

    def test_name_mismatch(self):
        self.assertTrue(self.broken("SKILL.md", "name: into\n", "name: intoo\n"))

    def test_missing_section(self):
        self.assertTrue(self.broken("SKILL.md", "## 순서", "## 절차"))

    def test_shorts_gap(self):
        self.assertTrue(self.broken("outputs/shorts.md", "| 0:04–0:10 |", "| 0:05–0:10 |"))

    def test_shorts_over_a_minute(self):
        self.assertTrue(self.broken("outputs/shorts.md", "| 0:50–0:55 |", "| 0:50–1:01 |"))

    def test_longform_end(self):
        self.assertTrue(self.broken("outputs/longform.md", "| 9:45–10:00 |", "| 9:45–15:01 |"))

    def test_format_loses_stage(self):
        self.assertTrue(self.broken("formats/pr.md", "| 아주 자세히 | 파일별 변경 |", "| | 파일별 변경 |"))

    def test_format_loses_sources_line(self):
        self.assertTrue(self.broken("formats/pr.md", "- 참고한 구조:", "- 출처:"))

    def test_format_loses_mistakes_line(self):
        self.assertTrue(self.broken("formats/paper.md", "- 실수:", "- 주의:"))

    def test_shorts_material_not_a_format(self):
        self.assertTrue(self.broken("outputs/shorts.md", "| 논문 | 핵심 결과 하나 |", "| 특허 | 핵심 결과 하나 |"))

    def test_table_separator_blank(self):
        self.assertTrue(self.broken("formats/pr.md", "|---|---|---|\n", "\n"))

    def test_table_separator_wrong_columns(self):
        self.assertTrue(self.broken("formats/pr.md", "|---|---|---|\n", "|---|---|\n"))

    def test_shorts_table_row_truncated(self):
        errs = self.broken("outputs/shorts.md", "| 논문 | 핵심 결과 하나 | 방법(참가자 하나) | 배경. `한계`는 **버리지 않고** 조건으로 |", "| 논문 |")
        self.assertTrue(any("4칸" in e for e in errs))

    def test_shorts_table_empty_name(self):
        errs = self.broken("outputs/shorts.md", "| 논문 | 핵심 결과 하나 |", "|  | 핵심 결과 하나 |")
        self.assertTrue(any("4칸" in e for e in errs))

    def test_shorts_table_unknown_name(self):
        errs = self.broken("outputs/shorts.md", "| 논문 | 핵심 결과 하나 |", "| 논 | 핵심 결과 하나 |")
        self.assertTrue(any("알 수 없는" in e for e in errs))

    def test_shorts_material_without_matching_format_title(self):
        errs = self.broken("formats/curriculum.md", "# 도메인 전문가 커리큘럼", "# 도메인 전문가 과정")
        self.assertTrue(any("어느 포맷 제목에도 없다" in e for e in errs))

    def test_readme_drops_link(self):
        self.assertTrue(self.broken("README.md", "[퀴즈](outputs/quiz.md)", "퀴즈"))


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    unittest.main(verbosity=1)
