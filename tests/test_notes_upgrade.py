"""Regression checks for fuller notes, detail controls and complete exports."""

import copy
import unittest

from smartstudy.exports import plan_to_html, plan_to_markdown
from smartstudy.notes import build_notes
from test_engine import topic


def rich_topic():
    value = topic("normalization", name="Normalization")
    value["aliases"] = ["normal forms", "database normalization"]
    value["explanations"] = [
        {"heading": "Reason from dependencies", "body": "Define a relation and its business rules first. A functional dependency X -> Y says that any two legal rows agreeing on X also agree on Y. It describes all valid data, not just the current sample. Candidate keys are minimal sets that determine every attribute, while a superkey may contain extra attributes. Find every candidate key before judging a normal form, because prime attributes belong to at least one candidate key."},
        {"heading": "Separate the normal forms", "body": "First normal form requires atomic attribute values in the chosen relational model. Second normal form additionally removes a non-prime attribute's dependence on a proper subset of a candidate key. Third normal form requires a superkey determinant or a prime dependent attribute for each nontrivial dependency with one attribute on the right. Boyce-Codd normal form requires the determinant to be a superkey. A relation can therefore satisfy third normal form while failing the stronger Boyce-Codd condition."},
        {"heading": "Check the decomposition", "body": "Splitting a relation is useful only when the new tables still represent the original information. A lossless decomposition allows a natural join to recover the original relation without producing spurious rows. Dependency preservation is a different property: the original dependencies can be enforced by checking the resulting relations separately. A decomposition into Boyce-Codd normal form can be lossless without preserving every dependency. State the functional dependencies, check the join property, and explain any enforcement trade-off before accepting a decomposition."},
    ]
    value["worked_example"] = {
        "problem": "Enrollment(Student, Course, Instructor) has candidate key (Student, Course), and each course is taught by exactly one instructor. Remove the partial dependency without losing which student takes which course.",
        "steps": [
            "Record Course -> Instructor. Course is a proper subset of the composite key, and Instructor is not a prime attribute.",
            "Create Teaching(Course, Instructor), where Course is the key. Store each course's instructor once in this relation.",
            "Keep Enrollment(Student, Course). Join it with Teaching on Course to recover each student's original course and instructor information.",
        ],
        "answer": "Use Enrollment(Student, Course) and Teaching(Course, Instructor). The stated dependency is represented directly in Teaching, and the decomposition is lossless under that dependency.",
    }
    value["common_mistakes"] = [
        "Do not infer a functional dependency merely because two columns happen to agree in a small sample; use the application's business rules.",
        "Do not check only the chosen primary key when evaluating partial dependencies or prime attributes; other candidate keys also matter.",
        "Do not assume that fewer repeated values prove a decomposition is correct; check lossless joining and dependency enforcement separately.",
    ]
    value["practice_questions"] = [
        {"question": "In Enrollment(Student, Course, Instructor), suppose the only candidate key is (Student, Course) and Course determines Instructor. Why is the relation not in second normal form?", "answer": "Instructor is a non-prime attribute, and it depends on Course, which is a proper subset of the composite candidate key. That is a partial dependency. Move Course and Instructor into a relation keyed by Course while preserving the student-course enrollment relation."},
        {"question": "A designer says that every lossless decomposition also preserves all functional dependencies. Is this statement correct, and what does each property mean?", "answer": "The statement is false. Losslessness concerns recovering exactly the original information through a join. Dependency preservation concerns enforcing the original dependencies by checking the decomposed tables separately. These properties must be checked independently; a lossless decomposition may require joins to enforce an original dependency."},
        {"question": "Why can a relation satisfy third normal form but fail Boyce-Codd normal form, even when it already has no obvious partial dependencies?", "answer": "Third normal form permits a nontrivial dependency with a non-superkey determinant when the right-hand attribute is prime. Boyce-Codd normal form has no such exception. Evaluate the actual candidate keys and dependencies rather than relying on whether repeated values look suspicious."},
    ]
    value["recap"] = [
        "Find the business-rule dependencies and all candidate keys before assigning a normal form.",
        "Normal-form tests and decomposition tests answer different questions, so both need explicit justification.",
        "A correct solution names the resulting relations and explains losslessness and dependency handling.",
    ]
    value["formulas"] = [{"label": "Dependency test", "expression": "t1[X] = t2[X]  =>  t1[Y] = t2[Y]", "explanation": "This must hold for every pair of rows in every legal relation instance satisfying X -> Y, not only for the displayed sample."}]
    return value


