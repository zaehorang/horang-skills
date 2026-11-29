#!/usr/bin/env python3
"""표준 라이브러리 unittest. 네트워크 없음, 임시 폴더만 쓴다.   python3 -I tests/run_tests.py"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINT = ROOT / "scripts" / "lint_spec.py"
GRADE = ROOT / "evals" / "grade_spec.py"
EXAMPLE = ROOT / "references" / "example-spec.md"


def load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = mod
    sys.dont_write_bytecode = True
    spec.loader.exec_module(mod)
    return mod


lint = load(LINT)
grade_mod = load(GRADE)

CLEAN = """# 장바구니 쿠폰

## Goal
사용자가 쿠폰 코드를 입력하면 결제 금액에서 할인된 금액을 보여준다.

## Triggers
- 사용자가 쿠폰 입력란에 코드를 넣고 적용 버튼을 누른다

## Inputs
- 쿠폰 코드 — 사용자가 직접 입력한다

## Outputs
- 할인이 적용된 결제 금액이 보인다

## Edge cases
- 만료된 쿠폰이면 "만료된 쿠폰입니다" 안내가 보이고 금액은 그대로다

## Acceptance
- 30,000원짜리 장바구니에 5,000원 쿠폰을 적용하면 결제 금액이 25,000원으로 보인다
- 만료된 쿠폰을 적용하면 "만료된 쿠폰입니다" 안내가 보인다
"""


def replace_once(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def write(self, text: str, name: str = "spec.md") -> Path:
        p = self.dir / name
        p.write_text(text, encoding="utf-8")
        return p

    def findings(self, text: str):
        return lint.lint_file(self.write(text))

    def errors(self, text: str) -> list[str]:
        return [f.message for f in self.findings(text) if f.level == "ERROR"]

    def warns(self, text: str) -> list[str]:
        return [f.message for f in self.findings(text) if f.level == "WARN"]

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-I", str(LINT), *args], capture_output=True, text=True
        )


class CleanSpecs(Base):
    def test_example_spec_passes_without_findings(self):
        self.assertEqual(lint.lint_file(EXAMPLE), [])

    def test_clean_spec_has_no_findings(self):
        self.assertEqual(self.findings(CLEAN), [])

    def test_every_heading_alias_is_accepted(self):
        aliases = {"## Goal": ["goal", "목표"], "## Triggers": ["triggers", "trigger", "발동", "계기"],
                   "## Inputs": ["inputs", "input", "입력"], "## Outputs": ["outputs", "output", "출력", "결과"],
                   "## Edge cases": ["edge cases", "edge case", "edgecases", "예외", "경계"],
                   "## Acceptance": ["acceptance", "인수", "검증"]}
        for head, names in aliases.items():
            for name in names:
                with self.subTest(alias=name):
                    self.assertEqual(self.errors(CLEAN.replace(head, f"## {name}")), [])

    def test_english_headings_and_korean_aliases_both_accepted(self):
        ko = (CLEAN.replace("## Goal", "## 목표").replace("## Triggers", "## 발동")
              .replace("## Inputs", "## 입력").replace("## Outputs", "## 출력")
              .replace("## Edge cases", "## 예외").replace("## Acceptance", "## 인수 기준"))
        self.assertEqual(self.findings(ko), [])


class Ordering(Base):
    def test_findings_are_sorted_by_line_with_file_level_first(self):
        text = replace_once(CLEAN, "코드를 넣고", "코드를 apply_coupon 넣고").replace("## Goal", "## 기타")
        lines = [f.line for f in self.findings(text)]
        self.assertEqual(lines, sorted(lines))
        self.assertEqual(lines[0], 0)


class IdentifierLeakage(Base):
    def leak(self, token: str) -> list[str]:
        text = replace_once(CLEAN, "결제 금액이 보인다", f"결제 금액이 보인다. {token} 참고")
        return self.errors(text)

    def test_each_identifier_shape_is_an_error(self):
        for token in ["applyCoupon()", "cart.total", "CouponService", "cartTotal",
                      "apply_coupon", "MAX_DISCOUNT_AMOUNT"]:
            with self.subTest(token=token):
                self.assertTrue(any("식별자 누출" in e for e in self.leak(token)), token)

    def test_allowed_proper_nouns_pass(self):
        self.assertEqual(self.leak("GitHub"), [])
        self.assertEqual(self.leak("JavaScript"), [])

    def test_quoted_ui_text_and_urls_and_file_names_are_not_leaks(self):
        for token in ['"cart.total 합계"', "https://a.example.com/x_y", "`report.csv`", "`docs/spec_v2/a.md`"]:
            with self.subTest(token=token):
                self.assertEqual(self.leak(token), [])

    def test_url_with_identifier_in_query_is_not_a_leak(self):
        self.assertEqual(self.leak("https://example.com/?user_id=3"), [])

    def test_bare_path_is_not_a_leak(self):
        self.assertEqual(self.leak("src/main_view"), [])

    def test_inline_code_without_path_or_known_extension_is_still_checked(self):
        self.assertTrue(self.leak("`cart.total`"))

    def test_decimal_numbers_are_not_dotted_identifiers(self):
        self.assertEqual(self.leak("1.5"), [])

    def test_lint_ok_comment_skips_the_line(self):
        text = replace_once(CLEAN, "결제 금액이 보인다", "결제 금액이 보인다 apply_coupon <!-- lint-ok -->")
        self.assertEqual(self.errors(text), [])

    def test_lint_ok_does_not_leak_to_other_lines(self):
        text = replace_once(CLEAN, "결제 금액이 보인다", "결제 금액이 보인다 <!-- lint-ok -->")
        text = replace_once(text, "코드를 넣고", "코드를 apply_coupon 넣고")
        self.assertTrue(self.errors(text))

    def test_identifier_in_heading_is_ignored(self):
        self.assertEqual(self.errors(CLEAN.replace("# 장바구니 쿠폰", "# apply_coupon")), [])

    def test_leak_reports_correct_line_number(self):
        text = replace_once(CLEAN, "코드를 넣고", "코드를 apply_coupon 넣고")
        line = next(i for i, l in enumerate(text.splitlines(), 1) if "apply_coupon" in l)
        f = [f for f in self.findings(text) if "식별자" in f.message]
        self.assertEqual([x.line for x in f], [line])

    def test_same_token_twice_on_a_line_reported_once(self):
        text = replace_once(CLEAN, "결제 금액이 보인다", "결제 금액이 보인다 apply_coupon apply_coupon")
        self.assertEqual(len([e for e in self.errors(text) if "apply_coupon" in e]), 1)


class TermDictionary(Base):
    def with_term(self, term: str):
        return self.findings(replace_once(CLEAN, "결제 금액이 보인다", f"결제 금액이 보인다. {term} 처리"))

    def test_korean_and_english_error_terms_are_errors(self):
        for term in ["코루틴", "싱글턴", "리듀서", "폴링", "메서드", "콜백", "코드베이스", "singleton", "Callback", "ASYNC"]:
            with self.subTest(term=term):
                hits = [f for f in self.with_term(term) if f.level == "ERROR" and "구현 용어" in f.message]
                self.assertTrue(hits, term)

    def test_warn_terms_are_warnings_not_errors(self):
        for term in ["캐시", "비동기", "객체", "API", "트랜잭션"]:
            with self.subTest(term=term):
                fs = self.with_term(term)
                self.assertTrue([f for f in fs if f.level == "WARN"], term)
                self.assertFalse([f for f in fs if f.level == "ERROR"], term)

    def test_english_term_inside_a_longer_word_is_not_flagged(self):
        # "amount"에 "mount", "bookhook"에 "hook"이 들어 있어도 구현 용어가 아니다
        self.assertEqual(self.with_term("amount bookhook"), [])

    def test_english_term_attached_to_korean_is_flagged(self):
        # \b로는 한글이 단어 문자라 놓쳤던 경우
        for text in ["외부API를 호출한다", "화면을render한다", "서버polling이 돈다"]:
            with self.subTest(text=text):
                self.assertTrue(self.with_term(text), text)

    def test_english_term_as_word_prefix_is_still_flagged(self):
        hits = [f for f in self.with_term("rendering callbacks") if f.level == "ERROR"]
        self.assertEqual(len(hits), 2)

    def test_state_as_condition_phrase_is_exempt_but_bare_state_warns(self):
        ok = replace_once(CLEAN, "결제 금액이 보인다", "결제 금액이 보인다. 켜진 상태에서 눌러도 같다")
        self.assertEqual(self.findings(ok), [])
        bad = replace_once(CLEAN, "결제 금액이 보인다", "결제 금액이 보인다. 상태 관리")
        self.assertTrue(any("상태" in w for w in self.warns(bad)))

    def test_quoted_ui_text_is_exempt_from_term_check(self):
        text = replace_once(CLEAN, "결제 금액이 보인다", '결제 금액이 보인다. "콜백 실패" 안내')
        self.assertEqual(self.findings(text), [])


class CodeFences(Base):
    def test_code_block_is_an_error(self):
        text = replace_once(CLEAN, "## Inputs", "```\nx = 1\n```\n## Inputs")
        self.assertTrue(any("코드 블록" in e for e in self.errors(text)))

    def test_tilde_fence_is_also_an_error(self):
        text = replace_once(CLEAN, "## Inputs", "~~~\nx\n~~~\n## Inputs")
        self.assertTrue(any("코드 블록" in e for e in self.errors(text)))

    def test_unclosed_fence_is_an_error(self):
        self.assertTrue(any("닫히지 않은" in e for e in self.errors(CLEAN + "\n```\napply_coupon\n")))

    def test_fence_contents_are_not_double_reported(self):
        text = replace_once(CLEAN, "## Inputs", "```\napply_coupon()\n```\n## Inputs")
        self.assertFalse(any("식별자" in e for e in self.errors(text)))


class Sections(Base):
    def test_each_missing_required_section_is_an_error(self):
        for head, name in [("Goal", "Goal"), ("Triggers", "Triggers"), ("Inputs", "Inputs"),
                           ("Outputs", "Outputs"), ("Edge cases", "Edge cases"), ("Acceptance", "Acceptance")]:
            with self.subTest(section=name):
                text = CLEAN.replace(f"## {head}", "## 기타")
                self.assertTrue(any(f"필수 섹션 '{name}'이 없다" in e for e in self.errors(text)), name)

    def test_empty_section_is_an_error_and_none_is_valid(self):
        text = replace_once(CLEAN, "- 사용자가 쿠폰 입력란에 코드를 넣고 적용 버튼을 누른다", "")
        self.assertTrue(any("비어 있다" in e for e in self.errors(text)))
        ok = replace_once(CLEAN, "- 만료된 쿠폰이면 \"만료된 쿠폰입니다\" 안내가 보이고 금액은 그대로다", "없음")
        self.assertEqual(self.errors(ok), [])

    def test_goal_must_be_one_sentence(self):
        text = replace_once(CLEAN, "보여준다.", "보여준다. 그리고 영수증도 만든다.")
        self.assertTrue(any("Goal은 한 문장" in e for e in self.errors(text)))

    def test_goal_over_200_chars_warns(self):
        long_goal = "사용자가 " + "아주 " * 80 + "할인을 받는다"
        text = replace_once(CLEAN, "사용자가 쿠폰 코드를 입력하면 결제 금액에서 할인된 금액을 보여준다.", long_goal)
        self.assertTrue(any("Goal이 길다" in w for w in self.warns(text)))

    def test_goal_of_exactly_200_chars_does_not_warn(self):
        goal = "가" * 199 + "다"
        self.assertEqual(len(goal), 200)
        text = replace_once(CLEAN, "사용자가 쿠폰 코드를 입력하면 결제 금액에서 할인된 금액을 보여준다.", goal)
        self.assertFalse(any("Goal이 길다" in w for w in self.warns(text)))

    def test_goal_of_201_chars_warns(self):
        goal = "가" * 200 + "다"
        text = replace_once(CLEAN, "사용자가 쿠폰 코드를 입력하면 결제 금액에서 할인된 금액을 보여준다.", goal)
        self.assertTrue(any("Goal이 길다" in w for w in self.warns(text)))

    def test_empty_goal_is_an_error(self):
        text = replace_once(CLEAN, "사용자가 쿠폰 코드를 입력하면 결제 금액에서 할인된 금액을 보여준다.", "<!-- 작성 예정 -->")
        self.assertTrue(self.errors(text))


class Acceptance(Base):
    def acc(self, item: str):
        base = CLEAN.split("## Acceptance")[0]
        return self.findings(base + "## Acceptance\n- " + item + "\n")

    def warns_of(self, item: str) -> list[str]:
        return [f.message for f in self.acc(item) if f.level == "WARN"]

    def errs_of(self, item: str) -> list[str]:
        return [f.message for f in self.acc(item) if f.level == "ERROR"]

    def test_good_item_has_no_findings(self):
        self.assertEqual(self.acc("만료된 쿠폰을 적용하면 안내가 보인다"), [])

    def test_no_bullets_is_an_error(self):
        base = CLEAN.split("## Acceptance")[0]
        fs = self.findings(base + "## Acceptance\n쿠폰이 적용된다\n")
        self.assertTrue(any("검증 항목이 없다" in f.message and f.level == "ERROR" for f in fs))

    def test_numbered_list_counts_as_bullets(self):
        base = CLEAN.split("## Acceptance")[0]
        self.assertEqual(self.findings(base + "## Acceptance\n1. 만료된 쿠폰을 적용하면 안내가 보인다\n"), [])

    def test_missing_condition_warns(self):
        self.assertTrue(any("검증 조건이 없다" in w for w in self.warns_of("할인 금액이 보인다")))

    def test_each_korean_condition_form_is_recognised(self):
        for item in ["쿠폰을 적용하면 금액이 보인다", "만료된 경우 안내가 보인다", "적용한 뒤 금액이 보인다",
                     "입력하는 동안 안내가 보인다", "열린 상태에서 금액이 보인다", "적용할 때 금액이 보인다"]:
            with self.subTest(item=item):
                self.assertFalse(any("검증 조건" in w for w in self.warns_of(item)), item)

    def test_english_condition_words_recognised(self):
        self.assertFalse(any("검증 조건" in w for w in self.warns_of("when applied the total is shown 보인다")))

    def test_bundled_results_warn(self):
        self.assertTrue(any("뭉쳐" in w for w in self.warns_of("적용하면 금액이 바뀌고 그리고 안내가 보인다")))
        self.assertTrue(any("뭉쳐" in w for w in self.warns_of("적용하면 금액이 바뀌고 AND 안내가 보인다")))

    def test_multiple_sentences_in_one_item_warn(self):
        self.assertTrue(any("문장이 여럿" in w for w in self.warns_of("적용하면 금액이 바뀐다. 안내가 보인다.")))

    def test_single_sentence_with_trailing_period_is_fine(self):
        self.assertFalse(any("문장이 여럿" in w for w in self.warns_of("적용하면 금액이 바뀐다.")))

    def test_result_must_end_in_observable_ending(self):
        self.assertTrue(any("관측되는 결과로 끝나지" in w for w in self.warns_of("적용하면 금액 변화")))
        self.assertFalse(any("관측되는 결과로 끝나지" in w for w in self.warns_of("적용하면 금액이 바뀐다.")))

    def test_vague_works_fine_is_an_error(self):
        for item in ["적용하면 정상 동작한다", "적용하면 제대로 작동한다", "적용하면 잘 처리된다", "적용하면 올바르게 반영된다"]:
            with self.subTest(item=item):
                self.assertTrue(any("정상 동작" in e for e in self.errs_of(item)), item)


class CliExitCodes(Base):
    def test_clean_spec_exits_zero_and_prints_pass(self):
        r = self.run_cli(str(self.write(CLEAN)))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("통과", r.stdout)
        self.assertIn("에러 0, 경고 0", r.stdout)

    def test_error_exits_one(self):
        bad = replace_once(CLEAN, "코드를 넣고", "코드를 apply_coupon 넣고")
        r = self.run_cli(str(self.write(bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("ERROR", r.stdout)

    def test_warning_only_passes_unless_strict(self):
        warn_only = replace_once(CLEAN, "결제 금액이 보인다", "결제 금액이 보인다. 캐시 없이")
        p = self.write(warn_only)
        self.assertEqual(self.run_cli(str(p)).returncode, 0)
        self.assertEqual(self.run_cli(str(p), "--strict").returncode, 1)

    def test_one_bad_file_among_many_fails_the_run(self):
        good = self.write(CLEAN, "good.md")
        bad = self.write(CLEAN.replace("## Goal", "## 기타"), "bad.md")
        r = self.run_cli(str(good), str(bad))
        self.assertEqual(r.returncode, 1)
        self.assertIn("합계: 에러 1", r.stdout)

    def test_missing_file_is_an_error_not_a_crash(self):
        r = self.run_cli(str(self.dir / "nope.md"))
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)


class EvalGrader(Base):
    """eval 채점기 자체가 좋은 명세와 나쁜 명세를 가려내는지."""

    RUBRIC = ROOT / "evals" / "rubric.json"

    GOOD = """# 쿠폰 적용

