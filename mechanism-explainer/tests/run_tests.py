#!/usr/bin/env python3
"""check_explainer.py 가 잡아야 할 것을 잡고, 잡지 말아야 할 것을 안 잡는지 본다.

표준 라이브러리 unittest. 네트워크 없음, 임시 폴더만 쓴다.   python3 -I tests/run_tests.py

fixture 는 파일로 커밋하지 않는다. 통과해야 할 파일(template/, references/examples/)에
변형을 가해 만들고, 경계는 "바로 안 / 바로 밖" 쌍으로 건다.
의미 판정(내레이션이 좋은가, 조작이 정보인가)은 여기서 보지 않는다 — evals/cases.md 몫이다.
"""
from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / "scripts" / "check_explainer.py"
TEMPLATE = ROOT / "template" / "index.html"
EXAMPLE = ROOT / "references" / "examples" / "container-orchestration.html"
SKILL = ROOT / "SKILL.md"

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("check_explainer", CHECK)
ce = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ce)

HAS_NODE = shutil.which("node") is not None

# 모든 FAIL 검사를 통과하는 가장 작은 페이지. 버튼 수·script 를 바꿔 경계를 만든다.
MIN = """<!doctype html><html><head><meta charset="utf-8"><title>t</title>
<style>
:root{--bg:#fff}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#000}}
:root[data-theme="dark"]{--bg:#000}
@media (prefers-reduced-motion:reduce){*{animation:none}}
body{background:var(--bg)}
</style></head><body>%BODY%<script>%SCRIPT%</script></body></html>"""


def page(body: str = "", script: str = "") -> str:
    return MIN.replace("%BODY%", body).replace("%SCRIPT%", script)


def replace(text: str, old: str, new: str, *, all_: bool = False) -> str:
    n = text.count(old)
    assert n >= 1 if all_ else n == 1, f"변형 지점이 {n}곳: {old[:50]!r}"
    return text.replace(old, new)


def with_desc(plain: str) -> str:
    """script 안에 desc 하나가 든 페이지."""
    return page(script='var S=[{desc:"%s"}];' % plain)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def run_check(self, text: str) -> tuple[list[str], list[str]]:
        p = self.dir / "x.html"
        p.write_text(text, encoding="utf-8")
        return ce.check(p)

    def bad(self, text: str) -> list[str]:
        return self.run_check(text)[0]

    def warn(self, text: str) -> list[str]:
        return self.run_check(text)[1]

    def assertFlag(self, items: list[str], needle: str):
        self.assertTrue(any(needle in i for i in items), f"{needle!r} 가 안 걸렸다: {items}")

    def assertNoFlag(self, items: list[str], needle: str):
        self.assertFalse(any(needle in i for i in items), f"{needle!r} 가 오탐됐다: {items}")


class PassingFiles(Base):
    def test_template_has_no_failures(self):
        bad, _ = ce.check(TEMPLATE)
        self.assertEqual(bad, [])

    def test_template_only_warns_about_leftover_todo(self):
        _, warn = ce.check(TEMPLATE)
        self.assertEqual(len(warn), 1)
        self.assertIn("TODO", warn[0])

    def test_reference_example_is_clean(self):
        self.assertEqual(ce.check(EXAMPLE), ([], []))

    def test_minimal_page_is_clean(self):
        self.assertEqual(self.run_check(page()), ([], []))


