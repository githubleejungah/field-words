"""콘텐츠 품질 검사 시험 (pipeline/content_lint.py, 가이드 10절).

실행: python -m unittest discover -s tests -p "test_*.py"
"""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import content_lint  # noqa: E402

GOOD = {
    "id": "webhook", "term_en": "Webhook", "term_ko": "웹훅", "aliases": ["웹 훅", "콜백 URL"],
    "definition": "어떤 일이 끝나면 상대가 먼저 알려 주도록 주소를 등록해 두는 방식입니다. 계속 물어보지 않아도 됩니다.",
    "analogy": "택배 기사님이 도착하면 초인종을 눌러 주는 것.",
    "pitfall": "같은 알림이 두 번 올 수 있습니다. 확인하지 않으면 결제가 두 번 처리됩니다.",
    "interview_q": "폴링과 웹훅은 어떻게 다른가요?",
    "interview_a": "폴링은 우리가 계속 묻는 방식이고, 웹훅은 상대가 먼저 알려 주는 방식입니다. 웹훅은 요청 수가 줄어듭니다. 대신 중복 알림을 처리해야 합니다.",
    "examples": [
        {"context": "meeting", "sentence": "결제 완료는 웹훅으로 받으면 주문 상태가 바로 바뀝니다."},
        {"context": "review", "sentence": "웹훅 중복 알림 처리가 빠져 있어요. 확인 코드를 추가해 주세요."},
        {"context": "field", "sentence": "쇼핑몰은 결제 회사의 웹훅을 받아 주문 상태를 바꿉니다."},
    ],
    "tags": ["연동"], "related": ["polling", "api"],
}


def rules(t):
    return [q for q, _ in content_lint.lint_term(t)]


def changed(**over):
    t = copy.deepcopy(GOOD)
    t.update(over)
    return t


