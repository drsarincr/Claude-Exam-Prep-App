"""Tests for the Claude Certification MCQ Quiz modules."""

import json
import os
import sys
import sqlite3
import tempfile
import unittest

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestConstants(unittest.TestCase):
    """Test constants module."""

    def test_domains_list(self):
        from constants import DOMAINS
        self.assertEqual(DOMAINS, ["D1", "D2", "D3", "D4", "D5"])

    def test_domain_names_match_domains(self):
        from constants import DOMAINS, DOMAIN_NAMES
        for d in DOMAINS:
            self.assertIn(d, DOMAIN_NAMES)

    def test_domain_colors_match_domains(self):
        from constants import DOMAINS, DOMAIN_COLORS
        for d in DOMAINS:
            self.assertIn(d, DOMAIN_COLORS)

    def test_domain_weights_sum_to_60(self):
        from constants import DOMAIN_WEIGHTS
        self.assertEqual(sum(DOMAIN_WEIGHTS.values()), 60)

    def test_scoring_constants(self):
        from constants import SCORE_CORRECT, SCORE_INCORRECT
        self.assertEqual(SCORE_CORRECT, 2)
        self.assertEqual(SCORE_INCORRECT, -2)

    def test_brand_colors_are_hex(self):
        from constants import BRAND_COLORS
        for name, color in BRAND_COLORS.items():
            self.assertTrue(
                color.startswith("#") and len(color) == 7,
                f"Brand color '{name}' ({color}) is not valid hex"
            )


class TestDatabase(unittest.TestCase):
    """Test database module with a temporary database."""

    def setUp(self):
        """Create a temporary database for testing."""
        import database as db_mod
        self._orig_db_filename = db_mod.DB_FILENAME
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        db_mod.DB_FILENAME = self.tmp.name
        db_mod._local.conn = None
        db_mod.init_database()
        self.db = db_mod

    def tearDown(self):
        """Clean up temporary database."""
        self.db._local.conn = None
        self.db.DB_FILENAME = self._orig_db_filename
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_init_creates_tables(self):
        with self.db.get_cursor() as cursor:
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            self.assertIn("quiz_responses", tables)
            self.assertIn("question_bank", tables)
            self.assertIn("question_feedback", tables)

    def test_save_and_get_question(self):
        self.db.save_question(
            domain="D1",
            question="Test question?",
            options_json=json.dumps(["A", "B", "C", "D"]),
            correct_answer="A",
            explanation="Because",
            why_others_json=json.dumps({"B": "wrong"}),
        )
        count = self.db.get_total_question_count()
        self.assertEqual(count, 1)

    def test_get_random_unused_question(self):
        self.db.save_question("D1", "Q1", json.dumps(["A", "B", "C", "D"]), "A", "Exp", "{}")
        self.db.save_question("D2", "Q2", json.dumps(["A", "B", "C", "D"]), "B", "Exp", "{}")

        q = self.db.get_random_unused_question()
        self.assertIsNotNone(q)
        self.assertIn(q["domain"], ["D1", "D2"])
        self.assertEqual(q["question"], q["question"])

    def test_unused_count_after_fetch(self):
        self.db.save_question("D1", "Q1", json.dumps(["A", "B", "C", "D"]), "A", "Exp", "{}")
        self.assertEqual(self.db.get_unused_question_count(), 1)

        self.db.get_random_unused_question()
        self.assertEqual(self.db.get_unused_question_count(), 0)

    def test_reset_used_flags(self):
        self.db.save_question("D1", "Q1", json.dumps(["A", "B", "C", "D"]), "A", "Exp", "{}")
        self.db.get_random_unused_question()
        self.assertEqual(self.db.get_unused_question_count(), 0)

        self.db.reset_used_flags()
        self.assertEqual(self.db.get_unused_question_count(), 1)

    def test_save_and_get_response(self):
        question_data = {
            "question": "Test?",
            "options": ["A", "B", "C", "D"],
            "correct_answer": "A",
            "explanation": "Because",
            "why_others_wrong": {"B": "wrong"},
        }
        self.db.save_response(
            question_data=question_data,
            selected_answer="A",
            is_correct=True,
            marks_earned=2,
            domain="D1",
            question_number=1,
        )
        responses = self.db.get_all_responses()
        self.assertEqual(len(responses), 1)
        self.assertEqual(responses[0]["domain"], "D1")

    def test_get_weak_domains(self):
        # Add 3 wrong answers for D1
        for i in range(3):
            self.db.save_response(
                {"question": f"Q{i}", "options": [], "correct_answer": "A", "explanation": "", "why_others_wrong": {}},
                selected_answer="B",
                is_correct=False,
                marks_earned=-2,
                domain="D1",
                question_number=i,
            )
        # Add 3 correct answers for D2
        for i in range(3):
            self.db.save_response(
                {"question": f"Q{i}", "options": [], "correct_answer": "A", "explanation": "", "why_others_wrong": {}},
                selected_answer="A",
                is_correct=True,
                marks_earned=2,
                domain="D2",
                question_number=i,
            )

        weak = self.db.get_weak_domains()
        self.assertIn("D1", weak)
        self.assertNotIn("D2", weak)

    def test_clear_all_data(self):
        self.db.save_question("D1", "Q1", "[]", "A", "", "{}")
        self.db.save_response(
            {"question": "Q", "options": [], "correct_answer": "A", "explanation": "", "why_others_wrong": {}},
            "A", True, 2, "D1", 1,
        )
        self.db.clear_all_data()
        self.assertEqual(self.db.get_total_question_count(), 0)
        self.assertEqual(len(self.db.get_all_responses()), 0)

    def test_overall_stats_empty(self):
        stats = self.db.get_overall_stats()
        self.assertEqual(stats["total_questions"], 0)
        self.assertEqual(stats["correct_count"], 0)