def plan_with(notes):
    return {
        "subject_code": "DBMS", "budget_minutes": 30, "allocated_minutes": 30,
        "remaining_minutes": 0, "created_at": "2026-11-29T12:00:00+00:00",
        "items": [{"sequence": 1, "topic_id": "normalization", "name": "Normalization", "minutes": 30, "depth": "Core revision", "reason": "Study the selected topic.", "notes": notes}],
        "deferred": [], "assumptions": ["Confidence is self-reported."], "references": [],
    }


class RichNotesTests(unittest.TestCase):
    def test_auto_tiers_offer_complete_material_at_useful_lengths(self):
        value = rich_topic()
        packs = [build_notes(value, minutes, 2) for minutes in (5, 12, 30)]
        for pack, (minimum, maximum) in zip(packs, [(150, 250), (300, 450), (450, 650)]):
            self.assertGreaterEqual(pack["word_count"], minimum)
            self.assertLessEqual(pack["word_count"], maximum)
            self.assertEqual(pack["worked_example"], value["worked_example"])
            self.assertTrue(pack["explanations"])
            self.assertEqual(pack["example"], "")
            for formula in pack["formulas"]:
                self.assertIn(formula, value["formulas"])
        self.assertLess(packs[0]["word_count"], packs[1]["word_count"])
        self.assertLess(packs[1]["word_count"], packs[2]["word_count"])

    def test_explicit_detailed_keeps_every_structured_section_at_short_time(self):
        value = rich_topic()
        detailed = build_notes(value, 3, 2, detail_level="detailed")
        quick = build_notes(value, 120, 2, detail_level="quick")
        for key in ("explanations", "worked_example", "common_mistakes", "practice_questions", "recap", "formulas"):
            self.assertEqual(detailed[key], value[key])
        self.assertEqual(detailed["check_question"], "")
        self.assertEqual(detailed["check_answer"], "")
        self.assertIn("extra reading and practice may need more time", detailed["notice"])
        self.assertGreater(detailed["word_count"], quick["word_count"])
        self.assertEqual(quick["detail_level"], "quick")
        self.assertTrue(quick["worked_example"])
        self.assertEqual(detailed["content_version"], 3)
        with self.assertRaises(ValueError):
            build_notes(value, 30, 2, detail_level="invented")

    def test_word_count_includes_answers_without_legacy_duplicates(self):
        value = topic("count", name="Counting fixture")
        value.update({
            "summary": "Two words", "key_points": ["Three simple words"],
            "example": "LEGACY EXAMPLE MUST NOT COUNT", "remember": "",
            "check_question": "LEGACY QUESTION MUST NOT COUNT", "check_answer": "LEGACY ANSWER MUST NOT COUNT",
            "explanations": [{"heading": "Why", "body": "This has four words"}],
            "worked_example": {"problem": "One problem", "steps": ["First useful step", "Second clear step"], "answer": "Final answer"},
            "common_mistakes": ["Avoid this mistake"],
            "practice_questions": [{"question": "Which step", "answer": "The first step"}],
            "recap": ["Recall the rule"],
            "formulas": [{"label": "Rule", "expression": "x = y", "explanation": "Equality holds here"}],
        })
        notes = build_notes(value, 1, 3, detail_level="detailed")
        # Explicit content totals: 2+3+1+4+2+3+3+2+3+2+3+3+1+3+3.
        self.assertEqual(notes["word_count"], 38)
        self.assertEqual(notes["estimated_reading_minutes"], 1)
        self.assertEqual(notes["reading_words_per_minute"], 180)
        self.assertEqual(notes["example"], "")
        self.assertEqual(notes["check_answer"], "")

    def test_pdf_citations_and_builtin_support_stay_distinct(self):
        text = "Normalization reduces redundancy and helps avoid update anomalies in relational tables."
        document = {"filename": "class notes.pdf", "pages": [{"page": 7, "text": text}]}
        notes = build_notes(rich_topic(), 20, 2, document, "detailed")
        excerpts = [point for point in notes["bullets"] if point["source"] == "Uploaded PDF"]
        self.assertEqual(excerpts, [{"text": text, "page": 7, "source": "Uploaded PDF"}])
        self.assertEqual(notes["support_source"], "Built-in catalogue")
        self.assertEqual(notes["source_counts"]["pdf_excerpts"], 1)
        self.assertTrue(notes["explanations"])
        self.assertIn("built-in catalogue material", notes["notice"])

    def test_legacy_topics_work_without_fabricated_expansion(self):
        value = topic("legacy", name="Legacy topic")
        notes = build_notes(value, 20, 3, detail_level="detailed")
        self.assertEqual(notes["explanations"], [])
        self.assertEqual(notes["worked_example"], {})
        self.assertEqual(notes["practice_questions"], [])
        self.assertEqual(notes["example"], value["example"])
        self.assertEqual(notes["check_answer"], value["check_answer"])
        self.assertEqual([point["text"] for point in notes["bullets"]], value["key_points"])