class ContentLintTest(unittest.TestCase):
    def test_good_card_passes(self):
        self.assertEqual(rules(GOOD), [])

    def test_q1_forbidden_words_in_examples_and_text(self):
        t = changed(examples=GOOD["examples"][:2] + [{"context": "field", "sentence": "3주차 강의에서 웹훅을 배웠습니다."}])
        self.assertIn("Q1", rules(t))
        self.assertIn("Q1", rules(changed(interview_a="웹훅은 수강생 의견을 받을 때 씁니다. 중복을 처리합니다.")))

    def test_q1_allows_parking_word(self):
        t = changed(analogy="주차장 차단기가 차가 오면 알려 주는 것.")
        self.assertNotIn("Q1", rules(t))

    def test_q2_needs_two_scenes_and_no_duplicates(self):
        ex = [{"context": "meeting", "sentence": "웹훅으로 받겠습니다."}, {"context": "field", "sentence": "웹훅을 받습니다."}]
        self.assertIn("Q2", rules(changed(examples=ex)))
        dup = GOOD["examples"] + [{"context": "review", "sentence": "웹훅 주소가 틀렸어요."}]
        self.assertIn("Q2", rules(changed(examples=dup)))

    def test_q3_error_only_when_no_example_names_the_term(self):
        ex = [{"context": "meeting", "sentence": "결제가 끝나면 상대가 알려 주게 하겠습니다."},
              {"context": "review", "sentence": "중복 알림 처리가 빠져 있어요."}]
        self.assertIn("Q3", rules(changed(examples=ex)))
        one_missing = GOOD["examples"][:2] + [{"context": "field", "sentence": "쇼핑몰은 결제 알림을 받아 주문을 바꿉니다."}]
        r = rules(changed(examples=one_missing))
        self.assertNotIn("Q3", r)
        self.assertIn("W2", r)

    def test_q3_matches_alias_and_particles(self):
        ex = [{"context": "meeting", "sentence": "콜백 URL로 받겠습니다."}, {"context": "review", "sentence": "웹 훅이 빠졌어요."}]
        self.assertNotIn("Q3", rules(changed(examples=ex)))

    def test_q4_banmal_ending(self):
        self.assertIn("Q4", rules(changed(definition="상대가 먼저 알려 주는 방식이다.")))
        self.assertNotIn("Q4", rules(changed(definition="상대가 먼저 알려 주는 방식입니다.")))

    def test_q5_interview_answer_length(self):
        self.assertIn("Q5", rules(changed(interview_a="웹훅은 상대가 알려 주는 방식입니다.")))
        long = " ".join(["웹훅은 좋습니다."] * 5)
        self.assertIn("Q5", rules(changed(interview_a=long)))

    def test_q6_empty_fields(self):
        self.assertIn("Q6", rules(changed(analogy="")))

    def test_q7_links(self):
        self.assertIn("Q7", rules(changed(related=["polling"])))
        self.assertIn("Q7", rules(changed(tags=[])))

    def test_q8_expansion_needs_korean(self):
        self.assertIn("Q8", rules(changed(expansion="Web Hook")))
        self.assertNotIn("Q8", rules(changed(expansion="Web Hook", expansion_ko="웹(Web) 갈고리(Hook) → 웹훅")))

    def test_q11_app_experience_in_interview(self):
        self.assertIn("Q11", rules(changed(interview_a="웹훅은 상대가 알려 주는 방식입니다. 학습 앱에서도 썼습니다.")))
        self.assertIn("Q11", rules(changed(interview_q="필드워드에서 웹훅을 왜 썼나요?")))
        ex = GOOD["examples"][:1] + [{"context": "interview", "sentence": "학습 앱에 웹훅을 붙였습니다."}] + GOOD["examples"][2:]
        self.assertIn("Q11", rules(changed(examples=ex)))
        # 현장에선(field) 예문은 이 앱을 실제 예로 들 수 있다
        field = GOOD["examples"][:2] + [{"context": "field", "sentence": "필드워드도 웹훅 대신 폴링을 씁니다."}]
        self.assertNotIn("Q11", rules(changed(examples=field)))

    def test_w1_field_is_only_warning(self):
        t = changed(examples=GOOD["examples"][:2])
        self.assertEqual(rules(t), ["W1"])
        self.assertEqual(content_lint.LEVEL["W1"], "경고")

    def test_lint_terms_skips_replaced_cards(self):
        old = changed(analogy="", replaced_by="webhook-v2")
        self.assertEqual(content_lint.lint_terms([old]), [])

    # ----- Q9 이름 겹침 (2026-12-09) -----
    def q9(self, new, others):
        return [r for r in content_lint.lint_terms([new], others) if r[1] == "Q9"]

    def test_q9_alias_equal_to_other_card_name_is_error(self):
        polling = {"id": "polling", "term_en": "Polling", "term_ko": "폴링", "aliases": []}
        rows = self.q9(changed(aliases=["폴 링"]), [polling])   # 띄어쓰기는 무시
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][2], "오류")
        self.assertIn("polling", rows[0][3])

    def test_q9_ignores_case_and_alias_to_alias(self):
        other = {"id": "callback", "term_en": "Callback", "term_ko": "콜백", "aliases": ["콜백 url"]}
        self.assertEqual(len(self.q9(GOOD, [other])), 1)          # '콜백 URL' = '콜백 url'

    def test_q9_no_overlap_passes(self):
        other = {"id": "polling", "term_en": "Polling", "term_ko": "폴링", "aliases": ["주기적 확인"]}
        self.assertEqual(self.q9(GOOD, [other]), [])

    def test_q9_skips_itself_and_replaced_cards(self):
        old = {"id": "web-hook", "term_en": "Webhook", "term_ko": "웹훅", "aliases": [], "replaced_by": "webhook"}
        self.assertEqual(self.q9(GOOD, [GOOD, old]), [])

    def test_q9_checks_cards_in_same_batch(self):
        twin = changed(id="webhook-2", term_en="Web Hook 2", term_ko="웹훅 2", aliases=["콜백 URL"])
        rows = [r for r in content_lint.lint_terms([GOOD, twin], []) if r[1] == "Q9"]
        self.assertEqual({r[0] for r in rows}, {"webhook", "webhook-2"})

    def test_q9_off_without_others(self):
        self.assertNotIn("Q9", rules(GOOD))


if __name__ == "__main__":
    unittest.main()