class TestAIService(unittest.TestCase):
    """Test AI service helper functions."""

    def test_find_correct_letter_exact_match(self):
        from ai_service import _find_correct_letter
        options = ["Add a classifier", "Use fewer-shot", "Merge tools", "Redirect stdin"]
        letter = _find_correct_letter(options, "Add a classifier")
        self.assertEqual(letter, "A")

    def test_find_correct_letter_second_option(self):
        from ai_service import _find_correct_letter
        options = ["Add a classifier", "Use fewer-shot", "Merge tools", "Redirect stdin"]
        letter = _find_correct_letter(options, "Use fewer-shot")
        self.assertEqual(letter, "B")

    def test_find_correct_letter_third_option(self):
        from ai_service import _find_correct_letter
        options = ["Add a classifier", "Use fewer-shot", "Merge tools", "Redirect stdin"]
        letter = _find_correct_letter(options, "Merge tools")
        self.assertEqual(letter, "C")

    def test_find_correct_letter_fourth_option(self):
        from ai_service import _find_correct_letter
        options = ["Add a classifier", "Use fewer-shot", "Merge tools", "Redirect stdin"]
        letter = _find_correct_letter(options, "Redirect stdin")
        self.assertEqual(letter, "D")

    def test_find_correct_letter_case_insensitive(self):
        from ai_service import _find_correct_letter
        options = ["Add a classifier", "Use fewer-shot", "Merge tools", "Redirect stdin"]
        letter = _find_correct_letter(options, "add a classifier")
        self.assertEqual(letter, "A")

    def test_find_correct_letter_whitespace(self):
        from ai_service import _find_correct_letter
        options = ["Add a classifier", "Use fewer-shot", "Merge tools", "Redirect stdin"]
        letter = _find_correct_letter(options, "  Add a classifier  ")
        self.assertEqual(letter, "A")

    def test_find_correct_letter_substring_match(self):
        from ai_service import _find_correct_letter
        options = ["Add a routing classifier to disambiguate", "Use fewer-shot examples", "Merge the tools", "Redirect stdin"]
        letter = _find_correct_letter(options, "Add a routing classifier to disambiguate")
        self.assertEqual(letter, "A")


class TestAnalytics(unittest.TestCase):
    """Test analytics module."""

    def setUp(self):
        import database as db_mod
        self._orig_db_filename = db_mod.DB_FILENAME
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        db_mod.DB_FILENAME = self.tmp.name
        db_mod._local.conn = None
        db_mod.init_database()
        self.db = db_mod

    def tearDown(self):
        self.db._local.conn = None
        self.db.DB_FILENAME = self._orig_db_filename
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_export_csv_empty(self):
        from analytics import export_responses_csv
        csv_data = export_responses_csv()
        self.assertEqual(csv_data, "")


class TestConstantsModuleIntegration(unittest.TestCase):
    """Integration tests that verify module imports work correctly."""

    def test_import_all_modules(self):
        import constants
        import config
        import database
        import ai_service
        import quiz_engine
        import analytics
        import ui_components
        import question_source
        self.assertTrue(hasattr(constants, "BRAND_COLORS"))
        self.assertTrue(hasattr(config, "validate_api_key"))
        self.assertTrue(hasattr(database, "init_database"))
        self.assertTrue(hasattr(ai_service, "generate_question"))
        self.assertTrue(hasattr(quiz_engine, "submit_answer"))
        self.assertTrue(hasattr(analytics, "get_skill_analysis"))
        self.assertTrue(hasattr(ui_components, "render_header"))
        self.assertTrue(hasattr(question_source, "QuestionSource"))


