"""Exercise the local web routes with a separate SQLite database per test."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

from werkzeug.datastructures import MultiDict

from app import create_app
from smartstudy import db
from test_engine import pdf_bytes


class StudyDeskTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "study.sqlite3"
        app = create_app(self.database)
        app.testing = True
        self.client = app.test_client()
        self.client.get("/")
        with self.client.session_transaction() as browser:
            self.csrf = browser["csrf_token"]
        self.topics = db.topics("DBMS", self.database)
        self.bcnf = next(topic for topic in self.topics if "Boyce" in topic["name"])

    def post(self, path, data, **options):
        fields = MultiDict(data)
        fields.add("csrf_token", self.csrf)
        return self.client.post(path, data=fields, **options)

    def submit_plan(self, topics=None, upload=None, **overrides):
        topics = topics or [self.bcnf]
        fields = MultiDict({
            "subject": "DBMS", "time_value": "30", "time_unit": "minutes", "request_key": uuid4().hex, **overrides,
        })
        for topic in topics:
            fields.add("topic", topic["id"])
        if upload is not None:
            fields.add("pdf", upload)
        return self.post("/plans", fields)

    def load_plan(self, response, profile=1):
        self.assertEqual(response.status_code, 303, response.get_data(as_text=True))
        plan_id = urlsplit(response.location).path.split("/")[2]
        return db.get_plan(profile, plan_id, self.database)

    def test_fresh_dashboard_has_real_subject_counts_and_inactive_start(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Create Study Session", response.data)
        self.assertIn(b'id="start-study" disabled', response.data)
        self.assertIn(b'id="topic-search"', response.data)
        self.assertIn(b'name="time_value" value=""', response.data)
        for subject in db.subjects(self.database):
            self.assertIn(f'{subject["topic_count"]} Topics'.encode(), response.data)
        self.assertEqual(db.list_plans(1, path=self.database), [])

    def test_subject_pages_show_separate_catalogues(self):
        for code in ("DBMS", "OS", "CN", "ML"):
            with self.subTest(code=code):
                topic = db.topics(code, self.database)[0]
                response = self.client.get(f"/subjects?subject={code}")
                self.assertIn(topic["name"].encode(), response.data)
                if code != "DBMS":
                    self.assertNotIn(self.topics[0]["name"].encode(), response.data)

    def test_generate_without_pdf_saves_inputs_and_notes(self):
        plan = self.load_plan(self.submit_plan())
        self.assertEqual(plan["selected_ids"], [self.bcnf["id"]])
        self.assertEqual(plan["budget_minutes"], 30)
        self.assertLessEqual(plan["allocated_minutes"], 30)
        self.assertIsNone(plan["pdf_name"])
        self.assertEqual(plan["items"][0]["notes"]["source"], "Built-in notes")
        self.assertIn(b"<h2>Topics</h2>", self.client.get(f'/plans/{plan["plan_id"]}').data)

    def test_check_and_uncheck_update_progress_without_recording_minutes(self):
        plan = self.load_plan(self.submit_plan())
        route = f'/plans/{plan["plan_id"]}/notes/{self.bcnf["id"]}/session'
        self.assertIn(b"0 completed", self.client.get("/plans").data)
        completed = self.post(route, {"completed": "yes"}, follow_redirects=True)
        self.assertIn(b'type="checkbox" name="completed" value="yes" checked', completed.data)
        self.post(route, {"completed": "yes"})
        session, = db.activity(1, path=self.database)
        self.assertIsNone(session["actual_minutes"])
        history = self.client.get("/plans")
        self.assertIn(b"1 completed", history.data)
        self.assertIn(self.bcnf["name"].encode(), history.data)
        self.assertNotIn(b"Daily study time", history.data)
        self.post(route, {"completed": "no", "from_plan": "yes"})
        self.assertEqual(db.activity(1, path=self.database), [])

    def test_timer_uses_chosen_hours_and_keeps_deadline_on_reload(self):
        response = self.submit_plan(time_value="1.5", time_unit="hours")
        plan = self.load_plan(response)
        self.assertEqual(plan["budget_minutes"], 90)
        self.assertIn("study=1", response.location)
        route = f'/plans/{plan["plan_id"]}/timer'
        with patch("smartstudy.db.now_utc", return_value="2026-12-01T09:00:00+00:00"):
            first = self.post(route, {}).json["deadline"]
        self.assertEqual(first, "2026-12-01T10:30:00+00:00")
        self.assertEqual(self.post(route, {}).json["deadline"], first)
        self.assertIn(first.encode(), self.client.get(response.location).data)
        self.assertEqual(db.activity(1, path=self.database), [])

    def test_notes_and_exports_reopen_in_new_app_session(self):
        plan = self.load_plan(self.submit_plan())
        reloaded = create_app(self.database).test_client()
        self.assertIn(b"30-minute plan", reloaded.get("/notes").data)
        for file_type in ("html", "md"):
            response = reloaded.get(f'/plans/{plan["plan_id"]}/export/{file_type}')
            self.assertEqual(response.status_code, 200)
            self.assertIn("attachment;", response.headers["Content-Disposition"])
            self.assertIn(self.bcnf["name"].encode(), response.data)

    def test_new_profile_has_separate_history_and_plan_ownership(self):
        plan = self.load_plan(self.submit_plan())
        self.post("/settings", {"action": "create", "display_name": "Fresh learner"})
        self.assertEqual(self.client.get(f'/plans/{plan["plan_id"]}').status_code, 404)
        self.assertNotIn(b"30-minute plan", self.client.get("/notes").data)
        self.post("/settings", {"action": "switch", "profile": "1"})
        self.assertIn(b"30-minute plan", self.client.get("/notes").data)

    def test_bookmark_persists_and_is_profile_specific(self):
        route = f'/subjects/DBMS/{self.bcnf["id"]}/bookmark'
        self.post(route, {"saved": "yes"})
        self.post(route, {"saved": "yes"})
        self.assertEqual(len(db.bookmarked_topics(1, self.database)), 1)
        self.assertIn(self.bcnf["name"].encode(), self.client.get("/important-topics").data)
        self.post("/settings", {"action": "create", "display_name": "Second learner"})
        self.assertNotIn(self.bcnf["name"].encode(), self.client.get("/important-topics").data)
        self.post("/settings", {"action": "switch", "profile": "1"})
        self.post(route, {"saved": "no"})
        self.assertEqual(db.bookmarked_topics(1, self.database), [])

    def test_subject_filter_does_not_include_other_plans(self):
        self.submit_plan()
        self.assertNotIn(b"30-minute plan", self.client.get("/plans?subject=CN").data)
        self.assertIn(b"30-minute plan", self.client.get("/plans?subject=DBMS").data)

    def test_topic_search_by_alias_and_add_to_plan(self):
        response = self.client.get("/subjects?subject=DBMS&q=BCNF")
        self.assertIn(self.bcnf["name"].encode(), response.data)
        self.assertIn(b"/study/new?subject=DBMS", response.data)
        selected = self.client.get(f'/study/new?subject=DBMS&topic={self.bcnf["id"]}')
        self.assertIn(b'<h1 id="session-title">Create Study Session</h1>', selected.data)
        self.assertIn(f'"selected": ["{self.bcnf["id"]}"]'.encode(), selected.data)
        self.assertNotIn(b'class="study-banner"', selected.data)
        invalid = self.submit_plan(time_value="0", standalone="yes")
        self.assertEqual(invalid.status_code, 400)
        self.assertIn(b'<h1 id="session-title">Create Study Session</h1>', invalid.data)

    def test_subject_suggestions_find_partial_topic_across_units(self):
        expected = {"name": "K Means Clustering", "unit": "Unsupervised Learning"}
        for query in ("k mean", "k-mea", "kmeans"):
            with self.subTest(query=query):
                response = self.client.get("/api/subjects/ML/suggestions", query_string={"q": query})
                self.assertEqual(response.json[0], expected)
        self.assertEqual(self.client.get("/api/subjects/ML/suggestions?q=xyzzy").json, [])
        selected = self.client.get("/subjects", query_string={"subject": "ML", "q": expected["name"], "unit": expected["unit"]})
        self.assertIn(b"K Means Clustering", selected.data)
        self.assertNotIn(b"Introduction to Machine Learning", selected.data)

    def test_invalid_time_and_wrong_subject_are_rejected_without_saving(self):
        response = self.submit_plan(time_value="0")
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"between 1 minute and 24 hours", response.data)
        self.assertEqual(self.submit_plan(time_value="25", time_unit="hours").status_code, 400)
        self.assertEqual(self.submit_plan(time_value="24.0001", time_unit="hours").status_code, 400)
        self.assertEqual(self.submit_plan(time_value="1441").status_code, 400)
        response = self.submit_plan(subject="ML")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(db.list_plans(1, path=self.database), [])

    def test_maximum_duration_includes_full_material_for_selected_topic(self):
        short_plan = self.load_plan(self.submit_plan(time_value="12"))
        long_plan = self.load_plan(self.submit_plan(time_value="24", time_unit="hours"))
        short_block = next(item for item in short_plan["items"] if item["topic_id"] == self.bcnf["id"])
        long_block = next(item for item in long_plan["items"] if item["topic_id"] == self.bcnf["id"])
        self.assertEqual(long_plan["budget_minutes"], 1440)
        self.assertEqual(long_block["notes"]["note_level"], "Full topic notes")
        self.assertGreater(long_block["notes"]["word_count"], short_block["notes"]["word_count"])
        self.assertEqual(long_block["notes"]["explanations"], self.bcnf["explanations"])
        self.assertEqual(long_block["notes"]["practice_questions"], self.bcnf["practice_questions"])

    def test_same_topic_gains_notes_and_practice_as_session_time_increases(self):
        previous_words = 0
        previous_questions = 0
        for duration in (5, 10, 15, 20, 30, 60, 120):
            with self.subTest(minutes=duration):
                plan = self.load_plan(self.submit_plan(time_value=str(duration)))
                block = next(item for item in plan["items"] if item["topic_id"] == self.bcnf["id"])
                self.assertEqual(block["minutes"], duration)
                notes = block["notes"]
                self.assertGreater(notes["word_count"], previous_words)
                self.assertGreaterEqual(len(notes["practice_set"]), previous_questions)
                previous_words = notes["word_count"]
                previous_questions = len(notes["practice_set"])
        self.assertGreater(previous_questions, 2)
        page = self.client.get(f'/plans/{plan["plan_id"]}/notes/{self.bcnf["id"]}')
        self.assertIn(b"Related concepts", page.data)
        self.assertIn(b"Related concepts", self.client.get(f'/plans/{plan["plan_id"]}/export/md').data)

    def test_pdf_upload_renders_source_and_original_page(self):
        sentence = "BCNF requires every determinant in a nontrivial functional dependency to be a superkey."
        plan = self.load_plan(self.submit_plan(time_value="6", upload=(BytesIO(pdf_bytes(sentence)), "class-notes.pdf")))
        response = self.client.get(f'/plans/{plan["plan_id"]}/notes')
        self.assertIn(b"PDF + built-in support", response.data)
        self.assertIn(b"page 1", response.data)
        self.assertIn(sentence.encode(), response.data)

    def test_invalid_pdf_is_reported_and_missing_csrf_is_rejected(self):
        response = self.submit_plan(upload=(BytesIO(b"invalid"), "invalid.pdf"))
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"This file is not a readable PDF.", response.data)
        self.assertEqual(self.client.post("/plans", data={"subject": "DBMS"}).status_code, 400)
        self.assertEqual(db.list_plans(1, path=self.database), [])

    def test_adjust_inputs_and_idempotent_retry_preserve_original_snapshot(self):
        key = uuid4().hex
        original = self.load_plan(self.submit_plan(request_key=key, time_value="0.5", time_unit="hours"))
        retried = self.load_plan(self.submit_plan(request_key=key, time_value="0.5", time_unit="hours"))
        self.assertEqual(original["plan_id"], retried["plan_id"])
        adjust = self.client.get(f'/plans/{original["plan_id"]}/adjust')
        self.assertIn(b'value="0.5"', adjust.data)
        self.assertIn(b'value="hours" selected', adjust.data)
        self.assertIn(f'"selected": ["{self.bcnf["id"]}"]'.encode(), adjust.data)
        revised = self.load_plan(self.submit_plan(time_value="45"))
        self.assertNotEqual(original["plan_id"], revised["plan_id"])
        self.assertEqual(db.get_plan(1, original["plan_id"], self.database), original)

    def test_one_minute_covers_the_selected_topic_with_essentials(self):
        plan = self.load_plan(self.submit_plan(time_value="1"))
        block, = plan["items"]
        self.assertEqual((block["topic_id"], block["minutes"]), (self.bcnf["id"], 1))
        self.assertEqual(block["notes"]["note_level"], "Essentials")
        self.assertLessEqual(block["notes"]["word_count"], 100)
        response = self.client.get(f'/plans/{plan["plan_id"]}/notes')
        self.assertIn(b"Key ideas", response.data)
        self.assertNotIn(b"Worked example", response.data)
        self.assertGreaterEqual(len(block["notes"]["practice_set"]), 2)
        self.assertLess(response.data.index(b"Key ideas"), response.data.index(b"Practice Set"))
        self.assertLess(response.data.index(b"Practice Set"), response.data.index(b"<summary>Answers</summary>"))

    def test_progress_includes_pending_topics_and_deletes_only_owned_session(self):
        plan = self.load_plan(self.submit_plan(self.topics[:2], time_value="7"))
        other_plan = self.load_plan(self.submit_plan(time_value="6"))
        first, second = plan["items"]
        identifier = plan["plan_id"]
        self.post(f'/plans/{identifier}/notes/{first["topic_id"]}/session', {"completed": "yes"})
        history = self.client.get("/plans")
        self.assertIn(b"1 completed", history.data)
        self.assertIn(b"2 pending", history.data)
        self.assertIn(second["name"].encode(), history.data)

        route = f"/plans/{identifier}/delete"
        self.assertEqual(self.client.post(route).status_code, 400)
        self.post("/settings", {"action": "create", "display_name": "Different learner"})
        self.assertEqual(self.post(route, {}).status_code, 404)
        self.post("/settings", {"action": "switch", "profile": "1"})
        deleted = self.post(route, {"subject_filter": "DBMS"}, follow_redirects=True)
        self.assertIn(b"Study session deleted.", deleted.data)
        self.assertIn(b"1 pending", deleted.data)
        self.assertEqual(db.get_plan(1, identifier, self.database), None)
        self.assertIsNotNone(db.get_plan(1, other_plan["plan_id"], self.database))

    def test_legacy_notes_without_rich_fields_remain_readable(self):
        legacy = self.load_plan(self.submit_plan())
        legacy.pop("note_depth")
        legacy["items"][0]["notes"] = {
            "source": "Built-in notes", "summary": "Saved earlier notes",
            "example": "A legacy example.", "check_question": "Review this?", "check_answer": "Yes.",
        }
        identifier = db.save_plan(1, legacy, path=self.database)
        page = self.client.get(f"/plans/{identifier}/notes")
        self.assertIn(b"A legacy example.", page.data)
        self.assertIn(b"Review this?", page.data)

    def test_completion_offers_next_unfinished_topic(self):
        plan = self.load_plan(self.submit_plan(self.topics[:2], time_value="7"))
        first, second = plan["items"]
        route = f'/plans/{plan["plan_id"]}/notes/{first["topic_id"]}/session'
        response = self.post(route, {"completed": "yes", "study": "1"}, follow_redirects=True)
        self.assertIn(b"Next topic", response.data)
        self.assertIn(second["topic_id"].encode(), response.data)