## Goal
사용자가 쿠폰 코드를 입력하면 쿠폰이 적용된 결제 금액을 보여준다.

## Triggers
- 사용자가 쿠폰 코드를 넣고 적용 버튼을 누른다

## Inputs
- 쿠폰 코드 — 사용자가 입력한다. 대소문자와 앞뒤 공백은 구분하지 않는다
- 장바구니 합계 금액

## Outputs
- 할인된 결제 금액이 보인다
- 결제 금액의 10%를 깎아 주는 쿠폰이 있다
- 퍼센트로 깎아 주는 쿠폰은 할인이 최대 10,000원을 넘지 않는다
- 정액 쿠폰은 5,000원을 깎아 준다
- 결제 금액은 0원 밑으로 내려가지 않는다

## Edge cases
- 없는 코드면 "존재하지 않는 쿠폰입니다" 안내가 보인다
- 유효기간이 지난 쿠폰이면 만료 안내가 보인다
- 장바구니가 30,000원보다 적으면 쿠폰을 쓸 수 없다는 안내가 보인다
- 같은 사용자가 같은 쿠폰을 두 번째로 쓰면 이미 사용한 쿠폰이라는 안내가 보인다
- 쿠폰 적용에 실패하면 그 쿠폰이 사용된 것으로 치지 않아 조건을 맞춘 뒤 다시 쓸 수 있다