class BrokenTemplate(Base):
    """통과하는 템플릿을 한 군데씩 망가뜨린다. 걸려야 할 것만 걸리는지 같이 본다."""

    @classmethod
    def setUpClass(cls):
        cls.src = TEMPLATE.read_text(encoding="utf-8")

    def only(self, text: str, needle: str):
        bad = self.bad(text)
        self.assertFlag(bad, needle)
        self.assertEqual(len(bad), 1, f"하나만 걸려야 한다: {bad}")

    def test_duplicate_id(self):
        self.only(replace(self.src, '<button class="viewbtn" id="viewBtn"', '<button class="viewbtn" id="rail"'), "중복 id")

    def test_clear_interval_removed(self):
        self.only(replace(self.src, "clearInterval", "stopInterval", all_=True), "clearInterval")

    def test_clear_timeout_removed(self):
        self.only(replace(self.src, "clearTimeout", "stopTimeout", all_=True), "clearTimeout")

    def test_reduced_motion_removed(self):
        self.only(replace(self.src, "prefers-reduced-motion", "prefers-x", all_=True), "prefers-reduced-motion")

    def test_dark_attribute_theme_removed(self):
        text = replace(self.src, ':root[data-theme="dark"]{', ":root[data-x]{")
        self.only(text, "data-theme 다크")

    def test_system_dark_theme_removed(self):
        text = replace(self.src, "prefers-color-scheme", "prefers-x", all_=True)
        self.only(text, "prefers-color-scheme 다크")

    def test_light_root_removed(self):
        text = replace(self.src, ":root{", ".r{", all_=True)
        self.only(text, "라이트 기본값")

    def test_body_background_not_a_token(self):
        text = replace(self.src, "body{background:var(--bg);", "body{color:var(--ink);")
        self.only(text, "body 배경")

    @unittest.skipUnless(HAS_NODE, "node 없음")
    def test_script_syntax_error(self):
        text = replace(self.src, "</script>", "var x = ;</script>")
        self.only(text, "스크립트 구문 오류")

    def test_aria_live_missing_warns_not_fails(self):
        text = replace(self.src, "aria-live", "data-live", all_=True)
        self.assertEqual(self.bad(text), [])
        self.assertFlag(self.warn(text), "aria-live")

    def test_aria_pressed_missing_warns_not_fails(self):
        text = replace(self.src, "aria-pressed", "data-pressed", all_=True)
        self.assertEqual(self.bad(text), [])
        self.assertFlag(self.warn(text), "aria-pressed")


class Duplicates(Base):
    def test_two_same_ids_fail(self):
        self.assertFlag(self.bad(page('<i id="a"></i><i id="a"></i>')), "중복 id: a")

    def test_distinct_ids_pass(self):
        self.assertEqual(self.bad(page('<i id="a"></i><i id="b"></i>')), [])

    def test_lists_each_duplicate_once_sorted(self):
        msg = self.bad(page('<i id="b"></i><i id="b"></i><i id="b"></i><i id="a"></i><i id="a"></i>'))[0]
        self.assertEqual(msg, "중복 id: a, b")


class Anchors(Base):
    def test_anchor_without_target_fails(self):
        self.assertFlag(self.bad(page('<a href="#nowhere">x</a>')), "nowhere")

    def test_anchor_with_target_passes(self):
        self.assertEqual(self.bad(page('<a href="#t">x</a><i id="t"></i>')), [])

    def test_bare_hash_is_ignored(self):
        self.assertEqual(self.bad(page('<a href="#">x</a>')), [])