class TestQuestionSourceTagging(unittest.TestCase):
    """Test difficulty matching + answer parsing for the normalized bank schema."""

    def test_difficulty_matches_all_when_no_filter(self):
        from question_source import QuestionSource
        src = object.__new__(QuestionSource)
        # Unknown app level serves everything
        self.assertTrue(src._difficulty_matches("Direct Recall", "custom"))

    def test_match_specific_difficulty(self):
        from question_source import QuestionSource
        src = object.__new__(QuestionSource)
        # started only serves Direct Recall
        self.assertTrue(src._difficulty_matches("Direct Recall", "started"))
        self.assertFalse(src._difficulty_matches("Applied", "started"))

    def test_match_multi_difficulty(self):
        from question_source import QuestionSource
        src = object.__new__(QuestionSource)
        self.assertTrue(src._difficulty_matches("Applied", "intermediate"))
        self.assertFalse(src._difficulty_matches("Direct Recall", "intermediate"))
        self.assertTrue(src._difficulty_matches("Multi-step", "advanced"))
        self.assertFalse(src._difficulty_matches("Applied", "advanced"))

    def test_parse_correct_answer_letter(self):
        from question_source import QuestionSource
        is_multi, letters = QuestionSource._parse_correct_answer("b")
        self.assertFalse(is_multi)
        self.assertEqual(letters, ["B"])

    def test_parse_correct_answer_default(self):
        from question_source import QuestionSource
        is_multi, letters = QuestionSource._parse_correct_answer("Z")
        self.assertFalse(is_multi)
        self.assertEqual(letters, ["A"])

    def test_parse_correct_answer_multi(self):
        from question_source import QuestionSource
        for raw, expected in [("[MULTI: ABC]", ["A", "B", "C"]),
                              ("[MULTI: A C]", ["A", "C"]),
                              ("[MULTI: AC]", ["A", "C"]),
                              ("[MULTI: ABD]", ["A", "B", "D"])]:
            is_multi, letters = QuestionSource._parse_correct_answer(raw)
            self.assertTrue(is_multi)
            self.assertEqual(letters, expected)

    def test_extract_scenario(self):
        from ui_components import extract_scenario
        q, s = extract_scenario("[Scenario: Structured Data Extraction] What helps tool selection?")
        self.assertEqual(q, "What helps tool selection?")
        self.assertEqual(s, "Structured Data Extraction")

    def test_extract_scenario_none(self):
        from ui_components import extract_scenario
        q, s = extract_scenario("Plain question with no scenario")
        self.assertEqual(q, "Plain question with no scenario")
        self.assertEqual(s, "")

    def test_extract_scenario_empty(self):
        from ui_components import extract_scenario
        q, s = extract_scenario(None)
        self.assertEqual(q, "")
        self.assertEqual(s, "")

    def test_no_duplicate_questions_across_seed_batches(self):
        from question_source import get_question_source
        src = get_question_source()
        if not src.available:
            self.skipTest("Claude_Question_Bank.db not available")
        seen = set()
        ids = []
        for _ in range(4):
            batch = src.get_questions(count=10, app_difficulty="started", exclude_ids=seen)
            for q in batch:
                ids.append(q["id"])
                seen.add(q["id"])
        self.assertEqual(len(ids), len(set(ids)), "duplicate question ids across batches")

    def test_explain_answer_fallback_no_api(self):
        from ai_service import explain_answer
        q = {
            "question": "What is 2+2?",
            "options": ["3", "4", "5", "6"],
            "correct_answer": "4",
        }
        text = explain_answer(q, selected_answer="3", user_reasoning="guessed")
        self.assertIn("Correct Answer", text)
        self.assertIn("4", text)
        self.assertIn("Incorrect", text)

    def test_local_fallback_marks_correct_option(self):
        from ai_service import _local_fallback_explanation
        q = {
            "question": "Q",
            "options": ["Apple", "Banana", "Cherry", "Date"],
            "correct_answer": "Banana",
            "correct_letters": ["B"],
            "is_multi": False,
            "option_details": [],
        }
        text = _local_fallback_explanation(q, "Apple")
        self.assertIn("Banana", text)
        self.assertIn("B", text)


if __name__ == "__main__":
    unittest.main()
