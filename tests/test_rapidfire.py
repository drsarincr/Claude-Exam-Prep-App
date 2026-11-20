"""Unit tests for the Rapidfire adaptive learning engine."""

import unittest
from unittest.mock import MagicMock, patch
import streamlit as st

from rapidfire_engine import (
    DIFFICULTY_LEVELS,
    init_rapidfire_state,
    get_adaptive_domain_and_difficulty,
    submit_rapid_answer,
    _create_live_fallback_question,
)


class TestRapidfireEngine(unittest.TestCase):
    """Test suite for rapidfire_engine."""

    def setUp(self):
        # Clear Streamlit session state keys
        keys_to_clear = [k for k in st.session_state.keys() if k.startswith("rapid_")]
        for k in keys_to_clear:
            del st.session_state[k]
        init_rapidfire_state()

    def test_init_state(self):
        """Verify initial state is set correctly."""
        self.assertIsNone(st.session_state.rapid_mode)
        self.assertEqual(st.session_state.rapid_domain_levels["D1"], 1)
        self.assertEqual(st.session_state.rapid_domain_levels["D5"], 1)
        self.assertIsNone(st.session_state.rapid_weak_focus)

    def test_adaptive_difficulty_escalation(self):
        """When an answer is wrong, the domain level should escalate and become the weak focus."""
        st.session_state.rapid_current_question = {
            "id": 12345,
            "domain": "D2",
            "topic": "Tool Design",
            "question": "What is the best way to handle tool errors?",
            "options": ["Return structured error context", "Crash silently", "Ignore", "Loop"],
            "correct_answer": "Return structured error context",
            "explanation": "Official guidelines recommend structured error context.",
        }
        st.session_state.rapid_mode = "practice"

        # Submit WRONG answer
        with patch("rapidfire_engine.save_response"), patch("rapidfire_engine.explain_answer", return_value="Critique"):
            submit_rapid_answer("Crash silently")

        # D2 should now be at Level 2 (escalated from Level 1)
        self.assertEqual(st.session_state.rapid_domain_levels["D2"], 2)
        self.assertEqual(st.session_state.rapid_weak_focus, "D2")
        self.assertEqual(st.session_state.rapid_feedback, "incorrect")

        # Check next domain choice prioritizes D2 at Level 2
        domain, level = get_adaptive_domain_and_difficulty()
        self.assertEqual(domain, "D2")
        self.assertEqual(level, 2)

        # Another miss should escalate to Level 3
        with patch("rapidfire_engine.save_response"), patch("rapidfire_engine.explain_answer", return_value="Critique"):
            submit_rapid_answer("Ignore")
        self.assertEqual(st.session_state.rapid_domain_levels["D2"], 3)

    def test_fallback_question_generation(self):
        """Verify live fallback question produces a complete 4-option question."""
        q = _create_live_fallback_question("D3", 3, "CLAUDE.md hierarchy")
        self.assertEqual(q["domain"], "D3")
        self.assertEqual(len(q["options"]), 4)
        self.assertIn(q["correct_answer"], q["options"])
        self.assertEqual(q["difficulty_level"], 3)
        self.assertTrue(len(q["explanation"]) > 0)


if __name__ == "__main__":
    unittest.main()