class ExternalResources(Base):
    def test_remote_script_fails(self):
        self.assertFlag(self.bad(page('<script src="https://cdn.example.com/a.js"></script>')), "외부 리소스")

    def test_protocol_relative_script_fails(self):
        self.assertFlag(self.bad(page('<script src="//cdn.example.com/a.js"></script>')), "외부 리소스")

    def test_plain_http_image_fails(self):
        self.assertFlag(self.bad(page('<img src="http://example.com/a.png">')), "외부 리소스")

    def test_svg_image_and_use_href_are_loaded_resources(self):
        for tag in ("image", "use"):
            with self.subTest(tag=tag):
                self.assertFlag(self.bad(page(f'<svg><{tag} href="https://example.com/a.svg"></{tag}></svg>')), "외부 리소스")

    def test_link_rels_that_load(self):
        for rel in ("stylesheet", "preload", "icon", "shortcut icon"):
            with self.subTest(rel=rel):
                self.assertFlag(self.bad(page(f'<link rel="{rel}" href="https://example.com/a">')), "외부 리소스")

    def test_srcset_reports_url_without_density_descriptor(self):
        msg = self.bad(page('<img srcset="https://example.com/b.png 2x">'))[0]
        self.assertIn("https://example.com/b.png", msg)
        self.assertNotIn("2x", msg)

    def test_local_script_passes(self):
        self.assertEqual(self.bad(page('<script src="a.js"></script>')), [])

    def test_citation_link_is_not_a_dependency(self):
        self.assertEqual(self.bad(page('<a href="https://example.com/doc">doc</a>')), [])

    def test_remote_stylesheet_fails(self):
        self.assertFlag(self.bad(page('<link rel="stylesheet" href="https://example.com/a.css">')), "외부 리소스")

    def test_non_loading_link_rel_is_not_a_dependency(self):
        self.assertEqual(self.bad(page('<link rel="canonical" href="https://example.com/">')), [])

    def test_web_font_hosts_are_allowed(self):
        link = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=X">'
        self.assertEqual(self.bad(page(link)), [])

    def test_lookalike_font_host_fails(self):
        link = '<link rel="stylesheet" href="https://fonts.googleapis.com.evil.example/a.css">'
        self.assertFlag(self.bad(page(link)), "fonts.googleapis.com.evil.example")

    def test_userinfo_trick_on_font_host_fails(self):
        link = '<link rel="stylesheet" href="https://fonts.googleapis.com@evil.example/a.css">'
        self.assertFlag(self.bad(page(link)), "evil.example")

    def test_font_host_over_plain_http_fails(self):
        link = '<link rel="stylesheet" href="http://fonts.googleapis.com/css">'
        self.assertFlag(self.bad(page(link)), "외부 리소스")

    def test_font_host_with_explicit_port_is_still_that_host(self):
        link = '<link rel="stylesheet" href="https://fonts.googleapis.com:443/css">'
        self.assertEqual(self.bad(page(link)), [])

    def test_gstatic_font_host_is_allowed(self):
        link = '<link rel="preload" href="https://fonts.gstatic.com/s/x.woff2">'
        self.assertEqual(self.bad(page(link)), [])

    def test_remote_css_url_fails(self):
        self.assertFlag(self.bad(page('<div style="background:url(https://example.com/a.png)"></div>')), "외부 리소스")

    def test_remote_css_url_in_style_block_fails(self):
        text = replace(page(), "body{background:var(--bg)}", "body{background:var(--bg)}.x{background:url('https://example.com/a.png')}")
        self.assertFlag(self.bad(text), "외부 리소스")

    def test_local_css_url_passes(self):
        self.assertEqual(self.bad(page('<div style="background:url(a.png)"></div>')), [])

    def test_srcset_second_candidate_is_checked(self):
        self.assertFlag(self.bad(page('<img srcset="a.png 1x, https://example.com/b.png 2x">')), "외부 리소스")


class Placeholders(Base):
    def test_double_bracket_placeholder_fails(self):
        self.assertFlag(self.bad(page("<p>[[제목]]</p>")), "[[제목]]")

    def test_placeholder_at_60_chars_fails(self):
        self.assertFlag(self.bad(page("<p>[[" + "가" * 60 + "]]</p>")), "남은 플레이스홀더")

    def test_bracket_pair_over_60_chars_is_content_not_placeholder(self):
        self.assertEqual(self.bad(page("<p>[[" + "가" * 61 + "]]</p>")), [])

    def test_empty_double_bracket_is_not_a_placeholder(self):
        self.assertEqual(self.bad(page("<p>[[]]</p>")), [])

    def test_named_placeholder_fails(self):
        self.assertFlag(self.bad(page("<p>__PLACEHOLDER__</p>")), "남은 플레이스홀더")

    def test_lorem_ipsum_fails(self):
        self.assertFlag(self.bad(page("<p>Lorem ipsum dolor</p>")), "남은 플레이스홀더")

    def test_lorem_inside_a_word_is_fine(self):
        self.assertEqual(self.bad(page("<p>XLorem ipsum</p>")), [])


