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

    def test_generate_without_pdf_saves_real_input_and_notes(self):
        plan, target = self.generate_plan(minutes=30, confidence=2)
        self.assertEqual(self.app.session_state["page"], "My plan")
        self.assertEqual(plan["subject_code"], "DBMS")
        self.assertEqual(plan["budget_minutes"], 30)
        self.assertEqual(plan["selected_ids"], [target["id"]])
        self.assertEqual(plan["confidence_inputs"], {target["id"]: 2})
        self.assertIsNone(plan["pdf_name"])
        self.assertEqual(plan["items"][0]["notes"]["source"], "Built-in notes")
        self.assertTrue(plan["items"][0]["notes"]["bullets"])
        self.assertLessEqual(plan["allocated_minutes"], 30)
        self.navigate("My progress")
        metrics = {metric.label: metric.value for metric in self.app.metric}
        self.assertEqual(metrics, {"Study plans saved": "1", "Sessions completed": "0", "Actual minutes studied": "0"})

    def test_notes_session_completion_updates_real_activity_once(self):
        plan, target = self.generate_plan()
        self.open_saved_notes(plan, target)
        self.assertIn(target["name"], [title.value for title in self.app.subheader])
        self.assertTrue(any("Built-in notes" in caption.value for caption in self.app.caption))
        self.app.button(key=f"start_{target['id']}").click().run()
        self.assert_clean()
        self.assertEqual(db.get_plan(1, plan["plan_id"])["items"][0]["status"], "in_progress")
        self.app.number_input(key=f"actual_{plan['plan_id']}_{target['id']}").set_value(17)
        self.by_label(self.app.selectbox, "Confidence now (optional)").set_value(4)
        self.by_label(self.app.button, "Complete session").click().run()
        self.assert_clean()
        self.assertTrue(any("17 minutes recorded" in message.value for message in self.app.success))
        self.assertFalse(any(button.label == "Complete session" for button in self.app.button))
        self.app.run()
        self.assert_clean()
        self.navigate("My progress")
        metrics = {metric.label: metric.value for metric in self.app.metric}
        self.assertEqual(metrics["Sessions completed"], "1")
        self.assertEqual(metrics["Actual minutes studied"], "17")
        session = db.activity(1)[0]
        self.assertEqual(session["confidence_before"], 2)
        self.assertEqual(session["confidence_after"], 4)

    def test_saved_plan_reloads_in_new_app_session(self):
        original, target = self.generate_plan()
        self.app = AppTest.from_file(str(APP), default_timeout=25).run()
        self.assert_clean()
        self.navigate("My progress")
        self.app.button(key=f"history_{original['plan_id']}").click().run()
        self.assert_clean()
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
        self.assertFalse(any(title.value.startswith("Make these") for title in self.app.title))
        self.navigate("My progress")
        self.assertTrue(all(metric.value == "0" for metric in self.app.metric))
        self.assertFalse(any(button.key and button.key.startswith("history_") for button in self.app.button))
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
        self.assertEqual(self.app.session_state["page"], "My plan")
        self.assertFalse(any(title.value.startswith("Make these") for title in self.app.title))
        self.assertEqual(db.list_plans(1, "CN"), [])
        self.app.selectbox(key="active_subject").set_value("DBMS").run()
        self.assert_clean()
        self.assertEqual(self.app.session_state["active_plan_id"], plan["plan_id"])
        self.assertTrue(any(title.value.startswith("Make these") for title in self.app.title))

    def test_topic_library_search_alias_and_add_action(self):
        target = next(topic for topic in db.topics("DBMS") if "Boyce" in topic["name"])
        self.navigate("Topic library")
        self.app.text_input(key="library_search_DBMS").set_value("BCNF").run()
        self.assert_clean()
        self.assertTrue(any(target["name"] in element.value for element in self.app.markdown))
        self.app.button(key=f"add_{target['id']}").click().run()
        self.assert_clean()
        self.assertEqual(self.app.session_state["page"], "Study desk")
        self.assertIn(target["id"], self.app.multiselect(key="topics_1_DBMS").value)
        self.assertFalse(self.app.button(key="generate_plan").disabled)

    def test_tiny_budget_gives_feedback_without_fake_saved_plan(self):
        target = next(topic for topic in db.topics("DBMS") if not topic["prerequisites"])
        self.app.multiselect(key="topics_1_DBMS").set_value([target["id"]]).run()
        self.app.number_input(key="study_budget").set_value(1)
        self.app.button(key="generate_plan").click().run()
        self.assert_clean()
        self.assertEqual(self.app.session_state["page"], "Study desk")
        self.assertTrue(any("not enough time" in message.value for message in self.app.warning))
        self.assertEqual(db.list_plans(1), [])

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
        self.app.session_state["active_plan_id"] = legacy_id
        self.app.run()
        self.assert_clean()
        self.assertTrue(any("earlier notes" in element.value for element in self.app.info))
        saved = db.get_plan(1, legacy_id)
        self.open_saved_notes(saved, target)
        self.assertIn(target["example"], [element.value for element in self.app.markdown])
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
        self.app.button(key=f"study_{plan['plan_id']}_{first['topic_id']}").click().run()
        self.by_label(self.app.button, "Complete session").click().run()
        self.assert_clean()
        self.by_label(self.app.button, "Next unfinished topic").click().run()
        self.assert_clean()
        self.assertEqual(self.app.selectbox(key=f"note_topic_{plan['plan_id']}").value, second["topic_id"])
        self.assertEqual(len(db.activity(1)), 1)


if __name__ == "__main__":
    unittest.main()