class RichExportTests(unittest.TestCase):
    def test_exports_include_all_sections_answers_and_pdf_citations(self):
        value = rich_topic()
        document = {"filename": "unit.pdf", "pages": [{"page": 9, "text": "Normalization reduces repeated facts and helps avoid inconsistent database updates."}]}
        notes = build_notes(value, 30, 2, document, "detailed")
        html, markdown = plan_to_html(plan_with(notes)), plan_to_markdown(plan_with(notes))
        for output in (html, markdown):
            for section in value["explanations"]:
                self.assertIn(section["heading"], output)
            self.assertIn("Worked example", output)
            self.assertIn("Common mistakes", output)
            self.assertLess(output.index("Practice Set"), output.index("Answers", output.index("Practice Set")))
            self.assertIn("Final recap", output)
            self.assertIn("Dependency test", output)
            self.assertIn("unit.pdf, p. 9", output)
            self.assertIn(value["practice_questions"][-1]["answer"], output)
        self.assertIn("@media print", html)
        self.assertIn("color-scheme:dark", html)
        self.assertIn("color-scheme:light", html)
        self.assertIn("background:#fff", html)

    def test_html_and_markdown_escape_source_text_and_reject_script_links(self):
        notes = build_notes(rich_topic(), 30, 2, detail_level="detailed")
        notes["explanations"][0]["body"] = '<script>alert("x")</script> & additional text'
        notes["worked_example"]["problem"] = '<img src=x onerror="alert(1)">'
        notes["formulas"][0]["expression"] = "x < y && z > 0"
        plan = plan_with(notes)
        plan["references"] = [{"label": "Unsafe reference", "url": "javascript:alert(1)"}]
        html, markdown = plan_to_html(plan), plan_to_markdown(plan)
        self.assertNotIn("<script>", html)
        self.assertNotIn("<img src=x", html)
        self.assertNotIn("href='javascript:", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("x &lt; y &amp;&amp; z &gt; 0", html)
        self.assertNotIn("<script>", markdown)
        self.assertNotIn("](javascript:", markdown)
        self.assertIn("```text\nx < y && z > 0\n```", markdown)

    def test_old_saved_snapshot_exports_without_new_fields(self):
        legacy = {"summary": "Old saved definition.", "example": "Old saved example.", "check_question": "Old saved question?", "check_answer": "Old saved answer.", "remember": "Old reminder.", "source": "Built-in notes", "bullets": [{"text": "Old point.", "page": None}]}
        original = copy.deepcopy(legacy)
        for output in (plan_to_html(plan_with(legacy)), plan_to_markdown(plan_with(legacy))):
            for key in ("summary", "example", "check_question", "check_answer", "remember"):
                self.assertIn(legacy[key], output)
        self.assertEqual(legacy, original)


if __name__ == "__main__":
    unittest.main()