class DeadClicks(Base):
    def test_onclick_on_div_fails(self):
        self.assertFlag(self.bad(page('<div id="d" onclick="go()">x</div>')), "div#d")

    def test_onclick_on_button_passes(self):
        self.assertEqual(self.bad(page('<button onclick="go()">x</button>')), [])

    def test_onclick_on_each_interactive_tag_passes(self):
        for tag in ("button", "a", "input", "select", "textarea", "summary", "label", "details"):
            with self.subTest(tag=tag):
                self.assertEqual(self.bad(page(f'<{tag} onclick="go()">x</{tag}>')), [])

    def test_div_without_onclick_passes(self):
        self.assertEqual(self.bad(page("<div>x</div>")), [])

    def test_empty_onclick_is_ignored(self):
        self.assertEqual(self.bad(page('<div onclick="">x</div>')), [])


class Timers(Base):
    def test_set_interval_alone_fails(self):
        self.assertFlag(self.bad(page(script="setInterval(f,10);")), "clearInterval")

    def test_set_interval_with_clear_passes(self):
        self.assertEqual(self.bad(page(script="var t=setInterval(f,10);clearInterval(t);")), [])

    def test_set_timeout_alone_fails(self):
        self.assertFlag(self.bad(page(script="setTimeout(f,10);")), "clearTimeout")

    def test_clear_timeout_does_not_excuse_interval(self):
        bad = self.bad(page(script="setInterval(f,1);setTimeout(g,1);clearTimeout(1);"))
        self.assertFlag(bad, "clearInterval")
        self.assertNoFlag(bad, "clearTimeout")

    def test_timer_words_outside_script_are_ignored(self):
        self.assertEqual(self.bad(page("<p>setInterval 과 setTimeout</p>")), [])


class ThemeAndMotion(Base):
    def test_missing_reduced_motion_fails(self):
        self.assertFlag(self.bad(replace(page(), "prefers-reduced-motion", "prefers-x")), "prefers-reduced-motion")

    def test_dark_scheme_needs_both_words(self):
        self.assertFlag(self.bad(replace(page(), "prefers-color-scheme", "prefers-x")), "prefers-color-scheme 다크")

    def test_dark_media_query_needs_the_word_dark(self):
        text = page().replace("dark", "light")
        self.assertIn("prefers-color-scheme 다크", self.bad(text)[0])

    def test_single_quoted_data_theme_is_accepted(self):
        text = replace(page(), ':root[data-theme="dark"]{--bg:#000}', ":root[data-theme='dark']{--bg:#000}")
        self.assertEqual(self.bad(text), [])

    def test_root_with_space_before_brace_is_accepted(self):
        self.assertEqual(self.bad(replace(page(), ":root{--bg:#fff}", ":root {--bg:#fff}")), [])

    def test_body_background_must_be_a_token(self):
        self.assertFlag(self.bad(replace(page(), "body{background:var(--bg)}", "body{background:#fff}")), "body 배경")

    def test_comment_between_colon_and_var_is_fine(self):
        text = replace(page(), "body{background:var(--bg)}", "body{background:/*theme*/ var(--bg)}")
        self.assertEqual(self.bad(text), [])

    def test_comment_before_property_is_fine(self):
        text = replace(page(), "body{background:var(--bg)}", "body{/* x */background:var(--bg)}")
        self.assertEqual(self.bad(text), [])

    def test_multiline_comment_is_fine(self):
        text = replace(page(), "body{background:var(--bg)}", "body{background:/* a\nb */var(--bg)}")
        self.assertEqual(self.bad(text), [])

    def test_commented_out_token_does_not_count(self):
        text = replace(page(), "body{background:var(--bg)}", "body{/* background:var(--bg) */background:#fff}")
        self.assertFlag(self.bad(text), "body 배경")

    def test_background_color_token_is_accepted(self):
        self.assertEqual(self.bad(replace(page(), "body{background:var(--bg)}", "body{background-color: var(--bg)}")), [])

    def test_html_background_counts_for_page_background(self):
        self.assertEqual(self.bad(replace(page(), "body{background:var(--bg)}", "html{background:var(--bg)}")), [])

    def test_body_without_background_fails(self):
        self.assertFlag(self.bad(replace(page(), "body{background:var(--bg)}", "body{margin:0}")), "body 배경")

    def test_background_in_another_rule_does_not_count(self):
        text = replace(page(), "body{background:var(--bg)}", "body{margin:0}.a{background:red}")
        self.assertFlag(self.bad(text), "body 배경")


