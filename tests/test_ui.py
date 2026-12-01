"""Exercise genuine Streamlit widgets against a fresh SQLite database per test."""

import os
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from smartstudy import db
from test_engine import pdf_bytes


APP = Path(__file__).resolve().parents[1] / "app.py"


class StudyAppTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "ui.sqlite3"
        self.environment = patch.dict(os.environ, {"SMARTSTUDY_DB_PATH": str(self.path)})
        self.environment.start()
        self.app = AppTest.from_file(str(APP), default_timeout=25).run()
        self.assert_clean()

    def tearDown(self):
        self.environment.stop()
        self.directory.cleanup()

    def assert_clean(self):
        self.assertFalse(list(self.app.exception), [error.message for error in self.app.exception])
        self.assertFalse(list(self.app.error), [error.value for error in self.app.error])

    def by_label(self, collection, label):
        return next(widget for widget in collection if widget.label == label)

    def navigate(self, page):
        self.app.radio(key="page").set_value(page).run()
        self.assert_clean()

    def generate_plan(self, minutes=30, confidence=2):
        # Resolve by visible topic name instead of hard-coding a catalogue ID.
        target = next(topic for topic in db.topics("DBMS") if "Boyce" in topic["name"])
        self.app.multiselect(key="topics_1_DBMS").set_value([target["id"]]).run()
        self.assert_clean()
        self.app.slider(key=f"confidence_1_{target['id']}").set_value(confidence)
        self.by_label(self.app.checkbox, "I already know the prerequisite basics").check()
        self.app.number_input(key="study_budget").set_value(minutes)
        self.app.button(key="generate_plan").click().run()
        self.assert_clean()
        plan_id = self.app.session_state["active_plan_id"]
        return db.get_plan(1, plan_id), target

    def open_saved_notes(self, plan, topic):
        self.navigate("My plan")
        self.app.button(key=f"study_{plan['plan_id']}_{topic['id']}").click().run()
        self.assert_clean()
        self.assertEqual(self.app.selectbox(key=f"note_topic_{plan['plan_id']}").value, topic["id"])

    def test_initial_render_has_no_fake_progress_and_requires_topic(self):
        self.assertEqual(self.app.selectbox(key="active_subject").value, "DBMS")
        self.assertEqual(self.app.selectbox(key="student_id").value, 1)
        self.assertEqual(self.app.multiselect(key="topics_1_DBMS").value, [])
        self.assertTrue(self.app.button(key="generate_plan").disabled)
        self.assertEqual(db.list_plans(1), [])
        self.assertEqual(db.activity(1), [])

    def test_four_subjects_switch_without_mixing_topic_options(self):
        self.assertEqual({item["subject_code"] for item in db.subjects()}, {"DBMS", "OS", "CN", "ML"})
        for code in ("OS", "CN", "ML", "DBMS"):
            with self.subTest(subject=code):
                self.app.selectbox(key="active_subject").set_value(code).run()
                self.assert_clean()
                picker = self.app.multiselect(key=f"topics_1_{code}")
                subject_topics = db.topics(code)
                self.assertEqual(len(picker.options), len(subject_topics))
                self.assertEqual(picker.value, [])
                self.assertTrue(all(any(option.startswith(topic["name"]) for topic in subject_topics) for option in picker.options))
                self.assertTrue(self.app.button(key="generate_plan").disabled)

    def test_dashboard_cards_open_their_subject_and_prefill_chosen_topic(self):
        for code in ("DBMS", "OS", "CN", "ML"):
            with self.subTest(subject=code):
                self.app.button(key=f"choose_{code}").click().run()
                self.assert_clean()
                self.assertEqual(self.app.session_state["page"], "Topic library")
                self.assertEqual(self.app.selectbox(key="active_subject").value, code)
                first_topic = db.topics(code)[0]
                self.app.button(key=f"add_{first_topic['id']}").click().run()
                self.assert_clean()
                self.assertEqual(self.app.multiselect(key=f"topics_1_{code}").value, [first_topic["id"]])
                self.assertFalse(self.app.button(key="generate_plan").disabled)

    def test_generate_without_pdf_saves_real_input_and_notes(self):
        plan, target = self.generate_plan(minutes=30, confidence=2)
        self.assertEqual(self.app.session_state["page"], "Notes")
        self.assertEqual(plan["subject_code"], "DBMS")
        self.assertEqual(plan["budget_minutes"], 30)
        self.assertEqual(plan["selected_ids"], [target["id"]])
        self.assertEqual(plan["confidence_inputs"], {target["id"]: 2})
        self.assertIsNone(plan["pdf_name"])
        self.assertEqual(plan["items"][0]["notes"]["source"], "Built-in notes")
        self.assertTrue(plan["items"][0]["notes"]["bullets"])
        self.assertLessEqual(plan["allocated_minutes"], 30)
        self.navigate("My progress")
        self.assertTrue(any("No completed topics yet" in element.value for element in self.app.get("html")))
        self.assertFalse(list(self.app.metric))

    def test_notes_checkmark_updates_progress_and_can_be_undone(self):
        plan, target = self.generate_plan()
        self.assertIn(target["name"], [title.value for title in self.app.subheader])
        self.assertTrue(any("Built-in notes" in caption.value for caption in self.app.caption))
        self.assertTrue(any('role="timer"' in element.value for element in self.app.get("html")))
        self.assertEqual([widget.label for widget in self.app.checkbox], ["Mark topic complete"])
        checkmark = self.by_label(self.app.checkbox, "Mark topic complete")
        checkmark.check().run()
        self.assert_clean()
        session = db.activity(1)[0]
        self.assertEqual(session["topic_id"], target["id"])
        self.assertIsNone(session["actual_minutes"])
        self.navigate("My progress")
        self.assertTrue(any(target["name"] in element.value for element in self.app.get("html")))
        self.assertFalse(list(self.app.metric))
        self.open_saved_notes(plan, target)
        self.assertTrue(self.by_label(self.app.checkbox, "Mark topic complete").value)
        self.by_label(self.app.checkbox, "Mark topic complete").uncheck().run()
        self.assert_clean()
        self.assertEqual(db.activity(1), [])
        self.navigate("My progress")
        self.assertTrue(any("No completed topics yet" in element.value for element in self.app.get("html")))

    def test_hours_preserve_minutes_and_notes_follow_the_budget(self):
        short, target = self.generate_plan(minutes=5, confidence=2)
        self.navigate("My plan")
        self.by_label(self.app.button, "Adjust inputs").click().run()
        self.app.selectbox(key="time_unit").set_value("Hours").run()
        self.assertEqual(self.app.number_input(key="study_hours").value, 0.08)
        self.app.selectbox(key="time_unit").set_value("Minutes").run()
        self.assertEqual(self.app.number_input(key="study_budget").value, 5)
        self.app.selectbox(key="time_unit").set_value("Hours").run()
        self.app.number_input(key="study_hours").set_value(1.5)
        self.app.button(key="generate_plan").click().run()
        self.assert_clean()
        long = db.get_plan(1, self.app.session_state["active_plan_id"])
        self.assertEqual(long["budget_minutes"], 90)
        self.assertLess(long["allocated_minutes"], 90)
        self.assertIn("1 hr 30 min study session", [title.value for title in self.app.subheader])
        self.assertEqual(long["items"][0]["topic_id"], target["id"])
        self.assertEqual(short["items"][0]["notes"]["note_level"], "Quick revision")
        self.assertEqual(long["items"][0]["notes"]["note_level"], "Fuller study notes")
        self.assertGreater(long["items"][0]["notes"]["word_count"], short["items"][0]["notes"]["word_count"])

    def test_saved_plan_reloads_in_new_app_session(self):
        original, target = self.generate_plan()
        self.app = AppTest.from_file(str(APP), default_timeout=25).run()
        self.assert_clean()
        self.navigate("My plan")
        self.assertEqual(self.app.session_state["active_plan_id"], original["plan_id"])
        self.open_saved_notes(original, target)
        reloaded = db.get_plan(1, original["plan_id"])
        self.assertEqual(reloaded["items"][0]["notes"], original["items"][0]["notes"])

    def test_new_profile_has_empty_plan_and_progress(self):
        original, _ = self.generate_plan()
        self.by_label(self.app.text_input, "Display name").set_value("Fresh learner")
        self.by_label(self.app.button, "Create profile").click().run()
        self.assert_clean()
        fresh_id = self.app.selectbox(key="student_id").value
        self.assertNotEqual(fresh_id, 1)
        self.assertIsNone(db.get_plan(fresh_id, original["plan_id"]))
        self.assertFalse(any(element.label == "Topic" for element in self.app.selectbox))
        self.navigate("My progress")
        self.assertTrue(any("No completed topics yet" in element.value for element in self.app.get("html")))
        self.navigate("Study desk")
        self.assertEqual(self.app.multiselect(key=f"topics_{fresh_id}_DBMS").value, [])
        self.assertTrue(self.app.button(key="generate_plan").disabled)
        self.assertEqual(len(db.list_plans(1)), 1)

    def test_prerequisite_self_assessment_does_not_leak_to_new_profile(self):
        self.by_label(self.app.checkbox, "I already know the prerequisite basics").check().run()
        self.by_label(self.app.text_input, "Display name").set_value("Different starting level")
        self.by_label(self.app.button, "Create profile").click().run()
        self.assert_clean()
        self.assertFalse(self.by_label(self.app.checkbox, "I already know the prerequisite basics").value)

    def test_subject_switch_does_not_show_another_subjects_saved_plan(self):
        plan, _ = self.generate_plan()
        self.app.selectbox(key="active_subject").set_value("CN").run()
        self.assert_clean()
        self.assertEqual(self.app.session_state["page"], "Notes")
        self.assertFalse(any(element.label == "Topic" for element in self.app.selectbox))
        self.assertEqual(db.list_plans(1, "CN"), [])
        self.app.selectbox(key="active_subject").set_value("DBMS").run()
        self.assert_clean()
        self.assertEqual(self.app.session_state["active_plan_id"], plan["plan_id"])
        self.assertTrue(any(element.label == "Topic" for element in self.app.selectbox))

    def test_topic_library_search_alias_and_add_action(self):
        target = next(topic for topic in db.topics("DBMS") if "Boyce" in topic["name"])
        self.navigate("Topic library")
        self.app.text_input(key="library_search_DBMS").set_value("BCNF").run()
        self.assert_clean()
        self.assertIn(target["name"], [element.value for element in self.app.subheader])
        self.app.button(key=f"add_{target['id']}").click().run()
        self.assert_clean()
        self.assertEqual(self.app.session_state["page"], "Study desk")
        self.assertIn(target["id"], self.app.multiselect(key="topics_1_DBMS").value)
        self.assertFalse(self.app.button(key="generate_plan").disabled)

    def test_tiny_budget_starts_requested_topic_as_a_quick_review(self):
        target = next(topic for topic in db.topics("DBMS") if "Boyce" in topic["name"])
        self.app.multiselect(key="topics_1_DBMS").set_value([target["id"]]).run()
        self.app.number_input(key="study_budget").set_value(1)
        self.app.button(key="generate_plan").click().run()
        self.assert_clean()
        self.assertEqual(self.app.session_state["page"], "Notes")
        plan = db.get_plan(1, self.app.session_state["active_plan_id"])
        self.assertEqual(plan["budget_minutes"], 1)
        self.assertEqual([(item["topic_id"], item["minutes"]) for item in plan["items"]], [(target["id"], 1)])
        self.assertIn("1 min study session", [title.value for title in self.app.subheader])
        self.assertEqual(plan["items"][0]["notes"]["note_level"], "Quick revision")
        self.assertEqual(plan["items"][0]["notes"]["estimated_reading_minutes"], 1)

    def test_pdf_upload_generates_saved_cited_notes(self):
        pdf_text = (
            "BCNF requires every determinant in a nontrivial functional dependency to be a superkey. "
            "Boyce Codd normal form strengthens third normal form by removing remaining determinant anomalies."
        )
        self.app.file_uploader[0].set_value(("bcnf_class_notes.pdf", pdf_bytes(pdf_text), "application/pdf")).run()
        self.assert_clean()
        self.assertEqual(self.app.file_uploader[0].value.name, "bcnf_class_notes.pdf")
        plan, target = self.generate_plan(minutes=30, confidence=2)
        self.assertEqual(plan["pdf_name"], "bcnf_class_notes.pdf")
        notes = next(item["notes"] for item in plan["items"] if item["topic_id"] == target["id"])
        self.assertEqual(notes["source"], "PDF + built-in support")
        self.assertEqual(notes["source_name"], "bcnf_class_notes.pdf")
        excerpts = [point for point in notes["bullets"] if point["source"] == "Uploaded PDF"]
        self.assertTrue(excerpts)
        self.assertTrue(all(point["page"] == 1 for point in excerpts))
        self.assertTrue(all(point["text"] in pdf_text for point in excerpts))
        self.open_saved_notes(plan, target)
        self.assertTrue(any("PDF + built-in support" in caption.value for caption in self.app.caption))

    def test_pdf_upload_is_not_reused_after_switching_profile(self):
        pdf_text = "BCNF requires each determinant in a nontrivial functional dependency to be a superkey."
        self.app.file_uploader[0].set_value(("first_profile.pdf", pdf_bytes(pdf_text), "application/pdf")).run()
        self.assert_clean()
        self.assertIsNotNone(self.app.file_uploader[0].value)
        self.by_label(self.app.text_input, "Display name").set_value("Learner without a PDF")
        self.by_label(self.app.button, "Create profile").click().run()
        self.assert_clean()
        fresh_id = self.app.selectbox(key="student_id").value
        self.assertNotEqual(fresh_id, 1)
        self.assertIsNone(self.app.file_uploader[0].value)
        target = next(topic for topic in db.topics("DBMS") if "Boyce" in topic["name"])
        self.app.multiselect(key=f"topics_{fresh_id}_DBMS").set_value([target["id"]]).run()
        self.app.slider(key=f"confidence_{fresh_id}_{target['id']}").set_value(2)
        self.by_label(self.app.checkbox, "I already know the prerequisite basics").check()
        self.app.number_input(key="study_budget").set_value(30)
        self.app.button(key="generate_plan").click().run()
        self.assert_clean()
        plan = db.get_plan(fresh_id, self.app.session_state["active_plan_id"])
        self.assertIsNone(plan["pdf_name"])
        self.assertTrue(all(item["notes"]["source"] == "Built-in notes" for item in plan["items"]))
        self.assertTrue(all(point["page"] is None for item in plan["items"] for point in item["notes"]["bullets"]))

    def test_adjust_inputs_regenerates_new_plan_and_preserves_original(self):
        # Reset Streamlit's once-only warning flag so earlier tests cannot hide
        # a state/default conflict in this prefilled-input workflow.
        with patch("streamlit.elements.lib.policies._shown_default_value_warning", False):
            with self.assertNoLogs("streamlit.elements.lib.policies", level="WARNING"):
                original, target = self.generate_plan(minutes=30, confidence=2)
                self.navigate("My plan")
                self.by_label(self.app.button, "Adjust inputs").click().run()
                self.assert_clean()
                self.assertEqual(self.app.session_state["page"], "Study desk")
                self.assertEqual(self.app.multiselect(key="topics_1_DBMS").value, [target["id"]])
                self.assertEqual(self.app.slider(key=f"confidence_1_{target['id']}").value, 2)
                self.assertEqual(self.app.number_input(key="study_budget").value, 30)
                self.assertTrue(self.by_label(self.app.checkbox, "I already know the prerequisite basics").value)
                self.app.number_input(key="study_budget").set_value(45)
                self.app.button(key="generate_plan").click().run()
                self.assert_clean()
        revised_id = self.app.session_state["active_plan_id"]
        revised = db.get_plan(1, revised_id)
        self.assertNotEqual(revised_id, original["plan_id"])
        self.assertEqual(revised["budget_minutes"], 45)
        self.assertEqual(revised["selected_ids"], original["selected_ids"])
        self.assertEqual(revised["confidence_inputs"], original["confidence_inputs"])
        self.assertLessEqual(revised["allocated_minutes"], 45)
        self.assertEqual(db.get_plan(1, original["plan_id"]), original)
        self.assertEqual(len(db.list_plans(1)), 2)
        self.assertFalse(list(self.app.warning))

    def test_detailed_notes_render_and_preference_survives_adjustment(self):
        self.app.selectbox(key="notes_depth_1_DBMS").set_value("detailed").run()
        detailed, target = self.generate_plan(minutes=5)
        self.assertEqual(detailed["note_depth"], "detailed")
        notes = detailed["items"][0]["notes"]
        self.assertEqual(notes["detail_level"], "detailed")
        self.assertEqual(notes["content_version"], 3)
        self.assertEqual(len(notes["explanations"]), len(target["explanations"]))
        self.assertEqual(notes["worked_example"], target["worked_example"])
        self.assertGreaterEqual(len(notes["practice_questions"]), 2)
        self.open_saved_notes(detailed, target)
        rendered = [element.value for element in self.app.markdown]
        self.assertIn("### Worked example", rendered)
        self.assertIn("### Common mistakes to avoid", rendered)
        self.assertTrue(any(section["body"] in rendered for section in target["explanations"]))
        self.assertTrue(any("Reveal answer" in element.label for element in self.app.expander))
        self.navigate("My plan")
        self.by_label(self.app.button, "Adjust inputs").click().run()
        self.assert_clean()
        self.assertEqual(self.app.selectbox(key="notes_depth_1_DBMS").value, "detailed")
        self.app.selectbox(key="notes_depth_1_DBMS").set_value("quick")
        self.app.button(key="generate_plan").click().run()
        self.assert_clean()
        quick = db.get_plan(1, self.app.session_state["active_plan_id"])
        self.assertEqual(quick["note_depth"], "quick")
        self.assertLess(quick["items"][0]["notes"]["word_count"], notes["word_count"])
        self.assertEqual(db.get_plan(1, detailed["plan_id"]), detailed)

    def test_legacy_notes_remain_readable_and_offer_new_plan(self):
        current, target = self.generate_plan()
        legacy = copy.deepcopy(current)
        old_notes = {
            "source": "Built-in notes", "source_name": "Built-in catalogue",
            "summary": target["summary"],
            "bullets": [{"text": target["key_points"][0], "page": None, "source": "Built-in notes"}],
            "example": target["example"], "remember": target["remember"],
            "check_question": target["check_question"], "check_answer": target["check_answer"],
            "word_count": 100, "note_level": "Quick notes", "notice": "Saved earlier content.",
        }
        legacy["items"][0]["notes"] = old_notes
        legacy.pop("note_depth", None)
        legacy_id = db.save_plan(1, legacy)
        self.navigate("My plan")
        self.app.selectbox(key="saved_plan_1_DBMS").set_value(legacy_id).run()
        self.assert_clean()
        self.assertTrue(any("earlier notes" in element.value for element in self.app.info))
        saved = db.get_plan(1, legacy_id)
        self.open_saved_notes(saved, target)
        self.assertIn(target["example"], [element.value for element in self.app.markdown])
        self.navigate("My plan")
        self.by_label(self.app.button, "Adjust inputs").click().run()
        self.assertEqual(self.app.selectbox(key="notes_depth_1_DBMS").value, "auto")
        self.app.button(key="generate_plan").click().run()
        self.assert_clean()
        refreshed = db.get_plan(1, self.app.session_state["active_plan_id"])
        self.assertEqual(refreshed["items"][0]["notes"]["content_version"], 3)
        self.assertEqual(db.get_plan(1, legacy_id)["items"][0]["notes"], old_notes)

    def test_completing_block_can_open_next_unfinished_topic(self):
        targets = db.topics("DBMS")[:2]
        self.app.multiselect(key="topics_1_DBMS").set_value([topic["id"] for topic in targets]).run()
        self.by_label(self.app.checkbox, "I already know the prerequisite basics").check()
        self.app.number_input(key="study_budget").set_value(45)
        self.app.button(key="generate_plan").click().run()
        self.assert_clean()
        plan = db.get_plan(1, self.app.session_state["active_plan_id"])
        self.assertEqual(len(plan["items"]), 2)
        first, second = plan["items"]
        self.assertEqual(self.app.selectbox(key=f"note_topic_{plan['plan_id']}").value, first["topic_id"])
        self.by_label(self.app.checkbox, "Mark topic complete").check().run()
        self.assert_clean()
        self.by_label(self.app.button, "Next topic").click().run()
        self.assert_clean()
        self.assertEqual(self.app.selectbox(key=f"note_topic_{plan['plan_id']}").value, second["topic_id"])
        self.assertEqual(len(db.activity(1)), 1)


if __name__ == "__main__":
    unittest.main()
