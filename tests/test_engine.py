"""Meaningful engine checks; run with python -m unittest discover -s tests."""

import copy
import unittest
from io import BytesIO

from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

from smartstudy.notes import MAX_PDF_BYTES, build_notes, extract_pdf
from smartstudy.planner import build_plan


def topic(key, prerequisites=None, difficulty=3, subject="DBMS", name=None):
    return {
        "id": key, "subject": subject, "name": name or key.title(),
        "difficulty": difficulty, "full_minutes": 25,
        "prerequisites": prerequisites or [], "aliases": [],
        "summary": "Normalization organizes relational tables to reduce avoidable duplication and update anomalies.",
        "key_points": [
            "Functional dependencies describe how one set of attributes determines another set.",
            "First normal form requires each stored attribute value to be atomic in the chosen relational model.",
            "Second normal form removes partial dependencies of non-prime attributes on candidate keys.",
            "Third normal form addresses problematic transitive dependencies while allowing certain key-based exceptions.",
            "A lossless decomposition allows the original relation to be recovered by joining the pieces.",
            "Dependency preservation makes it possible to enforce dependencies without joining every decomposed relation.",
        ],
        "example": "Store a department name in Department rather than repeating it in every Employee row.",
        "remember": "Decomposing tables must preserve the meaning of the original data.",
        "check_question": "What does a lossless decomposition preserve?",
        "check_answer": "It allows joining the decomposed relations to recover exactly the original relation.",
    }