@unittest.skipUnless(HAS_NODE, "node 없음")
class ScriptSyntax(Base):
    def test_valid_script_passes(self):
        self.assertEqual(self.bad(page(script="var a = 1;")), [])

    def test_syntax_error_fails_with_first_line_of_node_output(self):
        bad = self.bad(page(script="var a = ;"))
        self.assertEqual(len(bad), 1)
        self.assertTrue(bad[0].startswith("스크립트 구문 오류: "))

    def test_empty_script_is_not_checked(self):
        self.assertEqual(self.bad(page(script="   \n ")), [])

    def test_external_script_src_body_is_not_checked(self):
        self.assertEqual(self.bad(page('<script src="a.js">var a = ;</script>')), [])


class NarrationLength(Base):
    """목표는 280자, 거는 선은 360자. 360 은 통과, 361 은 경고. 경고일 뿐 실패는 아니다."""

    def test_360_chars_is_ok(self):
        self.assertEqual(self.warn(with_desc("가" * 360)), [])

    def test_361_chars_warns(self):
        text = with_desc("가" * 361)
        self.assertFlag(self.warn(text), "1단계 361자")
        self.assertEqual(self.bad(text), [])

    def test_tags_are_not_counted(self):
        self.assertEqual(self.warn(with_desc("<p>" + "가" * 360 + "</p>")), [])

    def test_tags_do_not_hide_overlong_text(self):
        self.assertFlag(self.warn(with_desc("<p><em>" + "가" * 361 + "</em></p>")), "361자")

    def test_whitespace_runs_count_once(self):
        self.assertEqual(self.warn(with_desc("가" * 179 + " " * 50 + "가" * 179)), [])

    def test_concatenated_strings_are_joined(self):
        text = page(script='var S=[{desc:"' + "가" * 200 + '"+\n"' + "가" * 161 + '"}];')
        self.assertFlag(self.warn(text), "361자")

    def test_escaped_quote_does_not_end_the_string(self):
        # 화면에는 가" 두 글자다 — 역슬래시는 세지 않는다. 180쌍=360자 통과, 181쌍=362자 경고
        self.assertEqual(self.warn(with_desc('가\\"' * 180)), [])
        self.assertFlag(self.warn(with_desc('가\\"' * 181)), "362자")

    def test_other_escapes_count_as_one_char(self):
        self.assertEqual(self.warn(with_desc("가\\'" * 180)), [])
        self.assertFlag(self.warn(with_desc("가\\'" * 181)), "362자")

    def test_steps_are_numbered_from_one(self):
        text = page(script='var S=[{desc:"a"},{desc:"' + "가" * 361 + '"}];')
        self.assertFlag(self.warn(text), "2단계")
        self.assertNoFlag(self.warn(text), "1단계")

    def test_each_overlong_step_is_listed(self):
        text = page(script='var S=[{desc:"' + "가" * 361 + '"},{desc:"' + "나" * 400 + '"}];')
        msg = self.warn(text)[0]
        self.assertIn("1단계 361자", msg)
        self.assertIn("2단계 400자", msg)


