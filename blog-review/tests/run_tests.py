#!/usr/bin/env python3
"""표준 라이브러리 unittest. 네트워크 없음, 임시 폴더만 쓴다.   python3 -I tests/run_tests.py"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WRITE_RAW = ROOT / "scripts" / "write_raw.py"
CHECK = ROOT / "evals" / "check_outputs.py"


def load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = mod
    sys.dont_write_bytecode = True
    spec.loader.exec_module(mod)
    return mod


wr = load(WRITE_RAW)
check = load(CHECK)

RID = "2026-03-14-acme-websocket-chat"


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        (self.dir / "reviews").mkdir()
        self.review = self.dir / "reviews" / f"{RID}.md"
        self.write_review(f"---\ndate: 2026-03-14\nraw: ../raw/{RID}.jsonl\n---\n# 노트\n")
        self.output = self.dir / "raw" / f"{RID}.jsonl"

    def write_review(self, text: str):
        self.review.write_text(text, encoding="utf-8")

    def run_cli(self, manifest, review=None, output=None):
        inp = self.dir / "manifest.json"
        inp.write_text(
            manifest if isinstance(manifest, str) else json.dumps(manifest, ensure_ascii=False),
            encoding="utf-8",
        )
        return subprocess.run(
            [sys.executable, "-I", str(WRITE_RAW), "--review", str(review or self.review),
             "--input", str(inp), "--output", str(output or self.output)],
            capture_output=True, text=True,
        )

    def lines(self, path=None):
        text = (path or self.output).read_text(encoding="utf-8")
        return [json.loads(l) for l in text.splitlines()]


def entry(text="원문", kinds=("thought",), **extra):
    e = {"kinds": list(kinds), "text": text, "redacted": False}
    e.update(extra)
    return e


def manifest(*entries, rid=RID):
    return {"review_id": rid, "entries": list(entries)}


class TestWriteRawContent(Base):
    def test_text_saved_verbatim(self):
        text = "웹소켓은 tcp 대신 쓰는거 아님?  \n\n  오타 그대로ㅋㅋ\t탭도\n  끝 공백  "
        r = self.run_cli(manifest(entry(text)))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.lines()[0]["text"], text)

    def test_korean_not_escaped_and_compact(self):
        self.run_cli(manifest(entry("한글 😀")))
        raw = self.output.read_text(encoding="utf-8")
        self.assertIn("한글 😀", raw)
        self.assertNotIn("\\u", raw)
        self.assertNotIn('": ', raw)  # 구분자 공백 없음
        self.assertNotIn(", ", raw.replace("한글 😀", ""))

    def test_newline_in_text_stays_one_line_record(self):
        self.run_cli(manifest(entry("첫줄\n둘째줄\r\n셋째줄")))
        raw = self.output.read_text(encoding="utf-8")
        self.assertEqual(len(raw.splitlines()), 1)
        self.assertEqual(self.lines()[0]["text"], "첫줄\n둘째줄\r\n셋째줄")

    def test_order_sequence_and_fields(self):
        r = self.run_cli(manifest(
            entry("일", ("source",)), entry("이", ("understanding", "question")), entry("삼")))
        self.assertEqual(r.returncode, 0, r.stderr)
        recs = self.lines()
        self.assertEqual([x["sequence"] for x in recs], [1, 2, 3])
        self.assertEqual([x["text"] for x in recs], ["일", "이", "삼"])
        self.assertEqual(recs[1]["kinds"], ["understanding", "question"])
        self.assertEqual(recs[0]["schema_version"], 1)
        self.assertEqual(recs[0]["review_id"], RID)
        self.assertEqual(recs[0]["redacted"], False)
        self.assertEqual(set(recs[0]), {"schema_version", "review_id", "sequence", "kinds", "text", "redacted"})
        self.assertRegex(r.stdout, r"^wrote 3 raw entries to ")

    def test_redacted_entry_keeps_types(self):
        e = entry("토큰은 [REDACTED: credential] 입니다", redacted=True, redaction_types=["credential"])
        self.assertEqual(self.run_cli(manifest(e)).returncode, 0)
        rec = self.lines()[0]
        self.assertTrue(rec["redacted"])
        self.assertEqual(rec["redaction_types"], ["credential"])
        self.assertEqual(set(rec), {"schema_version", "review_id", "sequence", "kinds", "text",
                                    "redacted", "redaction_types"})

    def test_no_temp_file_left_behind(self):
        self.run_cli(manifest(entry()))
        self.assertEqual([p.name for p in self.output.parent.iterdir()], [self.output.name])

    def test_creates_raw_dir_when_missing(self):
        self.assertFalse(self.output.parent.exists())
        self.assertEqual(self.run_cli(manifest(entry())).returncode, 0)
        self.assertTrue(self.output.is_file())


class TestWriteRawNoOverwrite(Base):
    """이어 쓰기: 이미 있는 raw는 덮어쓰지도 이어 붙이지도 않고 거부한다."""

    def test_existing_raw_refused_and_untouched(self):
        self.assertEqual(self.run_cli(manifest(entry("첫 저장"))).returncode, 0)
        before = self.output.read_bytes()
        r = self.run_cli(manifest(entry("두 번째")))
        self.assertEqual(r.returncode, 1)
        self.assertIn("overwrite", r.stderr)
        self.assertEqual(self.output.read_bytes(), before)

    def test_race_after_precheck_still_refused(self):
        # 사전 검사는 통과했는데 발행 직전에 파일이 생긴 경우: 하드링크가 막는다
        self.output.parent.mkdir()
        self.output.write_text("남의 파일\n", encoding="utf-8")
        with self.assertRaises(wr.RawDataError):
            wr.write_jsonl_atomically(self.output, [{"a": 1}])
        self.assertEqual(self.output.read_text(encoding="utf-8"), "남의 파일\n")
        self.assertEqual(len(list(self.output.parent.iterdir())), 1)


class TestWriteRawPaths(Base):
    def test_review_must_exist(self):
        self.review.unlink()
        self.assertEqual(self.run_cli(manifest(entry())).returncode, 1)

    def test_review_must_be_markdown(self):
        txt = self.dir / "reviews" / f"{RID}.txt"
        txt.write_text(self.review.read_text(encoding="utf-8"), encoding="utf-8")
        self.assertEqual(self.run_cli(manifest(entry()), review=txt).returncode, 1)

    def test_review_name_must_match_id(self):
        other = self.dir / "reviews" / "2026-03-14-acme-other.md"
        other.write_text(self.review.read_text(encoding="utf-8"), encoding="utf-8")
        r = self.run_cli(manifest(entry()), review=other)
        self.assertEqual(r.returncode, 1)
        self.assertIn("does not match", r.stderr)

    def test_output_name_must_match_id(self):
        r = self.run_cli(manifest(entry()), output=self.dir / "raw" / "wrong.jsonl")
        self.assertEqual(r.returncode, 1)
        self.assertIn("<review_id>.jsonl", r.stderr)

    def test_output_must_be_jsonl(self):
        r = self.run_cli(manifest(entry()), output=self.dir / "raw" / f"{RID}.json")
        self.assertEqual(r.returncode, 1)

    def test_output_dir_must_be_named_raw(self):
        r = self.run_cli(manifest(entry()), output=self.dir / "data" / f"{RID}.jsonl")
        self.assertEqual(r.returncode, 1)
        self.assertIn("named raw", r.stderr)

    def test_frontmatter_raw_must_match(self):
        for bad in (
            f"---\ndate: x\nraw: ../raw/other.jsonl\n---\n",
            f"---\ndate: x\n---\n# 없음\n",
            f"---\nraw: ../raw/{RID}.jsonl\nraw: ../raw/{RID}.jsonl\n---\n",  # 중복
            f"raw: ../raw/{RID}.jsonl\n# frontmatter 아님\n",
            f"---\nraw: raw/{RID}.jsonl\n---\n",  # 형제 경로 아님
        ):
            with self.subTest(bad=bad):
                self.write_review(bad)
                r = self.run_cli(manifest(entry()))
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertFalse(self.output.exists())

    def test_frontmatter_raw_with_trailing_comment_ok(self):
        self.write_review(f"---\nraw: ../raw/{RID}.jsonl  # 원문\n---\n")
        self.assertEqual(self.run_cli(manifest(entry())).returncode, 0)


class TestReviewId(Base):
    def test_good_ids(self):
        for rid in ("2026-03-14-a", "2026-03-14-acme-ws-2", "2026-12-31-x9"):
            with self.subTest(rid=rid):
                self.assertTrue(wr.REVIEW_ID_PATTERN.fullmatch(rid))

    def test_bad_ids(self):
        for rid in ("2026-3-14-a", "2026-03-14", "2026-03-14-", "2026-03-14-A", "2026-03-14-a--b",
                    "2026-03-14-a_b", "x2026-03-14-a", "2026-03-14-a\n", "2026-03-14-한글"):
            with self.subTest(rid=rid):
                self.assertFalse(wr.REVIEW_ID_PATTERN.fullmatch(rid))

    def test_cli_rejects_bad_id(self):
        r = self.run_cli(manifest(entry(), rid="BAD"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("review_id", r.stderr)


class TestManifestShape(Base):
    def fail(self, m, needle):
        r = self.run_cli(m)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(needle, r.stderr)
        self.assertFalse(self.output.exists())

    def test_manifest_problems(self):
        self.fail("{not json", "cannot read manifest")
        self.fail("[1]", "JSON object")
        self.fail({"review_id": RID, "entries": [entry()], "extra": 1}, "unknown manifest fields")
        self.fail({"review_id": RID, "entries": []}, "non-empty array")
        self.fail({"review_id": RID}, "non-empty array")
        self.fail({"review_id": RID, "entries": "x"}, "non-empty array")

    def test_missing_manifest_file(self):
        r = subprocess.run(
            [sys.executable, "-I", str(WRITE_RAW), "--review", str(self.review),
             "--input", str(self.dir / "none.json"), "--output", str(self.output)],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("does not exist", r.stderr)

    def test_entry_problems(self):
        self.fail(manifest("문자열"), "must be an object")
        self.fail(manifest(entry(extra="x")), "unknown fields")
        self.fail(manifest(entry(kinds=())), "kinds must be a non-empty")
        self.fail(manifest({"text": "a", "redacted": False}), "kinds must be a non-empty")
        self.fail(manifest(entry(kinds=("thought", "thought"))), "duplicates")
        self.fail(manifest(entry(kinds=("opinion",))), "invalid values")
        self.fail(manifest({"kinds": [1], "text": "a", "redacted": False}), "only strings")
        self.fail(manifest(entry(text="")), "text must be a non-empty")
        self.fail(manifest(entry(text="  \n\t ")), "text must be a non-empty")
        self.fail(manifest({"kinds": ["thought"], "text": 5, "redacted": False}), "text must be")
        self.fail(manifest({"kinds": ["thought"], "text": "a"}), "redacted must be")
        self.fail(manifest({"kinds": ["thought"], "text": "a", "redacted": "no"}), "redacted must be")

    def test_all_allowed_kinds_accepted(self):
        r = self.run_cli(manifest(entry(kinds=sorted(wr.ALLOWED_KINDS))))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(wr.ALLOWED_KINDS, {"source", "understanding", "thought", "question", "request"})

    def test_whitespace_only_edges_kept_when_text_has_content(self):
        self.assertEqual(self.run_cli(manifest(entry("  가  "))).returncode, 0)
        self.assertEqual(self.lines()[0]["text"], "  가  ")

    def test_redaction_consistency(self):
        marker = "값 [REDACTED: credential]"
        self.fail(manifest(entry(marker, redacted=True)), "redaction_types must be a non-empty")
        self.fail(manifest(entry(marker, redacted=True, redaction_types=[])), "non-empty")
        self.fail(manifest(entry(marker, redacted=True, redaction_types=[" "])), "non-empty")
        self.fail(manifest(entry(marker, redacted=True, redaction_types=["a", "a"])), "duplicates")
        self.fail(manifest(entry("마커 없음", redacted=True, redaction_types=["credential"])), "marker")
        self.fail(manifest(entry("평문", redaction_types=["credential"])), "only allowed when redacted")


class TestSecretDetection(Base):
    HITS = {
        "private key": "-----BEGIN RSA PRIVATE KEY-----",
        "AWS access key": "AKIA" + "A" * 16,
        "GitHub token": "ghp_" + "a" * 20,
        "OpenAI-style key": "sk-" + "a" * 20,
        "named credential": "password = hunter2hunter2",
    }

    def test_each_pattern_detected(self):
        for label, text in self.HITS.items():
            with self.subTest(label=label):
                self.assertEqual(wr.find_secret(f"앞 {text} 뒤"), label)

    def test_length_boundaries_just_in_and_out(self):
        self.assertIsNone(wr.find_secret("AKIA" + "A" * 15))
        self.assertIsNotNone(wr.find_secret("AKIA" + "A" * 16))
        self.assertIsNone(wr.find_secret("ghp_" + "a" * 19))
        self.assertIsNotNone(wr.find_secret("ghp_" + "a" * 20))
        self.assertIsNone(wr.find_secret("sk-" + "a" * 19))
        self.assertIsNotNone(wr.find_secret("sk-" + "a" * 20))
        self.assertIsNone(wr.find_secret("password=" + "a" * 11))
        self.assertIsNotNone(wr.find_secret("password=" + "a" * 12))

    def test_innocent_text_passes(self):
        for t in ("password 정책을 바꿨다", "sk-short", "api key를 환경변수로 뺀다", "토큰 만료 시간"):
            with self.subTest(t=t):
                self.assertIsNone(wr.find_secret(t))

    def test_redaction_marker_hides_only_marker(self):
        self.assertIsNone(wr.find_secret("[REDACTED: password=hunter2hunter2]"))
        self.assertEqual(wr.find_secret("[REDACTED: credential] 그리고 " + "sk-" + "a" * 20), "OpenAI-style key")

    def test_cli_rejects_secret_and_writes_nothing(self):
        r = self.run_cli(manifest(entry("키는 " + "sk-" + "a" * 20 + " 이다")))
        self.assertEqual(r.returncode, 1)
        self.assertIn("possible OpenAI-style key", r.stderr)
        self.assertFalse(self.output.exists())

    def test_secret_after_valid_entries_writes_nothing(self):
        r = self.run_cli(manifest(entry("정상"), entry("ghp_" + "a" * 20)))
        self.assertEqual(r.returncode, 1)
        self.assertFalse(self.output.exists())
        self.assertFalse(self.output.parent.exists() and any(self.output.parent.iterdir()))


class TestCheckOutputs(unittest.TestCase):
    """evals/check_outputs.py — 끝났을 때 노트·개념·raw 세 가지가 남았는지 구조만 본다."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = Path(self._tmp.name)
        for sub in ("reviews", "raw", "concepts"):
            (self.d / sub).mkdir()
        (self.d / "reviews" / f"{RID}.md").write_text(
            f"---\ndate: 2026-03-14\nraw: ../raw/{RID}.jsonl\n---\n# 노트\n", encoding="utf-8")
        rec = {"schema_version": 1, "review_id": RID, "sequence": 1,
               "kinds": ["thought"], "text": "x", "redacted": False}
        (self.d / "raw" / f"{RID}.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
        (self.d / "concepts" / "websocket.md").write_text("# WebSocket\n", encoding="utf-8")
        (self.d / "concepts" / "README.md").write_text("- [WebSocket](websocket.md)\n", encoding="utf-8")

    def errors(self):
        return check.check(self.d, RID)

    def test_complete_output_passes(self):
        self.assertEqual(self.errors(), [])

    def test_missing_note(self):
        (self.d / "reviews" / f"{RID}.md").unlink()
        self.assertTrue(self.errors())

    def test_missing_raw(self):
        (self.d / "raw" / f"{RID}.jsonl").unlink()
        self.assertTrue(self.errors())

    def test_empty_raw(self):
        (self.d / "raw" / f"{RID}.jsonl").write_text("", encoding="utf-8")
        self.assertTrue(self.errors())

    def test_raw_line_not_json(self):
        (self.d / "raw" / f"{RID}.jsonl").write_text("{broken\n", encoding="utf-8")
        self.assertTrue(self.errors())

    def test_raw_wrong_review_id_or_sequence(self):
        p = self.d / "raw" / f"{RID}.jsonl"
        good = json.loads(p.read_text(encoding="utf-8"))
        for patch in ({"review_id": "2026-03-14-other"}, {"sequence": 2}, {"schema_version": 2}):
            with self.subTest(patch=patch):
                p.write_text(json.dumps({**good, **patch}) + "\n", encoding="utf-8")
                self.assertTrue(self.errors())

    def test_raw_missing_required_fields(self):
        p = self.d / "raw" / f"{RID}.jsonl"
        good = json.loads(p.read_text(encoding="utf-8"))
        for drop in ("kinds", "text", "redacted"):
            with self.subTest(drop=drop):
                rec = {k: v for k, v in good.items() if k != drop}
                p.write_text(json.dumps(rec) + "\n", encoding="utf-8")
                self.assertTrue(self.errors())
        for patch in ({"kinds": []}, {"text": "  "}, {"redacted": "no"}):
            with self.subTest(patch=patch):
                p.write_text(json.dumps({**good, **patch}) + "\n", encoding="utf-8")
                self.assertTrue(self.errors())

    def test_index_must_link_exact_file(self):
        idx = self.d / "concepts" / "README.md"
        idx.write_text("- [WebSocket](old-websocket.md)\n", encoding="utf-8")
        self.assertTrue(self.errors())
        idx.write_text("- [WebSocket](websocket.md.bak)\n- websocket.md 라고만 적음\n", encoding="utf-8")
        self.assertTrue(self.errors())
        idx.write_text("- [WebSocket](./websocket.md)\n", encoding="utf-8")
        self.assertEqual(self.errors(), [])

    def test_index_link_with_fragment_or_title_ok(self):
        idx = self.d / "concepts" / "README.md"
        for link in ("[W](websocket.md#websocket)", '[W](websocket.md "설명")',
                     "[W](<websocket.md>)", '[W](websocket.md#x "설명")'):
            with self.subTest(link=link):
                idx.write_text(f"- {link}\n", encoding="utf-8")
                self.assertEqual(self.errors(), [])
        for link in ("[W](old-websocket.md#websocket)", '[W](old-websocket.md "websocket.md")'):
            with self.subTest(link=link):
                idx.write_text(f"- {link}\n", encoding="utf-8")
                self.assertTrue(self.errors())

    def test_frontmatter_raw_mismatch(self):
        (self.d / "reviews" / f"{RID}.md").write_text(
            "---\nraw: ../raw/other.jsonl\n---\n", encoding="utf-8")
        self.assertTrue(self.errors())

    def test_no_concept_files(self):
        (self.d / "concepts" / "websocket.md").unlink()
        self.assertTrue(self.errors())

    def test_concept_not_listed_in_index(self):
        (self.d / "concepts" / "README.md").write_text("비어 있음\n", encoding="utf-8")
        self.assertTrue(self.errors())

    def test_missing_concepts_index(self):
        (self.d / "concepts" / "README.md").unlink()
        self.assertTrue(self.errors())

    def test_cli_exit_codes(self):
        run = lambda: subprocess.run(
            [sys.executable, "-I", str(CHECK), str(self.d), RID], capture_output=True, text=True)
        self.assertEqual(run().returncode, 0)
        (self.d / "raw" / f"{RID}.jsonl").unlink()
        r = run()
        self.assertEqual(r.returncode, 1)
        self.assertIn("raw", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=1)
