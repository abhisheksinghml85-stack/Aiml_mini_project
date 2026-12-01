"""SQLite integration checks using isolated temporary databases."""

import copy
import sqlite3
import tempfile
import unittest
from pathlib import Path

from smartstudy import db
from smartstudy.planner import build_plan


def sample_catalog(code, names):
    topics = []
    for index, name in enumerate(names):
        topics.append({
            "id": f"{code.lower()}_{index}", "subject": code, "name": name,
            "unit": "Foundations", "aliases": [], "difficulty": 2,
            "full_minutes": 20, "prerequisites": [],
            "summary": f"Original notes for {name}.",
            "key_points": ["A useful original study point."],
            "example": "A short worked example.", "remember": "Review the assumptions.",
            "check_question": "What is the main idea?", "check_answer": "Explain the main idea in your own words.",
        })
    return {
        "subject": {"code": code, "name": code, "description": "Test subject", "sources": []},
        "topics": topics,
    }


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "test.sqlite3"
        self.catalogs = [sample_catalog("DBMS", ["Keys", "Normalization"]), sample_catalog("OS", ["Processes"])]
        db.initialize(self.catalogs, self.path)

    def tearDown(self):
        self.directory.cleanup()

    def plan(self, subject="DBMS"):
        topics = next(catalog["topics"] for catalog in self.catalogs if catalog["subject"]["code"] == subject)
        key = topics[0]["id"]
        plan = build_plan(topics, [key], {key: 2}, 20)
        plan["inputs"] = {"confidence": {key: 2}, "selected_ids": [key]}
        plan["items"][0]["notes"] = {
            "summary": "Original saved definition.",
            "bullets": [{"text": "Original PDF excerpt.", "page": 3, "source": "Uploaded PDF"}],
            "source": "PDF + built-in support", "source_name": "chapter.pdf",
        }
        return plan

    def count_rows(self, table):
        # Table names are fixed constants from this test suite, never user input.
        with db.connection(self.path) as conn:
            return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def test_initialize_is_idempotent_and_preserves_history(self):
        plan = self.plan()
        plan_id = db.save_plan(1, plan, path=self.path)
        key = plan["items"][0]["topic_id"]
        db.complete_session(1, plan_id, key, 18, 4, self.path)
        revised = copy.deepcopy(self.catalogs)
        revised[0]["topics"][0]["summary"] = "Updated catalogue notes."
        db.initialize(revised, self.path)
        db.initialize(revised, self.path)
        self.assertEqual(self.count_rows("Students"), 1)
        self.assertEqual(self.count_rows("Subjects"), 2)
        self.assertEqual(self.count_rows("Topics"), 3)
        self.assertEqual(self.count_rows("SchemaMigrations"), len(db.MIGRATIONS))
        saved = db.get_plan(1, plan_id, self.path)
        self.assertEqual(saved["items"][0]["notes"]["summary"], "Original saved definition.")
        self.assertEqual(saved["items"][0]["status"], "completed")
        self.assertEqual(saved["items"][0]["actual_minutes"], 18)
        self.assertEqual(db.topics("DBMS", self.path)[0]["summary"], "Updated catalogue notes.")

    def test_saved_snapshot_roundtrip_is_independent_of_python_inputs(self):
        plan = self.plan()
        plan_id = db.save_plan(1, plan, path=self.path)
        plan["items"][0]["notes"]["bullets"][0]["text"] = "Changed after saving."
        saved = db.get_plan(1, plan_id, self.path)
        self.assertEqual(saved["plan_id"], plan_id)
        self.assertTrue(saved["created_at"])
        self.assertEqual(saved["items"][0]["notes"]["bullets"][0], {"text": "Original PDF excerpt.", "page": 3, "source": "Uploaded PDF"})
        self.assertEqual(saved["inputs"]["confidence"], {"dbms_0": 2})
        self.assertEqual(saved["items"][0]["status"], "planned")
        self.assertEqual(saved["items"][0]["actual_minutes"], None)

    def test_cross_subject_plan_insertion_rolls_back_every_row(self):
        original_id = db.save_plan(1, self.plan(), path=self.path)
        invalid = self.plan()
        invalid["items"][0]["topic_id"] = "os_0"
        with self.assertRaises(sqlite3.IntegrityError):
            db.save_plan(1, invalid, path=self.path)
        self.assertEqual(self.count_rows("StudyPlans"), 1)
        self.assertEqual(self.count_rows("PlanItems"), 1)
        self.assertIsNotNone(db.get_plan(1, original_id, self.path))

    def test_cross_subject_catalogue_change_rolls_back(self):
        invalid = copy.deepcopy(self.catalogs)
        invalid[0]["subject"]["name"] = "This update must roll back"
        invalid[1]["topics"][0]["id"] = "dbms_0"
        with self.assertRaises(ValueError):
            db.initialize(invalid, self.path)
        self.assertEqual(db.subjects(self.path)[0]["name"], "DBMS")
        self.assertEqual([item["id"] for item in db.topics("OS", self.path)], ["os_0"])

    def test_unknown_student_cannot_create_orphan_plan(self):
        with self.assertRaises(sqlite3.IntegrityError):
            db.save_plan(999, self.plan(), path=self.path)
        self.assertEqual(self.count_rows("StudyPlans"), 0)
        self.assertEqual(self.count_rows("PlanItems"), 0)

    def test_profile_ownership_is_enforced_for_reads_and_mutations(self):
        other = db.add_student("Another student", self.path)
        plan_id = db.save_plan(1, self.plan(), path=self.path)
        self.assertIsNone(db.get_plan(other, plan_id, self.path))
        self.assertEqual(db.list_plans(other, path=self.path), [])
        self.assertEqual(db.activity(other, path=self.path), [])
        with self.assertRaisesRegex(ValueError, "selected profile"):
            db.start_session(other, plan_id, "dbms_0", self.path)
        with self.assertRaisesRegex(ValueError, "selected profile"):
            db.complete_session(other, plan_id, "dbms_0", 20, 4, self.path)
        self.assertEqual(db.get_plan(1, plan_id, self.path)["items"][0]["status"], "planned")

    def test_start_and_completion_are_idempotent(self):
        plan_id = db.save_plan(1, self.plan(), path=self.path)
        db.start_session(1, plan_id, "dbms_0", self.path)
        started_at = db.get_plan(1, plan_id, self.path)["items"][0]["started_at"]
        db.start_session(1, plan_id, "dbms_0", self.path)
        self.assertEqual(db.get_plan(1, plan_id, self.path)["items"][0]["started_at"], started_at)
        self.assertTrue(db.complete_session(1, plan_id, "dbms_0", 17, 4, self.path))
        self.assertFalse(db.complete_session(1, plan_id, "dbms_0", 999, 1, self.path))
        db.start_session(1, plan_id, "dbms_0", self.path)
        item = db.get_plan(1, plan_id, self.path)["items"][0]
        self.assertEqual(item["status"], "completed")
        self.assertEqual(item["actual_minutes"], 17)
        self.assertEqual(item["confidence_after"], 4)
        self.assertEqual(item["confidence"], 2, "Completing a session must not rewrite original confidence.")
        self.assertEqual(item["started_at"], started_at)
        self.assertEqual(db.list_plans(1, path=self.path)[0]["completed"], 1)
        self.assertEqual(db.list_plans(1, path=self.path)[0]["actual_minutes"], 17)
        self.assertEqual(len(db.activity(1, path=self.path)), 1)

    def test_invalid_recorded_minutes_or_confidence_do_not_change_state(self):
        plan_id = db.save_plan(1, self.plan(), path=self.path)
        for minutes in [-1, 0, 1441, 1.5, True, None]:
            with self.subTest(minutes=minutes), self.assertRaises(ValueError):
                db.complete_session(1, plan_id, "dbms_0", minutes, 3, self.path)
        for confidence in [0, 6, 2.5, True]:
            with self.subTest(confidence=confidence), self.assertRaises(ValueError):
                db.complete_session(1, plan_id, "dbms_0", 20, confidence, self.path)
        item = db.get_plan(1, plan_id, self.path)["items"][0]
        self.assertEqual(item["status"], "planned")
        self.assertIsNone(item["actual_minutes"])

    def test_request_key_saves_once_per_profile(self):
        plan = self.plan()
        first = db.save_plan(1, plan, "same-submit", self.path)
        second = db.save_plan(1, plan, "same-submit", self.path)
        self.assertEqual(first, second)
        self.assertEqual(self.count_rows("StudyPlans"), 1)
        other = db.add_student("Second profile", self.path)
        third = db.save_plan(other, plan, "same-submit", self.path)
        self.assertNotEqual(first, third)
        self.assertEqual(len(db.list_plans(1, path=self.path)), 1)
        self.assertEqual(len(db.list_plans(other, path=self.path)), 1)

    def test_subject_filters_do_not_mix_history(self):
        dbms_id = db.save_plan(1, self.plan("DBMS"), path=self.path)
        os_id = db.save_plan(1, self.plan("OS"), path=self.path)
        db.complete_session(1, dbms_id, "dbms_0", 10, 4, self.path)
        db.complete_session(1, os_id, "os_0", 12, 3, self.path)
        self.assertEqual([item["plan_id"] for item in db.list_plans(1, "DBMS", self.path)], [dbms_id])
        self.assertEqual([item["plan_id"] for item in db.list_plans(1, "OS", self.path)], [os_id])
        self.assertEqual(sum(item["actual_minutes"] for item in db.activity(1, "DBMS", self.path)), 10)
        self.assertEqual(sum(item["actual_minutes"] for item in db.activity(1, "OS", self.path)), 12)

    def test_budget_inconsistency_and_duplicate_topic_are_rejected(self):
        for field, value in [("budget_minutes", 0), ("budget_minutes", True), ("allocated_minutes", 999), ("remaining_minutes", 999)]:
            plan = self.plan()
            plan[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                db.save_plan(1, plan, path=self.path)
        plan = self.plan()
        plan["items"].append(copy.deepcopy(plan["items"][0]))
        plan["budget_minutes"] = plan["allocated_minutes"] = sum(item["minutes"] for item in plan["items"])
        plan["remaining_minutes"] = 0
        with self.assertRaises(ValueError):
            db.save_plan(1, plan, path=self.path)
        self.assertEqual(self.count_rows("StudyPlans"), 0)

    def test_unknown_subject_and_duplicate_profile_have_clear_errors(self):
        with self.assertRaises(ValueError):
            db.topics("NOT_A_SUBJECT", self.path)
        with self.assertRaises(ValueError):
            db.add_student(" demo student ", self.path)
        with self.assertRaises(ValueError):
            db.add_student(" ", self.path)

    def test_profile_text_is_parameterized(self):
        name = "O'Brien; DROP TABLE Students; --"
        student_id = db.add_student(name, self.path)
        self.assertEqual(self.count_rows("Students"), 2)
        self.assertEqual(next(row["display_name"] for row in db.students(self.path) if row["student_id"] == student_id), name)

    def test_future_schema_version_is_not_silently_rewritten(self):
        plan_id = db.save_plan(1, self.plan(), path=self.path)
        with db.connection(self.path) as conn:
            conn.execute("INSERT INTO SchemaMigrations VALUES (?,?)", (999, db.now_utc()))
        with self.assertRaisesRegex(ValueError, "newer app version"):
            db.initialize(self.catalogs, self.path)
        self.assertIsNotNone(db.get_plan(1, plan_id, self.path))


if __name__ == "__main__":
    unittest.main()