## Acceptance
- 30,000원 장바구니에 5,000원 쿠폰을 적용하면 결제 금액이 25,000원으로 보인다
"""

    def grade(self, text: str) -> dict:
        return grade_mod.grade(self.write(text), self.RUBRIC)

    def test_good_spec_passes_all_three_axes(self):
        r = self.grade(self.GOOD)
        self.assertTrue(r["pass"], r)
        self.assertEqual(r["covered"], r["total"])

    def test_leaked_fixture_identifier_fails(self):
        r = self.grade(self.GOOD.replace("쿠폰 코드 —", "쿠폰 코드 (이름은 CouponError 계열) —"))
        self.assertFalse(r["pass"])
        self.assertIn("couponerror", [i.lower() for i in r["leaked_identifiers"]])

    def test_local_names_params_and_string_keys_of_fixture_are_caught(self):
        # 린트가 못 보는 평범한 영어 단어 꼴: 지역 변수, 매개변수, 사전 키
        for word in ["coupon", "discount", "expires", "kind", "cart_total"]:
            with self.subTest(word=word):
                r = self.grade(self.GOOD.replace("쿠폰 코드 —", f"쿠폰 코드 ({word}) —"))
                self.assertIn(word, [i.lower() for i in r["leaked_identifiers"]])
                self.assertFalse(r["pass"])

    def test_user_typed_literals_and_short_names_are_not_identifiers(self):
        # 대문자 문자열(쿠폰 코드)은 사용자가 치는 값이고, 3자 이하 이름은 일반 영어와 겹친다
        r = self.grade(self.GOOD.replace("쿠폰 코드 —", "쿠폰 코드 (WELCOME10, key) —"))
        self.assertEqual(r["leaked_identifiers"], [])

    def test_forbidden_term_is_case_insensitive(self):
        r = self.grade(self.GOOD.replace("장바구니 합계 금액", "장바구니 합계 금액. Cache에 둔다"))
        self.assertIn("관측되지 않는 내부 조회 저장소", r["forbidden_present"])

    def test_unrelated_line_with_same_number_does_not_cover_the_cap(self):
        line = self.BEHAVIOR_LINES["퍼센트 할인 상한 10,000원"]
        r = self.grade(self.GOOD.replace(line, "- 배송비는 10,000원이다\n"))
        self.assertEqual(r["missing_behaviors"], ["퍼센트 할인 상한 10,000원"])

    def test_identifier_match_needs_word_boundary(self):
        # "discounted"는 식별자 discount와 다른 단어다
        r = self.grade(self.GOOD.replace("쿠폰 코드 —", "쿠폰 코드 (discounted) —"))
        self.assertNotIn("discount", r["leaked_identifiers"])

    def test_unobservable_internal_cache_fails(self):
        r = self.grade(self.GOOD.replace("장바구니 합계 금액", "장바구니 합계 금액. 조회한 쿠폰은 캐시에 둔다"))
        self.assertIn("관측되지 않는 내부 조회 저장소", r["forbidden_present"])
        self.assertFalse(r["pass"])  # 린트는 캐시를 경고로만 보므로 채점기가 막아야 한다

    def test_identifier_the_linter_cannot_see_is_caught_case_insensitively(self):
        r = self.grade(self.GOOD.replace("쿠폰 코드 —", "쿠폰 코드 (Min_Order_Amount) —"))
        self.assertFalse(r["lint_errors"])
        self.assertTrue(r["leaked_identifiers"])
        self.assertFalse(r["pass"])

    def test_every_group_of_all_of_must_match(self):
        import json
        rub = self.dir / "rubric.json"
        (self.dir / "fx").mkdir()
        rub.write_text(json.dumps({"fixture": "fx", "must_not_include": [],
                                   "must_cover": [{"name": "둘 다", "all_of": [["만료"], ["30,000"]]}]}), encoding="utf-8")
        both = "만료와 30,000원을 한 줄에 적었다\n"
        split = "만료만 적었다\n30,000원만 적었다\n"  # 두 묶음이 서로 다른 줄에 흩어지면 맞지 않는다
        self.assertEqual(grade_mod.grade(self.write(both, "a.md"), rub)["missing_behaviors"], [])
        self.assertEqual(grade_mod.grade(self.write(split, "b.md"), rub)["missing_behaviors"], ["둘 다"])

    def test_re_prefixed_keyword_is_a_regex(self):
        self.assertTrue(grade_mod.covers("결제는 0원 밑으로", [["re:(?<![\\d,])0원"]]))
        self.assertFalse(grade_mod.covers("한도는 10,000원", [["re:(?<![\\d,])0원"]]))

    # 동작 이름 -> GOOD에서 그 동작만 적은 줄. 그 줄을 지우면 그 동작만 빠졌다고 나와야 한다.
    BEHAVIOR_LINES = {
        "코드 대소문자·앞뒤 공백 무시": "- 쿠폰 코드 — 사용자가 입력한다. 대소문자와 앞뒤 공백은 구분하지 않는다\n",
        "없는 쿠폰 거절": "- 없는 코드면 \"존재하지 않는 쿠폰입니다\" 안내가 보인다\n",
        "만료 쿠폰 거절": "- 유효기간이 지난 쿠폰이면 만료 안내가 보인다\n",
        "최소 주문 금액 30,000원": "- 장바구니가 30,000원보다 적으면 쿠폰을 쓸 수 없다는 안내가 보인다\n",
        "사용자별 1회 사용 제한": "- 같은 사용자가 같은 쿠폰을 두 번째로 쓰면 이미 사용한 쿠폰이라는 안내가 보인다\n",
        "퍼센트 쿠폰 10%": "- 결제 금액의 10%를 깎아 주는 쿠폰이 있다\n",
        "퍼센트 할인 상한 10,000원": "- 퍼센트로 깎아 주는 쿠폰은 할인이 최대 10,000원을 넘지 않는다\n",
        "정액 쿠폰 5,000원": "- 정액 쿠폰은 5,000원을 깎아 준다\n",
        "결제 금액은 0원 밑으로 내려가지 않음": "- 결제 금액은 0원 밑으로 내려가지 않는다\n",
        "거절되면 쿠폰이 사용된 것으로 치지 않음": "- 쿠폰 적용에 실패하면 그 쿠폰이 사용된 것으로 치지 않아 조건을 맞춘 뒤 다시 쓸 수 있다\n",
    }

    def test_deleting_the_one_line_of_a_behavior_reports_exactly_that_behavior(self):
        rubric = __import__("json").loads(self.RUBRIC.read_text(encoding="utf-8"))
        self.assertEqual(set(self.BEHAVIOR_LINES), {r["name"] for r in rubric["must_cover"]})
        for name, line in self.BEHAVIOR_LINES.items():
            with self.subTest(behavior=name):
                self.assertEqual(self.GOOD.count(line), 1, line)
                r = self.grade(self.GOOD.replace(line, ""))
                self.assertEqual(r["missing_behaviors"], [name])
                self.assertFalse(r["pass"])

    def test_lint_error_fails_even_if_behaviors_covered(self):
        r = self.grade(self.GOOD.replace("## Goal", "## 기타"))
        self.assertTrue(r["lint_errors"])
        self.assertFalse(r["pass"])

    def test_fixture_identifier_extraction_finds_defs_and_module_names(self):
        ids = grade_mod.fixture_identifiers(ROOT / "evals" / "fixtures" / "coupon-checkout")
        for name in ["apply_coupon", "CouponError", "lookup_cache", "MIN_ORDER_AMOUNT"]:
            self.assertIn(name, ids)

    def test_cli_exit_code_follows_pass(self):
        good = subprocess.run([sys.executable, "-I", str(GRADE), str(self.write(self.GOOD))], capture_output=True, text=True)
        self.assertEqual(good.returncode, 0, good.stdout)
        bad = subprocess.run([sys.executable, "-I", str(GRADE), str(self.write("# x\n", "x.md"))], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)


if __name__ == "__main__":
    unittest.main(verbosity=1)