def pdf_bytes(text=None, password=None):
    """Make a tiny genuine PDF fixture without a separate PDF-writing package."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    if text:
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({
                NameObject("/F1"): DictionaryObject({
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                })
            })
        })
        stream = DecodedStreamObject()
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream.set_data(f"BT /F1 12 Tf 40 750 Td ({escaped}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    if password:
        writer.encrypt(password)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.topics = [topic("a", difficulty=1), topic("b", ["a"]), topic("c", ["b"], difficulty=5), topic("d")]

    def test_prerequisite_order_and_budget_for_every_small_budget(self):
        for budget in range(1, 80):
            plan = build_plan(self.topics, ["c", "d"], {"c": 1, "d": 4}, budget)
            ids = [row["topic_id"] for row in plan["items"]]
            self.assertLessEqual(plan["allocated_minutes"], budget)
            self.assertEqual(plan["allocated_minutes"] + plan["remaining_minutes"], budget)
            self.assertEqual(sum(row["minutes"] for row in plan["items"]), plan["allocated_minutes"])
            for row in plan["items"]:
                self.assertGreater(row["minutes"], 0)
                self.assertEqual(sum(row["parts"].values()), row["minutes"])
                self.assertTrue(row["reason"])
                for dep in next(t for t in self.topics if t["id"] == row["topic_id"])["prerequisites"]:
                    self.assertIn(dep, ids)
                    self.assertLess(ids.index(dep), ids.index(row["topic_id"]))
            self.assertTrue(all(row["reason"] for row in plan["deferred"]))

    def test_unknown_prerequisite_rating_stays_none(self):
        plan = build_plan(self.topics, ["c"], {"c": 2}, 30)
        self.assertEqual([r["topic_id"] for r in plan["items"]], ["a", "b", "c"])
        self.assertIsNone(plan["items"][0]["confidence"])
        self.assertIsNone(plan["items"][1]["confidence"])
        self.assertEqual(plan["items"][2]["confidence"], 2)

    def test_known_prerequisites_are_explicitly_skipped(self):
        plan = build_plan(self.topics, ["c"], {"c": 2}, 30, True)
        self.assertEqual([r["topic_id"] for r in plan["items"]], ["c"])
        self.assertTrue(any("already familiar" in text for text in plan["assumptions"]))

    def test_selected_indirect_prerequisite_still_precedes_when_known(self):
        plan = build_plan(self.topics, ["c", "a"], {"c": 1, "a": 5}, 30, True)
        self.assertEqual([r["topic_id"] for r in plan["items"]], ["a", "c"])

    def test_small_budget_defers_topic_instead_of_skipping_foundation(self):
        plan = build_plan(self.topics, ["c"], {"c": 2}, 6)
        self.assertEqual([r["topic_id"] for r in plan["items"]], ["a", "b"])
        self.assertEqual([r["topic_id"] for r in plan["deferred"]], ["c"])

    def test_one_minute_has_clear_empty_plan(self):
        plan = build_plan(self.topics, ["c"], {"c": 2}, 1)
        self.assertEqual(plan["items"], [])
        self.assertEqual(plan["remaining_minutes"], 1)
        self.assertEqual(len(plan["deferred"]), 3)

    def test_low_confidence_gets_priority(self):
        topics = [topic("a"), topic("d")]
        plan = build_plan(topics, ["d", "a"], {"d": 5, "a": 1}, 5)
        self.assertEqual([row["topic_id"] for row in plan["items"]], ["a"])

    def test_invalid_inputs_are_rejected(self):
        for value in [0, -1, 1.5, True, 1441]:
            with self.subTest(budget=value), self.assertRaises(ValueError):
                build_plan(self.topics, ["c"], {"c": 2}, value)
        for value in [0, 6, 2.5, True, None]:
            with self.subTest(confidence=value), self.assertRaises(ValueError):
                build_plan(self.topics, ["c"], {"c": value}, 30)
        with self.assertRaises(ValueError):
            build_plan(self.topics, ["c"], {}, 30)
        with self.assertRaises(ValueError):
            build_plan(self.topics, ["missing"], {"missing": 3}, 30)
        with self.assertRaises(ValueError):
            build_plan(self.topics, [], {}, 30)

    def test_catalogue_cycle_missing_dependency_and_mixed_subjects(self):
        with self.assertRaisesRegex(ValueError, "cycle"):
            build_plan([topic("a", ["b"]), topic("b", ["a"])], ["a"], {"a": 3}, 30)
        with self.assertRaisesRegex(ValueError, "Missing prerequisite"):
            build_plan([topic("a", ["absent"])], ["a"], {"a": 3}, 30)
        with self.assertRaisesRegex(ValueError, "one subject"):
            build_plan([topic("a"), topic("b", subject="OS")], ["a"], {"a": 3}, 30)

    def test_deterministic_and_does_not_change_input(self):
        original = copy.deepcopy(self.topics)
        first = build_plan(self.topics, ["c", "d"], {"c": 2, "d": 3}, 30)
        self.assertEqual(first, build_plan(self.topics, ["c", "d"], {"c": 2, "d": 3}, 30))
        self.assertEqual(original, self.topics)

    def test_large_budget_stops_at_estimate_and_reports_unused_time(self):
        plan = build_plan([topic("a")], ["a"], {"a": 5}, 240)
        self.assertLess(plan["allocated_minutes"], 240)
        self.assertEqual(plan["allocated_minutes"] + plan["remaining_minutes"], 240)


class NotesTests(unittest.TestCase):
    def setUp(self):
        self.topic = topic("normalization", name="Normalization")
        self.topic["aliases"] = ["database normalization", "normal forms"]

    def test_notes_work_without_pdf_and_scale_with_time(self):
        short = build_notes(self.topic, 5, 3)
        long = build_notes(self.topic, 30, 2)
        self.assertEqual(short["source"], "Built-in notes")
        self.assertGreaterEqual(len(short["bullets"]), 3)
        self.assertGreater(long["word_count"], short["word_count"])
        self.assertGreater(len(long["bullets"]), len(short["bullets"]))
        self.assertTrue(short["example"])
        self.assertTrue(long["example"])

    def test_pdf_retrieval_preserves_page_and_provenance(self):
        document = {"filename": "unit3.pdf", "pages": [
            {"page": 2, "text": "Normalization reduces redundancy and avoids insertion anomalies in relational databases. Database normalization decomposes relations using functional dependencies."},
            {"page": 8, "text": "Routers forward packets between networks using forwarding tables. Ethernet frames carry local network traffic."},
        ]}
        notes = build_notes(self.topic, 20, 2, document)
        pdf_points = [point for point in notes["bullets"] if point["source"] == "Uploaded PDF"]
        self.assertTrue(pdf_points)
        self.assertTrue(all(point["page"] == 2 for point in pdf_points))
        self.assertTrue(all(point["text"] in document["pages"][0]["text"] for point in pdf_points))
        self.assertFalse(any("Routers" in point["text"] for point in notes["bullets"]))
        self.assertEqual(notes["source_name"], "unit3.pdf")
        self.assertEqual(notes["source"], "PDF + built-in support")

    def test_unrelated_pdf_uses_honest_builtin_fallback(self):
        document = {"filename": "networks.pdf", "pages": [{"page": 1, "text": "The network uses data packets and computer systems to transmit information. Learning about computer data helps students."}]}
        notes = build_notes(self.topic, 10, 3, document)
        self.assertEqual(notes["source"], "Built-in notes")
        self.assertIn("No sufficiently close", notes["notice"])
        self.assertTrue(all(point["page"] is None for point in notes["bullets"]))

    def test_pdf_semantic_model_changes_the_top_cited_excerpt(self):
        self.topic["aliases"] = []
        self.topic["summary"] = "Normalization reduces redundancy and update anomalies."
        sentences = [
            "Normalization reduces duplication and decomposition of relations prevents anomalies.",
            "Normalization prevents update anomalies through functional dependencies.",
            "Normalization guides relation decomposition and reduces duplicated records.",
            "Normalization organizes relations through functional dependencies and decomposition.",
            "Normalization of grayscale measurements improves contrast and exposure.",
            "Normalization standardizes numerical measurements for grayscale imaging.",
        ]
        document = {"pages": [
            {"page": page, "text": sentence}
            for page, sentence in enumerate(sentences, start=1)
        ]}

        notes = build_notes(self.topic, 1, 2, document)

        # Word overlap alone prefers page 2. The fitted model promotes page 1.
        excerpts = [point for point in notes["bullets"] if point["source"] == "Uploaded PDF"]
        self.assertEqual(excerpts, [{"text": sentences[0], "page": 1, "source": "Uploaded PDF"}])

    def test_pdf_repeated_sentences_are_not_repeated(self):
        sentence = "Normalization reduces redundancy and prevents update anomalies in relational databases."
        document = {"filename": "copy.pdf", "pages": [{"page": 1, "text": f"{sentence} {sentence}"}, {"page": 2, "text": sentence}]}
        notes = build_notes(self.topic, 30, 1, document)
        self.assertEqual(sum(point["text"] == sentence for point in notes["bullets"]), 1)

    def test_actual_pdf_text_extraction(self):
        text = "Normalization reduces redundant data in relational tables."
        document = extract_pdf(pdf_bytes(text), "chapter.pdf")
        self.assertEqual(document["filename"], "chapter.pdf")
        self.assertEqual(document["pages"][0]["page"], 1)
        self.assertIn(text, document["pages"][0]["text"])
        self.assertGreater(document["text_characters"], 0)

    def test_blank_pdf_remains_usable_with_builtin_notes(self):
        document = extract_pdf(pdf_bytes(), "blank.pdf")
        self.assertEqual(document["text_characters"], 0)
        self.assertTrue(any("No selectable text" in message for message in document["warnings"]))
        self.assertEqual(build_notes(self.topic, 10, None, document)["source"], "Built-in notes")

    def test_invalid_encrypted_and_oversized_pdfs(self):
        for data in [b"", b"not a PDF", b"%PDF-broken"]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                extract_pdf(data, "bad.pdf")
        with self.assertRaisesRegex(ValueError, "Password-protected"):
            extract_pdf(pdf_bytes(password="secret"), "protected.pdf")
        with self.assertRaisesRegex(ValueError, "20 MB"):
            extract_pdf(b"%PDF-" + b"0" * MAX_PDF_BYTES, "huge.pdf")

    def test_note_input_validation(self):
        for minutes in [0, -1, 1.5, True, 1441]:
            with self.subTest(minutes=minutes), self.assertRaises(ValueError):
                build_notes(self.topic, minutes, 3)
        for rating in [0, 6, 2.5, True]:
            with self.subTest(rating=rating), self.assertRaises(ValueError):
                build_notes(self.topic, 10, rating)


if __name__ == "__main__":
    unittest.main()
