"""Acceptance checks for the shipped catalogue, notes and searchable aliases."""

import copy
import unittest

from smartstudy.catalog import load_catalog, search_topics, validate_catalog
from smartstudy.notes import build_notes


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.catalogs = load_catalog()
        self.by_subject = {catalog["subject"]["code"]: catalog for catalog in self.catalogs}

    def test_four_subjects_have_substantive_valid_topic_catalogues(self):
        self.assertEqual(set(self.by_subject), {"DBMS", "OS", "CN", "ML"})
        all_ids = set()
        for code, catalog in self.by_subject.items():
            with self.subTest(subject=code):
                validate_catalog(catalog)  # Includes required fields and DAG integrity.
                self.assertGreaterEqual(len(catalog["topics"]), 50)
                self.assertGreaterEqual(len({topic["unit"] for topic in catalog["topics"]}), 5)
                self.assertTrue(catalog["subject"]["sources"])
                for source in catalog["subject"]["sources"]:
                    self.assertTrue(source["label"].strip())
                    self.assertTrue(source["url"].startswith("https://"))
                for topic in catalog["topics"]:
                    self.assertNotIn(topic["id"], all_ids)
                    all_ids.add(topic["id"])
                    self.assertTrue(all(isinstance(point, str) and point.strip() for point in topic["key_points"]))
                    self.assertGreaterEqual(sum(len(point.split()) for point in topic["key_points"]), 20)
                    self.assertTrue(all(isinstance(alias, str) and alias.strip() for alias in topic["aliases"]))
                    # The shipped catalogue promises complete explanations for
                    # every topic, not just hand-picked demonstration entries.
                    with self.subTest(topic=topic["id"]):
                        self.assertEqual(len(topic["explanations"]), 3)
                        self.assertTrue(all(section["heading"].strip() and len(section["body"].split()) >= 40 for section in topic["explanations"]))
                        worked = topic["worked_example"]
                        self.assertTrue(worked["problem"].strip() and worked["answer"].strip())
                        self.assertGreaterEqual(len(worked["steps"]), 3)
                        self.assertTrue(all(step.strip() for step in worked["steps"]))
                        self.assertGreaterEqual(len(topic["common_mistakes"]), 2)
                        self.assertGreaterEqual(len(topic["practice_questions"]), 2)
                        self.assertTrue(all(question["question"].strip() and question["answer"].strip() for question in topic["practice_questions"]))
                        self.assertEqual(len(topic["recap"]), 3)
                        self.assertIsInstance(topic["formulas"], list)
                        full = build_notes(topic, 5, 3, detail_level="detailed")
                        self.assertGreaterEqual(full["word_count"], 340)
                        self.assertEqual(full["explanations"], topic["explanations"])
                        self.assertEqual(full["worked_example"], worked)
                        self.assertEqual(full["practice_questions"], topic["practice_questions"])

    def test_common_abbreviations_are_searchable(self):
        for code, query in [("DBMS", "BCNF"), ("OS", "FCFS"), ("CN", "DNS"), ("ML", "SVM")]:
            with self.subTest(subject=code, query=query):
                self.assertIn(code, self.by_subject)
                self.assertTrue(search_topics(self.by_subject[code]["topics"], query.lower()))

    def test_search_obeys_unit_filter_and_handles_no_match(self):
        for catalog in self.catalogs:
            topics = catalog["topics"]
            unit = topics[0]["unit"]
            self.assertEqual(search_topics(topics), topics)
            self.assertEqual(search_topics(topics, unit=unit), [topic for topic in topics if topic["unit"] == unit])
            self.assertEqual(search_topics(topics, "not_a_real_topic_984726"), [])

    def test_missing_notes_field_is_rejected_before_use(self):
        invalid = copy.deepcopy(self.catalogs[0])
        invalid["topics"][0].pop("summary")
        with self.assertRaises(ValueError):
            validate_catalog(invalid)


if __name__ == "__main__":
    unittest.main()
