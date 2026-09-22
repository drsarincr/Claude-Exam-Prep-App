"""Question source - reads pre-generated questions from Claude_Question_Bank.db.

The 25,000-question bank uses a normalized schema:
- questions (question_text, domain 'D1'-'D5', correct_answer letter OR '[MULTI: ABC]',
  difficulty 'Direct Recall' | 'Applied' | 'Multi-step', rich teaching fields)
- options (4 per question, each with its own why_wrong rationale)
- tags + question_tags

Multi-select questions are encoded as correct_answer = '[MULTI: ABC]'.
Difficulty is a real column that maps onto the app's Starter/Intermediate/Advanced.
"""

import os
import random
import re
import sqlite3
from typing import Optional

from constants import DOMAINS, DOMAIN_WEIGHTS, get_logger

logger = get_logger("question_source")

MULTI_PREFIX = "[MULTI:"
_MULTI_RE = re.compile(r"\[\s*MULTI\s*:\s*([A-D,;.\s]+?)\s*\]", re.IGNORECASE)


class QuestionSource:
    """Provides questions from the local Claude_Question_Bank.db file."""

    # Difficulty values in the DB
    DIFF_DIRECT_RECALL = "Direct Recall"
    DIFF_APPLIED = "Applied"
    DIFF_MULTI_STEP = "Multi-step"
    ALL_DIFFICULTIES = [DIFF_DIRECT_RECALL, DIFF_APPLIED, DIFF_MULTI_STEP]

    # Map app difficulty levels to DB difficulty values.
    # Starter = Direct Recall, Intermediate = Applied, Advanced = Multi-step.
    APP_TO_DB_DIFFICULTY = {
        "started": [DIFF_DIRECT_RECALL],
        "intermediate": [DIFF_APPLIED],
        "advanced": [DIFF_MULTI_STEP],
    }

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            from path_utils import get_question_db_path
            db_path = get_question_db_path()

        self.db_path = db_path
        self.available = db_path is not None and os.path.exists(db_path)
        if self.available:
            logger.info("Using question source: %s", db_path)
        else:
            logger.warning("Question bank not found - will fall back to AI generation")

    def connect(self):
        """Open a fresh read-only connection.

        A new connection is created on every call because Streamlit reruns a
        script on different threads; a single cached connection would raise
        'SQLite objects created in a thread can only be used in that same
        thread'. Local queries are quick so this is cheap.
        """
        if not self.available:
            return None
        conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _parse_correct_answer(correct_answer) -> tuple:
        """Parse the DB correct_answer column.

        Returns (is_multi, letters) where letters is an ordered list of valid
        option letters (e.g. ['C'] for single, ['A', 'C'] for multi).
        """
        raw = str(correct_answer or "").strip()
        match = _MULTI_RE.search(raw)
        if match:
            inner = re.sub(r"[^A-Da-d]", "", match.group(1))
            letters = [ch.upper() for ch in inner if ch.upper() in "ABCD"]
            if letters:
                return True, letters
        letter = raw.upper().strip()
        return False, [letter if letter in "ABCD" else "A"]

    @staticmethod
    def _normalize_domain(domain) -> Optional[str]:
        """Accept int (1-5) or 'D1'..'D5' and return the 'D?' string form."""
        if domain is None:
            return None
        if isinstance(domain, str):
            d = domain.strip().upper()
            if d in DOMAINS:
                return d
        try:
            num = int(domain)
        except (TypeError, ValueError):
            return None
        return f"D{num}" if 1 <= num <= 5 else None

    def _difficulty_matches(self, difficulty_label: str, app_difficulty) -> bool:
        """Check whether a DB difficulty label is served by an app difficulty level."""
        wanted = self.APP_TO_DB_DIFFICULTY.get(app_difficulty, self.ALL_DIFFICULTIES)
        return difficulty_label in wanted

    def get_stats(self):
        """Return distribution statistics for debugging/UI."""
        if not self.available:
            return None
        conn = self.connect()
        if conn is None:
            return None
        try:
            c = conn.cursor()
            total = c.execute("SELECT COUNT(*) as t FROM questions").fetchone()["t"]
            diff = {
                r["difficulty"]: r["c"]
                for r in c.execute("SELECT difficulty, COUNT(*) as c FROM questions GROUP BY difficulty")
            }
            dom = {
                f"D{i + 1}": c.execute("SELECT COUNT(*) as c FROM questions WHERE domain = ?", (f"D{i + 1}",)).fetchone()["c"]
                for i in range(5)
            }
            multi = c.execute(
                "SELECT COUNT(*) as c FROM questions WHERE instr(upper(correct_answer), '[MULTI') > 0"
            ).fetchone()["c"]
            return {"total": total, "difficulty": diff, "domains": dom, "multi_select": multi}
        finally:
            conn.close()

    def _query(self, domain, difficulty_filter, limit: int,
               exclude_ids: Optional[set] = None):
        """Query questions by domain and difficulty, hydrating options + tags."""
        conn = self.connect()
        if conn is None:
            return []
        exclude_ids = exclude_ids or set()

        try:
            sql = "SELECT * FROM questions WHERE 1=1"
            params = []

            d = self._normalize_domain(domain)
            if d:
                sql += " AND domain = ?"
                params.append(d)

            if difficulty_filter:
                placeholders = ",".join("?" * len(difficulty_filter))
                sql += f" AND difficulty IN ({placeholders})"
                params.extend(list(difficulty_filter))

            if exclude_ids:
                placeholders = ",".join("?" * len(exclude_ids))
                sql += f" AND id NOT IN ({placeholders})"
                params.extend(list(exclude_ids))

            sql += " ORDER BY RANDOM() LIMIT ?"
            params.append(max(1, int(limit)))

            c = conn.cursor()
            c.execute(sql, params)
            rows = c.fetchall()
            if not rows:
                return []

            return self._hydrate_questions(conn, rows)
        finally:
            conn.close()

    def _hydrate_questions(self, conn, rows) -> list:
        """Hydrate raw question rows (options + tags) into quiz dicts."""
        if not rows:
            return []
        c = conn.cursor()
        ids = [r["id"] for r in rows]
        qmarks = ",".join("?" * len(ids))

        c.execute(f"SELECT * FROM options WHERE question_id IN ({qmarks}) ORDER BY id", ids)
        opts_by_q = {}
        for o in c.fetchall():
            opts_by_q.setdefault(o["question_id"], []).append(o)

        c.execute(
            f"SELECT qt.question_id, t.tag_name FROM question_tags qt "
            f"JOIN tags t ON t.id = qt.tag_id WHERE qt.question_id IN ({qmarks})",
            ids,
        )
        tags_by_q = {}
        for r in c.fetchall():
            tags_by_q.setdefault(r["question_id"], []).append(r["tag_name"])

        return [
            self._to_question_dict(r, opts_by_q.get(r["id"], []), tags_by_q.get(r["id"], []))
            for r in rows
        ]

    def get_questions_by_topic(self, learning_path: str, count: int,
                               exclude_ids: Optional[set] = None) -> list:
        """Get random questions sharing the same learning_path (topic).

        Used by Expertise mode to drill a topic the user struggled with.
        """
        conn = self.connect()
        if conn is None or not learning_path:
            return []
        exclude_ids = exclude_ids or set()
        try:
            sql = "SELECT * FROM questions WHERE learning_path = ?"
            params = [learning_path]
            if exclude_ids:
                placeholders = ",".join("?" * len(exclude_ids))
                sql += f" AND id NOT IN ({placeholders})"
                params.extend(list(exclude_ids))
            sql += " ORDER BY RANDOM() LIMIT ?"
            params.append(max(1, int(count)))
            c = conn.cursor()
            c.execute(sql, params)
            rows = c.fetchall()
            return self._hydrate_questions(conn, rows)
        finally:
            conn.close()

    def _to_question_dict(self, row, option_rows, tag_names):
        """Convert a question row (plus its options/tags) into the quiz dict format."""
        letters_order = ["A", "B", "C", "D"]
        opts_by_letter = {o["option_letter"]: o for o in option_rows}
        ordered = [opts_by_letter.get(L) for L in letters_order if opts_by_letter.get(L)]
        options = [o["option_text"] for o in ordered]

        is_multi, correct_letters = self._parse_correct_answer(row["correct_answer"])
        text_by_letter = {o["option_letter"]: o["option_text"] for o in ordered}
        correct_texts = [text_by_letter[L] for L in correct_letters if L in text_by_letter]

        why_others = {}
        option_details = []
        for o in ordered:
            letter = o["option_letter"]
            is_correct = letter in correct_letters
            why_wrong = (o["why_wrong"] or "").strip()
            if not is_correct:
                why_others[o["option_text"]] = why_wrong or "This option is not the correct answer."
            option_details.append({
                "letter": letter,
                "text": o["option_text"],
                "is_correct": is_correct,
                "why_wrong": why_wrong,
            })

        correct_answer = correct_texts if is_multi else (correct_texts[0] if correct_texts else "")
        correct_display = ", ".join(correct_letters) if correct_letters else ""

        return {
            "id": row["id"],
            "question_number": row["question_number"],
            "domain": row["domain"],
            "question": row["question_text"],
            "scenario": row["scenario"] or "",
            "options": options,
            "option_details": option_details,
            "correct_answer": correct_answer,
            "correct_letters": correct_letters,
            "correct_answer_display": correct_display,
            "is_multi": is_multi,
            "why_correct": row["why_correct"] or "",
            "common_mistake": row["common_mistake"] or "",
            "key_concept": row["key_concept"] or "",
            "real_world_impact": row["real_world_impact"] or "",
            "related_concept": row["related_concept"] or "",
            "tricky_parts": row["tricky_parts"] or "",
            "confidence_score": row["confidence_score"],
            "learning_path": row["learning_path"] or "",
            "difficulty": row["difficulty"],
            "explanation": self._build_default_explanation(row, correct_letters, why_others),
            "why_others_wrong": why_others,
            "tags": [t for t in tag_names or []],
            "subconcept": row["learning_path"] or "",
            "source": "db",
        }

    @staticmethod
    def _build_default_explanation(row, correct_letters, why_others) -> str:
        """Build a rich default explanation from the bank's teaching fields."""
        parts = []
        if row["why_correct"]:
            parts.append("Why this is correct: " + row["why_correct"])
        if row["common_mistake"]:
            parts.append("Common mistake: " + row["common_mistake"])
        if row["key_concept"]:
            parts.append("Key concept: " + row["key_concept"])
        if row["real_world_impact"]:
            parts.append("Real-world impact: " + row["real_world_impact"])
        if len(correct_letters) == 1 and why_others:
            others = "; ".join(f"'{k}': {v}" for k, v in list(why_others.items())[:3])
            parts.append("Why other options are wrong: " + others)
        display = ", ".join(correct_letters) if correct_letters else "?"
        return "\n\n".join(parts) or f"Correct answer: {display}."

    def get_questions(self, count: int, app_difficulty: str = "started",
                      weak_domains: Optional[list] = None,
                      exclude_ids: Optional[set] = None) -> list:
        """Get a batch of questions based on app difficulty and weak areas.

        - 'started': Direct Recall questions, balanced across all domains
        - 'intermediate': Applied questions, balanced across all domains
        - 'advanced': Multi-step questions, prioritizing weak domains
        """
        if not self.available:
            return []

        difficulty_filter = self.APP_TO_DB_DIFFICULTY.get(app_difficulty)
        exclude_ids = exclude_ids or set()

        domains = list(DOMAINS)
        if app_difficulty == "advanced" and weak_domains:
            weak = [d for d in weak_domains if isinstance(d, str) and d in DOMAINS]
            if weak:
                weighted = []
                for d in DOMAINS:
                    w = 5 if d in weak else 1
                    weighted.extend([d] * w)
                domains = weighted

        questions = []
        seen = set()
        per_attempt = max(1, count * 2)
        attempts = 0

        while len(questions) < count and attempts < 20:
            attempts += 1
            domain = random.choice(domains)
            batch = self._query(domain, difficulty_filter, per_attempt, exclude_ids=exclude_ids)
            for q in batch:
                if q["id"] in seen:
                    continue
                seen.add(q["id"])
                questions.append(q)
                if len(questions) >= count:
                    break

        logger.info("Loaded %d questions from DB (diff=%s, weak=%s)",
                    len(questions), app_difficulty, weak_domains)
        return questions

    def get_spaced_repetition_questions(self, count: int, missed_domains: Optional[list] = None) -> list:
        """Get tougher questions for re-drilling weak areas."""
        if not self.available:
            return []
        difficulty_filter = [self.DIFF_MULTI_STEP, self.DIFF_APPLIED]
        domains = list(DOMAINS)
        if missed_domains:
            weak = [d for d in missed_domains if d in DOMAINS]
            if weak:
                weighted = []
                for d in DOMAINS:
                    w = 5 if d in weak else 1
                    weighted.extend([d] * w)
                domains = weighted
        questions = []
        seen = set()
        per_attempt = max(1, count * 2)
        attempts = 0
        while len(questions) < count and attempts < 20:
            attempts += 1
            domain = random.choice(domains)
            batch = self._query(domain, difficulty_filter, per_attempt)
            for q in batch:
                if q["id"] in seen:
                    continue
                seen.add(q["id"])
                questions.append(q)
                if len(questions) >= count:
                    break
        return questions


# Module singleton
_source = QuestionSource()


def get_question_source() -> QuestionSource:
    return _source


def is_local_source_available() -> bool:
    return _source.available