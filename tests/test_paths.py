"""학습 경로 파이프라인 시험 (2026-12-10, 경로 요구 AC-203 · AC-220, ADR-0011).

실행: python -m unittest discover -s tests -p "test_*.py"
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import aicheck  # noqa: E402
import content_lint  # noqa: E402
import seedlib  # noqa: E402
import validate  # noqa: E402


def path(*sections):
    return {"id": "p", "title": "경로", "summary": "시험용 경로 한 줄 설명입니다.",
            "sections": [{"id": sid, "title": "마디", "terms": ids} for sid, ids in sections],
            "created_at": "2026-12-10", "updated_at": "2026-12-10"}


class CheckPaths(unittest.TestCase):
    def run_check(self, *sections, retired=()):
        return validate.check_paths({"paths": [path(*sections)]}, {"a", "b", "c", "old"}, set(retired))

    def test_ok(self):
        self.assertEqual(self.run_check(("s1", ["a", "b"]), ("s2", ["c"])), ([], []))

    def test_missing_term_is_error(self):   # AC-203
        errors, _ = self.run_check(("s1", ["a", "nope"]))
        self.assertEqual(len(errors), 1)
        self.assertIn("nope", errors[0])

    def test_same_term_twice_is_error(self):
        errors, _ = self.run_check(("s1", ["a"]), ("s2", ["a"]))
        self.assertEqual(len(errors), 1)

    def test_same_section_id_is_error(self):
        errors, _ = self.run_check(("s1", ["a"]), ("s1", ["b"]))
        self.assertEqual(len(errors), 1)

    def test_replaced_term_is_warning(self):   # AC-204: 사이트는 새 용어로 따라간다
        errors, warnings = self.run_check(("s1", ["old"]), retired=["old"])
        self.assertEqual((len(errors), len(warnings)), (0, 1))

    def test_schema_max_20(self):   # AC-202
        schema = json.loads(validate.SCHEMA_PATH.read_text(encoding="utf-8"))
        data = json.loads(validate.DATA_PATH.read_text(encoding="utf-8"))
        data["paths"] = [path(("s1", [f"t{i}" for i in range(21)]))]
        self.assertTrue(any("paths" in e for e in validate.check_schema(data, schema)))


class FileShape(unittest.TestCase):
    """경로는 파일 맨 끝(ai_checks 뒤)에 있다. AI 답 검수 · 혼동 쌍을 더해도 경로가 남아야 한다."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file = Path(self.tmp.name) / "glossary.json"
        self.file.write_text(validate.DATA_PATH.read_text(encoding="utf-8"), encoding="utf-8")
        self.saved = seedlib.PATH
        seedlib.PATH = self.file

    def tearDown(self):
        seedlib.PATH = self.saved
        self.tmp.cleanup()

    def test_aicheck_round_trip_keeps_paths(self):
        raw = self.file.read_text(encoding="utf-8")
        head, checks, tail = aicheck.split(raw)
        self.assertEqual(aicheck.join(head, checks, tail), raw)
        self.assertIn('"paths"', tail)

    def test_set_version_does_not_go_down(self):
        raw = self.file.read_text(encoding="utf-8")
        self.assertIn('"schema_version": "1.3"', aicheck.set_version(raw))

    def test_add_pair_keeps_paths(self):
        before = json.loads(self.file.read_text(encoding="utf-8"))
        pair = {"id": "x-vs-y", "a": before["terms"][0]["id"], "b": before["terms"][1]["id"],
                "difference": "시험용 차이 문장입니다. 열 글자 넘게 씁니다."}
        seedlib.add([], [pair])
        after = json.loads(self.file.read_text(encoding="utf-8"))
        self.assertEqual(after["paths"], before["paths"])
        self.assertEqual(len(after["confusable_pairs"]), len(before["confusable_pairs"]) + 1)

    def test_unknown_term_field_stops(self):   # learn_more가 말없이 빠졌던 일 (2026-12-10)
        with self.assertRaises(SystemExit):
            seedlib.term_text({"id": "x", "made_up": 1})

    # 아래 3개: 2026-12-10 코드 리뷰에서 찾은 것
    def new_path(self, pid):
        tid = json.loads(self.file.read_text(encoding="utf-8"))["terms"][0]["id"]
        return {"id": pid, "title": "시험 경로", "summary": "시험용 경로 설명입니다. 열 글자 넘게 씁니다.",
                "sections": [{"id": "s1", "title": "첫 마디", "terms": [tid]}]}

    def test_add_paths_to_empty_list(self):
        raw = self.file.read_text(encoding="utf-8")
        i = raw.index(seedlib.PATHS_ANCHOR)
        self.file.write_text(raw[:i] + ',\n  "paths": []\n}\n', encoding="utf-8")
        seedlib.add_paths([self.new_path("p1")])
        self.assertEqual([p["id"] for p in json.loads(self.file.read_text(encoding="utf-8"))["paths"]], ["p1"])

    def test_add_paths_keeps_higher_version(self):
        raw = self.file.read_text(encoding="utf-8").replace('"schema_version": "1.3"', '"schema_version": "1.4"')
        self.file.write_text(raw, encoding="utf-8")
        seedlib.add_paths([self.new_path("p2")])
        self.assertIn('"schema_version": "1.4"', self.file.read_text(encoding="utf-8"))

    def test_dates_are_not_unknown_fields(self):
        text = seedlib.term_text({"id": "x", "created_at": "2026-01-01", "updated_at": "2026-01-01"})
        self.assertIn('"created_at"', text)


class Q10(unittest.TestCase):   # AC-220
    def card(self, **kw):
        return {"id": "foundry", "term_en": "Foundry", "term_ko": "파운드리", "tags": ["palantir"], **kw}

    def rules(self, t):
        return [q for q, _ in content_lint.lint_term(t)]

    def test_palantir_without_docs(self):
        self.assertIn("Q10", self.rules(self.card()))

    def test_palantir_with_docs(self):
        t = self.card(learn_more=[{"title": "공식 문서", "url": "https://example.com", "kind": "docs"}])
        self.assertNotIn("Q10", self.rules(t))

    def test_other_tags_free(self):
        self.assertNotIn("Q10", self.rules({"id": "x", "term_en": "X", "term_ko": "엑스", "tags": ["데이터"]}))


if __name__ == "__main__":
    unittest.main()
