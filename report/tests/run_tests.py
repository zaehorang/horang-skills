#!/usr/bin/env python3
"""표준 라이브러리 unittest. 네트워크 없음, 임시 폴더만 쓴다.   python3 -I tests/run_tests.py

두 층으로 나눈다.
- 가짜 브라우저(REPORT_BROWSER)로 report_tool.py의 파이썬 쪽(종료 코드, 출력, 임시 파일, 오류 메시지)을 본다. Chrome이 없어도 돈다.
- 진짜 Chrome으로 측정 기준(넘침 바닥글 위 4mm 여유, 꼬리 줄 18%·4.5em, <br>·pre·바닥글 제외)을 본다. Chrome이 없으면 건너뛴다.
"""
from __future__ import annotations

import html
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "scripts" / "report_tool.py"
EXAMPLE = ROOT / "examples" / "snack-drawer"

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("report_tool", TOOL)
rt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rt)

REAL_CHROME = next((c for c in rt.CHROME_CANDIDATES if c and os.path.exists(c)), None)
needs_chrome = unittest.skipUnless(REAL_CHROME, "Chrome/Chromium이 없어 건너뜀")


def run_tool(*args, env=None):
    e = {k: v for k, v in os.environ.items() if k != "REPORT_BROWSER"}
    e.update(env or {})
    return subprocess.run([sys.executable, "-I", str(TOOL), *args], capture_output=True, text=True, env=e, timeout=300)


# ── 가짜 브라우저 ────────────────────────────────────────────
# 받은 인자를 기록하고, FAKE_DOM이 있으면 그 JSON을 측정 결과처럼 DOM에 심어 돌려준다.
# --print-to-pdf=경로가 오면 FAKE_PDF=1일 때 그 경로에 파일을 만든다.
FAKE_BROWSER = """#!{py}
import json, os, sys
log = os.environ["FAKE_LOG"]
args = sys.argv[1:]
rec = {{"args": args}}
url = [a for a in args if a.startswith("file://")]
if url:
    rec["page"] = open(url[0][7:], encoding="utf-8").read()
open(log, "w").write(json.dumps(rec))
import time
for a in args:
    if a.startswith("--print-to-pdf="):
        if os.environ.get("FAKE_PDF") == "1":
            open(a.split("=", 1)[1], "wb").write(b"%PDF-1.4 fake " + os.environ.get("FAKE_TAG", "").encode())
        elif os.environ.get("FAKE_PARTIAL"):
            open(a.split("=", 1)[1], "wb").write(os.environ["FAKE_PARTIAL"].encode())
time.sleep(float(os.environ.get("FAKE_SLEEP", "0")))
dom = os.environ.get("FAKE_DOM")
if dom:
    import html
    print('<html><body data-report-probe="' + html.escape(dom, quote=True) + '"></body></html>')
sys.exit(int(os.environ.get("FAKE_RC", "0")))
"""


def probe_json(overflow=(), orphans=(), breaks=(), pages=2):
    ov = [{"page": i + 1, "used_mm": 200, "limit_mm": 281, "over": bool(o)} for i, o in enumerate(overflow)]
    return json.dumps({"pages": pages, "overflow": ov, "orphans": list(orphans), "breaks": list(breaks)}, ensure_ascii=False)


GOOD_REPORT = """<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>
<section class="page"><h2>점수 상승</h2><p>본문</p><div class="foot">f</div></section>
</body></html>"""