class Warnings(Base):
    def test_todo_warns_not_fails(self):
        text = page("<p>TODO</p>")
        self.assertFlag(self.warn(text), "TODO")
        self.assertEqual(self.bad(text), [])

    def test_todo_inside_a_word_is_ignored(self):
        self.assertEqual(self.warn(page("<p>TODOS</p>")), [])

    def test_buttons_without_aria_live_warn(self):
        self.assertFlag(self.warn(page("<button>a</button>")), "aria-live")

    def test_aria_live_silences_the_warning(self):
        self.assertNoFlag(self.warn(page('<button>a</button><div aria-live="polite"></div>')), "aria-live")

    def test_no_buttons_no_aria_live_warning(self):
        self.assertNoFlag(self.warn(page()), "aria-live")

    def test_empty_aria_live_value_does_not_count(self):
        self.assertFlag(self.warn(page('<button>a</button><div aria-live=""></div>')), "aria-live")

    def test_two_buttons_need_no_aria_pressed(self):
        self.assertNoFlag(self.warn(page("<button>a</button><button>b</button>")), "aria-pressed")

    def test_three_buttons_without_aria_pressed_warn(self):
        self.assertFlag(self.warn(page("<button>a</button>" * 3)), "aria-pressed")

    def test_aria_pressed_anywhere_silences_the_warning(self):
        text = page('<button aria-pressed="false">a</button>' + "<button>a</button>" * 2)
        self.assertNoFlag(self.warn(text), "aria-pressed")


class Cli(Base):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-I", str(CHECK), *args], capture_output=True, text=True)

    def write(self, text: str) -> Path:
        p = self.dir / "x.html"
        p.write_text(text, encoding="utf-8")
        return p

    def test_clean_file_exits_zero_with_ok(self):
        r = self.run_cli(str(self.write(page())))
        self.assertEqual(r.returncode, 0)
        self.assertTrue(r.stdout.startswith("OK"))

    def test_failing_file_exits_one_with_count(self):
        r = self.run_cli(str(self.write(page('<i id="a"></i><i id="a"></i>'))))
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL", r.stdout)
        self.assertIn("(1건)", r.stdout)

    def test_warnings_alone_exit_zero_and_are_printed(self):
        r = self.run_cli(str(self.write(page("<p>TODO</p>"))))
        self.assertEqual(r.returncode, 0)
        self.assertIn("? TODO", r.stdout)

    def test_no_argument_exits_two(self):
        self.assertEqual(self.run_cli().returncode, 2)

    def test_extra_argument_exits_two(self):
        ok = str(self.write(page()))
        self.assertEqual(self.run_cli(ok, ok).returncode, 2)

    def test_missing_file_exits_two(self):
        r = self.run_cli(str(self.dir / "none.html"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("파일이 없다", r.stderr)

    def test_template_and_example_pass_from_the_command_line(self):
        for path in (TEMPLATE, EXAMPLE):
            with self.subTest(path=path.name):
                self.assertEqual(self.run_cli(str(path)).returncode, 0)


class SkillFrontmatter(unittest.TestCase):
    """트리거 문구가 아니라 구조만 본다. 문구가 요청을 제대로 가르는지는 evals/cases.md 의 T 케이스."""

    def setUp(self):
        text = SKILL.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        self.head = text.split("\n---\n", 1)[0].splitlines()[1:]

    def field(self, key: str) -> str:
        lines = [l for l in self.head if l.startswith(key + ":")]
        self.assertEqual(len(lines), 1, f"{key} 가 정확히 한 줄이어야 한다")
        return lines[0].split(":", 1)[1].strip()

    def test_name_matches_folder(self):
        self.assertEqual(self.field("name"), ROOT.name)

    def test_description_is_one_nonempty_line(self):
        self.assertGreater(len(self.field("description")), 100)


if __name__ == "__main__":
    unittest.main(verbosity=1)