class TmpCase(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.dir = Path(self._t.name)
        self.addCleanup(self._t.cleanup)

    def write(self, name: str, text: str) -> Path:
        p = self.dir / name
        p.write_text(text, encoding="utf-8")
        return p


# ── 제목 끝맺음 (브라우저 없이) ──────────────────────────────
class SentenceTitles(TmpCase):
    def titles(self, body: str):
        return rt.sentence_titles(str(self.write("r.html", f"<body>{body}</body>")))

    def test_flags_each_sentence_ending(self):
        for t in ["점수가 올랐다", "점수가 올랐다.", "결과를 보세요", "왜 올랐나요", "왜 올랐을까",
                  "무엇이 비우는가", "이것이 원인인가", "원인은 무엇?", "원인은 무엇？".replace("？", "?")]:
            with self.subTest(t=t):
                self.assertEqual(self.titles(f"<h2>{t}</h2>"), [t])

    def test_noun_endings_pass(self):
        for t in ["점수 상승", "AUC 0.804", "보충은 막는 쪽, 사람은 비우는 쪽", "120영업일, 변수 다섯 개", "다음 단계"]:
            with self.subTest(t=t):
                self.assertEqual(self.titles(f"<h2>{t}</h2>"), [])

    def test_h1_and_h2_checked_h3_not(self):
        self.assertEqual(self.titles("<h1>표지가 끝났다</h1>"), ["표지가 끝났다"])
        self.assertEqual(self.titles("<h3>점수가 올랐다</h3>"), [])

    def test_tags_br_and_entities_flattened(self):
        self.assertEqual(self.titles("<h2>보충일 규칙은<br>더 낮<b>았다</b></h2>"), ["보충일 규칙은 더 낮 았다"])
        self.assertEqual(self.titles("<h2>A &amp; B가 같다</h2>"), ["A & B가 같다"])

    def test_attributes_and_multiline_heading(self):
        self.assertEqual(self.titles('<h2 class="x">\n  점수가\n  올랐다\n</h2>'), ["점수가 올랐다"])

    def test_comments_are_ignored(self):
        self.assertEqual(self.titles("<!-- <h2>점수가 올랐다</h2> -->"), [])

    def test_only_trailing_ending_counts(self):
        # 중간의 '다'·'요'는 상관없다. 마지막 글자만 본다.
        self.assertEqual(self.titles("<h2>다음 요약 점수 상승</h2>"), [])

    def test_lookalike_tag_not_matched(self):
        self.assertEqual(self.titles("<h2x>점수가 올랐다</h2><header>끝났다</header>"), [])

    def test_every_sentence_title_reported_in_order(self):
        self.assertEqual(self.titles("<h2>하나다</h2><h2>둘 상승</h2><h2>셋이요</h2>"), ["하나다", "셋이요"])


# ── 가짜 브라우저로 본 CLI ───────────────────────────────────
class CliWithFakeBrowser(TmpCase):
    def setUp(self):
        super().setUp()
        fb = self.dir / "fakebrowser"
        fb.write_text(FAKE_BROWSER.format(py=sys.executable), encoding="utf-8")
        fb.chmod(0o755)
        self.fb = str(fb)
        self.log = self.dir / "fake.log"

    def env(self, **kw):
        e = {"REPORT_BROWSER": self.fb, "FAKE_LOG": str(self.log)}
        e.update(kw)
        return e

    def record(self):
        return json.loads(self.log.read_text(encoding="utf-8"))

    def check(self, report: Path, dom=None, *extra):
        env = self.env(**({"FAKE_DOM": dom} if dom is not None else {}))
        return run_tool("check", str(report), *extra, env=env)

    # 종료 코드: 문제 세 종류가 각각 단독으로 1을 만든다
    def test_clean_exits_zero(self):
        r = self.check(self.write("r.html", GOOD_REPORT), probe_json([False, False]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("결과: 통과", r.stdout)
        self.assertIn("쪽 수: 2", r.stdout)

    def test_overflow_alone_fails(self):
        r = self.check(self.write("r.html", GOOD_REPORT), probe_json([False, True]))
        self.assertEqual(r.returncode, 1)
        self.assertIn("<-- 넘침", r.stdout)
        self.assertEqual(r.stdout.count("<-- 넘침"), 1)   # 넘친 쪽만 표시
        self.assertIn("결과: 수정 필요", r.stdout)

    def test_orphan_alone_fails(self):
        o = {"page": 2, "lines": 3, "tail": "끝말"}
        r = self.check(self.write("r.html", GOOD_REPORT), probe_json(orphans=[o]))
        self.assertEqual(r.returncode, 1)
        self.assertIn("[짧은 꼬리 줄] 1건", r.stdout)
        self.assertIn("…끝말", r.stdout)

    def test_sentence_title_alone_fails(self):
        bad = GOOD_REPORT.replace("점수 상승", "점수가 올랐다")
        r = self.check(self.write("r.html", bad), probe_json())
        self.assertEqual(r.returncode, 1)
        self.assertIn("서술형·질문형 1건", r.stdout)
        self.assertIn("  점수가 올랐다", r.stdout)

    def test_breaks_listed_only_with_flag(self):
        br = {"page": 1, "left": "앞말", "right": "뒷말"}
        rep = self.write("r.html", GOOD_REPORT)
        self.assertNotIn("줄바꿈 지점", self.check(rep, probe_json(breaks=[br])).stdout)
        r = self.check(rep, probe_json(breaks=[br]), "--breaks")
        self.assertIn("[줄바꿈 지점] 1곳", r.stdout)
        self.assertIn("…앞말 ⏎ 뒷말…", r.stdout)
        self.assertEqual(r.returncode, 0)   # --breaks는 통과 여부에 영향이 없다

    # 실행 실패
    def test_no_probe_result_exits_two(self):
        r = self.check(self.write("r.html", GOOD_REPORT), None)
        self.assertEqual(r.returncode, 2)
        self.assertIn("측정 결과를 받지 못했다", r.stderr)

    def test_missing_body_close_is_rejected(self):
        r = self.check(self.write("r.html", "<html><section class='page'></section>"), probe_json())
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("</body>", r.stderr)
        self.assertFalse(self.log.exists(), "브라우저를 띄우기 전에 거절해야 한다")

    # 브라우저에 넘어간 것
    def test_browser_gets_probe_copy_and_flags(self):
        self.check(self.write("r.html", GOOD_REPORT), probe_json())
        rec = self.record()
        for flag in ["--headless=new", "--disable-gpu", "--virtual-time-budget=8000", "--window-size=794,1123", "--dump-dom"]:
            self.assertIn(flag, rec["args"])
        self.assertIn("data-report-probe", rec["page"])          # 측정 스크립트가 심겼다
        self.assertTrue(rec["page"].rstrip().endswith("</body></html>"))
        self.assertIn(GOOD_REPORT.split("</body>")[0], rec["page"])  # 원문은 그대로

    def test_probe_copy_sits_beside_report_and_is_removed(self):
        sub = self.dir / "sub"; sub.mkdir()
        rep = sub / "r.html"; rep.write_text(GOOD_REPORT, encoding="utf-8")
        before = rep.read_text(encoding="utf-8")
        self.check(rep, probe_json())
        used = [a for a in self.record()["args"] if a.startswith("file://")][0]
        self.assertEqual(os.path.realpath(os.path.dirname(used[7:])), os.path.realpath(sub))   # 상대 경로 그림이 열리도록 같은 폴더
        self.assertEqual(sorted(p.name for p in sub.iterdir()), ["r.html"])  # 임시 사본이 남지 않는다
        self.assertEqual(rep.read_text(encoding="utf-8"), before)           # 원본은 안 바뀐다

    def test_probe_copy_removed_even_if_browser_dies(self):
        sub = self.dir / "sub2"; sub.mkdir()
        rep = sub / "r.html"; rep.write_text(GOOD_REPORT, encoding="utf-8")
        run_tool("check", str(rep), env={"REPORT_BROWSER": "/bin/false"})
        self.assertEqual(sorted(p.name for p in sub.iterdir()), ["r.html"])

    # render
    def test_render_default_pdf_next_to_report(self):
        rep = self.write("r.html", GOOD_REPORT)
        r = run_tool("render", str(rep), env=self.env(FAKE_PDF="1"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.dir / "r.pdf").exists())
        self.assertIn("PDF:", r.stdout)
        self.assertIn("--no-pdf-header-footer", self.record()["args"])
        tmp = [x for x in self.record()["args"] if x.startswith("--print-to-pdf=")][0].split("=", 1)[1]
        self.assertEqual(os.path.realpath(os.path.dirname(tmp)), os.path.realpath(self.dir))   # 같은 폴더라야 교체가 원자적이다
        self.assertNotEqual(os.path.realpath(tmp), os.path.realpath(self.dir / "r.pdf"))     # 최종 이름에 직접 쓰지 않는다

    def test_render_pdf_option(self):
        rep = self.write("r.html", GOOD_REPORT)
        out = self.dir / "out" ; out.mkdir()
        r = run_tool("render", str(rep), "--pdf", str(out / "x.pdf"), env=self.env(FAKE_PDF="1"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((out / "x.pdf").exists())
        self.assertFalse((self.dir / "r.pdf").exists())

    def test_render_failure_does_not_trust_stale_pdf(self):
        rep = self.write("r.html", GOOD_REPORT)
        stale = self.dir / "r.pdf"; stale.write_bytes(b"%PDF-old")
        r = run_tool("render", str(rep), env=self.env())   # 브라우저는 아무것도 만들지 않는다
        self.assertEqual(r.returncode, 2)
        self.assertIn("PDF 생성 실패", r.stderr)
        self.assertEqual(stale.read_bytes(), b"%PDF-old")   # 이전 파일은 그대로 남는다
        self.assertEqual(sorted(p.name for p in self.dir.iterdir() if p.name.startswith(".report_render_")), [])

    def leftovers(self):
        return sorted(p.name for p in self.dir.iterdir() if p.name.startswith(".report_render_"))

    def test_render_partial_file_with_nonzero_exit_keeps_old_pdf(self):
        rep = self.write("r.html", GOOD_REPORT)
        (self.dir / "r.pdf").write_bytes(b"%PDF-old")
        r = run_tool("render", str(rep), env=self.env(FAKE_PARTIAL="%PDF-1.4 half", FAKE_RC="1"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("PDF 생성 실패", r.stderr)
        self.assertEqual((self.dir / "r.pdf").read_bytes(), b"%PDF-old")
        self.assertEqual(self.leftovers(), [])

    def test_render_exit_zero_but_not_pdf_is_failure(self):
        rep = self.write("r.html", GOOD_REPORT)
        (self.dir / "r.pdf").write_bytes(b"%PDF-old")
        for partial in ["", "<html>error page</html>"]:   # 빈 파일 / PDF가 아닌 파일
            with self.subTest(partial=partial):
                r = run_tool("render", str(rep), env=self.env(FAKE_PARTIAL=partial))
                self.assertEqual(r.returncode, 2)
                self.assertEqual((self.dir / "r.pdf").read_bytes(), b"%PDF-old")
                self.assertEqual(self.leftovers(), [])

    def test_render_leftover_temp_with_old_name_is_not_trusted(self):
        (self.dir / ".report_render_r.pdf").write_bytes(b"%PDF-crashed")
        r = run_tool("render", str(self.write("r.html", GOOD_REPORT)), env=self.env())
        self.assertEqual(r.returncode, 2)
        self.assertFalse((self.dir / "r.pdf").exists())
        self.assertEqual((self.dir / ".report_render_r.pdf").read_bytes(), b"%PDF-crashed")   # 남의 파일은 안 지운다

    def test_concurrent_renders_of_same_pdf_both_succeed(self):
        rep = self.write("r.html", GOOD_REPORT)
        procs = []
        for tag in ("A", "B"):
            e = {k: v for k, v in os.environ.items() if k != "REPORT_BROWSER"}
            e.update(self.env(FAKE_PDF="1", FAKE_TAG=tag, FAKE_SLEEP="1.5"))
            procs.append(subprocess.Popen([sys.executable, "-I", str(TOOL), "render", str(rep)], env=e,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
            import time; time.sleep(0.5)   # B가 A의 작업 중간에 시작한다
        outs = [p.communicate(timeout=60) for p in procs]
        for p, (o, err) in zip(procs, outs):
            self.assertEqual(p.returncode, 0, err)
            self.assertNotIn("Traceback", err)
        self.assertIn((self.dir / "r.pdf").read_bytes(), (b"%PDF-1.4 fake A", b"%PDF-1.4 fake B"))
        self.assertEqual(self.leftovers(), [])

    def test_render_success_replaces_stale_pdf_without_leftovers(self):
        rep = self.write("r.html", GOOD_REPORT)
        (self.dir / "r.pdf").write_bytes(b"%PDF-old")
        r = run_tool("render", str(rep), env=self.env(FAKE_PDF="1"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.dir / "r.pdf").read_bytes(), b"%PDF-1.4 fake ")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir() if p.name.startswith(".report_render_")), [])

    def test_render_missing_output_dir_exits_two_without_traceback(self):
        rep = self.write("r.html", GOOD_REPORT)
        out = self.dir / "없는폴더" / "x.pdf"
        r = run_tool("render", str(rep), "--pdf", str(out), env=self.env(FAKE_PDF="1"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("PDF 생성 실패", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertFalse(self.log.exists(), "폴더가 없으면 브라우저를 띄우지 않는다")
        self.assertFalse((self.dir / "없는폴더").exists())

    def test_render_failure_exits_two(self):
        r = run_tool("render", str(self.write("r.html", GOOD_REPORT)), env=self.env())
        self.assertEqual(r.returncode, 2)
        self.assertIn("PDF 생성 실패", r.stderr)

    def test_render_without_pdftoppm_skips_png_with_hint(self):
        empty = self.dir / "emptybin"; empty.mkdir()
        r = run_tool("render", str(self.write("r.html", GOOD_REPORT)), "--png", str(self.dir / "png"),
                     env=self.env(FAKE_PDF="1", PATH=str(empty)))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("pdftoppm이 없어", r.stderr)
        self.assertFalse((self.dir / "png").exists())


# ── 브라우저가 없을 때 ──────────────────────────────────────
class NoBrowser(TmpCase):
    def test_chrome_exits_with_actionable_message(self):
        saved = rt.CHROME_CANDIDATES
        rt.CHROME_CANDIDATES = ["", str(self.dir / "nope")]
        try:
            with self.assertRaises(SystemExit) as cm:
                rt.chrome()
        finally:
            rt.CHROME_CANDIDATES = saved
        msg = str(cm.exception.code)
        self.assertIn("Chrome/Chromium", msg)
        self.assertIn("REPORT_BROWSER", msg)       # 해결 방법(환경 변수)을 알려 준다

    def test_cli_check_and_render_fail_cleanly(self):
        # REPORT_BROWSER가 없는 파일을 가리켜도, 이 기계에 진짜 브라우저가 없으면 같은 메시지가 나온다.
        # 진짜 브라우저가 있는 기계에서는 이 검사를 건너뛴다(위 단위 검사가 같은 코드를 본다).
        if REAL_CHROME:
            self.skipTest("이 기계에는 Chrome이 있다")
        rep = self.write("r.html", GOOD_REPORT)
        for cmd in ("check", "render"):
            r = run_tool(cmd, str(rep), env={"REPORT_BROWSER": str(self.dir / "nope")})
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("REPORT_BROWSER", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_report_browser_env_has_priority(self):
        self.assertEqual(rt.CHROME_CANDIDATES[0], os.environ.get("REPORT_BROWSER", ""))
        fb = self.dir / "fb"; fb.write_text("#!/bin/sh\n"); fb.chmod(0o755)
        saved = rt.CHROME_CANDIDATES
        rt.CHROME_CANDIDATES = [str(fb), "/bin/sh"]
        try:
            self.assertEqual(rt.chrome(), str(fb))
        finally:
            rt.CHROME_CANDIDATES = saved


# ── 진짜 Chrome: 측정 기준 ──────────────────────────────────
PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
 body {{ margin: 0; }}
 .page {{ position: relative; width: 600px; height: 1000px; overflow: hidden; }}
 .foot {{ position: absolute; left: 0; right: 0; bottom: 0; height: 20px; }}
 p {{ margin: 0; padding: 0; font: {fs}px monospace; width: {w}ch; }}
 {css}
</style></head><body>
<section class="page">{body}<div class="foot">foot</div></section>
</body></html>"""


def page(body: str, fs=10, w=100, css="") -> str:
    return PAGE.format(body=body, fs=fs, w=w, css=css)


def para(tail: int, line1: int, extra_attr="") -> str:
    """첫 줄은 line1글자 낱말, 마지막 줄은 정확히 tail글자인 두 줄 문단(고정폭 글꼴)."""
    return f"<p{extra_attr}>{'x' * line1} {'y' * tail}</p>"


@needs_chrome
class RealChrome(TmpCase):
    def check(self, body, **kw):
        rep = self.write("r.html", page(body, **kw))
        r = run_tool("check", str(rep))
        return r

    def assertClean(self, r):
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def assertOrphan(self, r, n=1):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(f"[짧은 꼬리 줄] {n}건", r.stdout)

    # 넘침: 바닥글 윗선(980px)에서 4mm(≈15.12px) 여유. 내용 아래끝 964px까지 통과, 965px부터 넘침
    def test_overflow_boundary_pair(self):
        ok = self.check('<div style="height:964px"></div>')
        self.assertClean(ok)
        self.assertNotIn("<-- 넘침", ok.stdout)
        bad = self.check('<div style="height:965px"></div>')
        self.assertEqual(bad.returncode, 1, bad.stdout)
        self.assertIn("<-- 넘침", bad.stdout)

    def test_foot_content_not_counted_as_overflow(self):
        rep = self.write("r.html", page("").replace("foot</div>", '<span style="display:block;height:300px">긴 바닥글</span></div>'))
        self.assertClean(run_tool("check", str(rep)))

    def test_each_page_judged_separately(self):
        sec = lambda h: f'<section class="page"><div style="height:{h}px"></div><div class="foot">foot</div></section>'
        rep = self.write("two.html", page("").split("<section")[0] + sec(100) + sec(990) + "</body></html>")
        r = run_tool("check", str(rep))
        self.assertEqual(r.returncode, 1)
        self.assertIn("쪽 수: 2", r.stdout)
        self.assertEqual(r.stdout.count("<-- 넘침"), 1)
        self.assertRegex(r.stdout, r" 2쪽.*<-- 넘침")

    # 꼬리 줄 ① 칸 폭의 18% (폭 100ch, 글자 10px → 18글자)
    def test_orphan_18_percent_pair(self):
        self.assertOrphan(self.check(para(17, 90)))
        self.assertClean(self.check(para(19, 90)))

    # 꼬리 줄 ② 글자 4.5개 폭 (폭 20ch, 글자 20px → 7.5글자). 18%는 3.6글자라 4.5em 쪽이 이긴다
    def test_orphan_4_5_em_pair(self):
        self.assertOrphan(self.check(para(7, 15), fs=20, w=20))
        self.assertClean(self.check(para(8, 15), fs=20, w=20))

    def test_single_line_block_is_not_orphan(self):
        self.assertClean(self.check("<p>짧은 글</p>"))

    def test_br_block_is_excluded_from_orphan(self):
        self.assertClean(self.check(f"<p>{'x' * 90}<br>y</p>"))
        # <br>이 없으면 같은 모양이 적발된다
        self.assertOrphan(self.check(para(2, 99)))

    def test_pre_and_foot_text_not_checked_for_orphan(self):
        self.assertClean(self.check("<pre>" + para(2, 99, " style='white-space:normal'") + "</pre>"))
        rep = self.write("f.html", page("").replace("foot</div>", para(2, 99) + "</div>"))
        self.assertClean(run_tool("check", str(rep)))

    def test_only_innermost_block_counted_once(self):
        # li 안의 p: 바깥 li는 건너뛰고 안쪽 p만 센다 → 1건
        self.assertOrphan(self.check(f"<ul><li>{para(2, 99)}</li></ul>"), n=1)

    def test_breaks_option_lists_wrap_points(self):
        r = run_tool("check", str(self.write("r.html", page(para(30, 90)))), "--breaks")
        self.assertIn("[줄바꿈 지점] 1곳", r.stdout)
        self.assertIn(" 1쪽", r.stdout)

    def test_sentence_title_fails_real_run(self):
        rep = self.write("r.html", page("<h2>점수가 올랐다</h2>"))
        r = run_tool("check", str(rep))
        self.assertEqual(r.returncode, 1)
        self.assertIn("서술형·질문형 1건", r.stdout)
        rep2 = self.write("r2.html", page("<h2>점수 상승</h2>"))
        self.assertClean(run_tool("check", str(rep2)))


# ── 진짜 Chrome: 완성 예시와, 거기서 일부러 망가뜨린 사본 ───────
@needs_chrome
class ExampleReport(TmpCase):
    def copy_example(self) -> Path:
        dst = self.dir / "snack-drawer"
        shutil.copytree(EXAMPLE, dst)
        return dst / "report.html"

    def test_example_passes(self):
        r = run_tool("check", str(EXAMPLE / "report.html"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("쪽 수: 6", r.stdout)
        self.assertIn("[짧은 꼬리 줄] 0건", r.stdout)
        self.assertIn("서술형·질문형 0건", r.stdout)
        self.assertNotIn("<-- 넘침", r.stdout)

    def test_overflowing_copy_fails(self):
        rep = self.copy_example()
        src = rep.read_text(encoding="utf-8")
        marker = '<div class="foot"><span>간식 서랍 고갈 예측 · 예시 보고서</span><span>03</span></div>'
        self.assertEqual(src.count(marker), 1)
        rep.write_text(src.replace(marker, '<div style="height:120mm"></div>' + marker), encoding="utf-8")
        r = run_tool("check", str(rep))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertRegex(r.stdout, r" 3쪽.*<-- 넘침")
        self.assertEqual(r.stdout.count("<-- 넘침"), 1)

    def test_orphan_copy_fails(self):
        rep = self.copy_example()
        src = rep.read_text(encoding="utf-8")
        marker = '<div class="foot"><span>간식 서랍 고갈 예측 · 예시 보고서</span><span>06</span></div>'
        self.assertEqual(src.count(marker), 1)
        # 폭 40ch 안에 두 줄: 첫 줄은 꽉 차고 둘째 줄은 두 글자
        tail = f'<p style="width:40ch;font:10px monospace">{"x" * 39} yy</p>'
        rep.write_text(src.replace(marker, tail + marker), encoding="utf-8")
        r = run_tool("check", str(rep))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("[짧은 꼬리 줄] 1건", r.stdout)
        self.assertRegex(r.stdout, r" 6쪽 +\(2줄\)")

    def test_render_example_makes_pdf(self):
        rep = self.copy_example()
        rep.with_suffix(".pdf").unlink()   # 복사된 예시 PDF가 있으면 렌더 실패를 못 잡는다
        r = run_tool("render", str(rep))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pdf = rep.with_suffix(".pdf")
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
