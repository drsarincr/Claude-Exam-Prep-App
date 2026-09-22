"""SQLite database operations - thread-safe with connection-per-thread pattern."""

import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime

from constants import get_logger

from path_utils import get_responses_db_path

logger = get_logger("database")

_local = threading.local()

DB_FILENAME = "quiz_responses.db"


def _get_db_path() -> str:
    # If DB_FILENAME was overridden (e.g. by tests with a temp path), honor it.
    if DB_FILENAME != "quiz_responses.db":
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), DB_FILENAME)
    return get_responses_db_path()


def _get_connection() -> sqlite3.Connection:
    """Get or create a thread-local SQLite connection."""
    if not hasattr(_local, "conn") or _local.conn is None:
        path = _get_db_path()
        _local.conn = sqlite3.connect(path, check_same_thread=False)
        _local.conn.row_factory = sqlite3.Row
    return _local.conn


@contextmanager
def get_cursor():
    """Context manager that yields a cursor and commits on success."""
    conn = _get_connection()
    cursor = conn.cursor()
    try:
        yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def init_database():
    """Create tables and run migrations."""
    with get_cursor() as cursor:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS quiz_responses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                question_number INTEGER,
                domain TEXT,
                question TEXT,
                options TEXT,
                correct_answer TEXT,
                selected_answer TEXT,
                is_correct BOOLEAN,
                marks_earned INTEGER,
                explanation TEXT,
                why_others_wrong TEXT,
                user_reasoning TEXT,
                difficulty TEXT
            )
        """)

        # Migrations for columns that may not exist
        for col, col_type in [
            ("explanation", "TEXT"),
            ("why_others_wrong", "TEXT"),
            ("user_reasoning", "TEXT"),
            ("difficulty", "TEXT"),
        ]:
            try:
                cursor.execute(f"ALTER TABLE quiz_responses ADD COLUMN {col} {col_type}")
            except sqlite3.OperationalError:
                pass

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS question_bank (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                domain TEXT,
                question TEXT,
                options TEXT,
                correct_answer TEXT,
                explanation TEXT,
                why_others_wrong TEXT,
                created_at TEXT,
                used INTEGER DEFAULT 0,
                times_correct INTEGER DEFAULT 0,
                times_seen INTEGER DEFAULT 0
            )
        """)

        for col, col_type in [
            ("times_correct", "INTEGER DEFAULT 0"),
            ("times_seen", "INTEGER DEFAULT 0"),
        ]:
            try:
                cursor.execute(f"ALTER TABLE question_bank ADD COLUMN {col} {col_type}")
            except sqlite3.OperationalError:
                pass

        # Feedback table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS question_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER,
                rating INTEGER,
                feedback_text TEXT,
                created_at TEXT
            )
        """)

    logger.info("Database initialized")


# ── Question Bank Operations ───────────────────────────────────────────────

def get_unused_question_count() -> int:
    with get_cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM question_bank WHERE used = 0")
        return cursor.fetchone()[0]


def get_total_question_count() -> int:
    with get_cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM question_bank")
        return cursor.fetchone()[0]


def get_random_unused_question() -> dict | None:
    """Fetch a random unused question and mark it as used."""
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT id, domain, question, options, correct_answer, explanation, why_others_wrong
            FROM question_bank
            WHERE used = 0
            ORDER BY RANDOM()
            LIMIT 1
        """)
        row = cursor.fetchone()
        if row is None:
            return None

        cursor.execute("UPDATE question_bank SET used = 1, times_seen = times_seen + 1 WHERE id = ?", (row["id"],))

        import json
        try:
            options = json.loads(row["options"]) if isinstance(row["options"], str) else row["options"]
        except (json.JSONDecodeError, TypeError):
            options = []
        try:
            why_others = json.loads(row["why_others_wrong"]) if isinstance(row["why_others_wrong"], str) else row["why_others_wrong"]
        except (json.JSONDecodeError, TypeError):
            why_others = {}

        return {
            "id": row["id"],
            "domain": row["domain"],
            "question": row["question"],
            "options": options,
            "correct_answer": row["correct_answer"],
            "explanation": row["explanation"],
            "why_others_wrong": why_others,
        }


def get_random_unused_questions_by_domain(domain: str, count: int) -> list[dict]:
    """Get multiple unused questions for a specific domain (used in mock exam)."""
    import json
    results = []
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT id, domain, question, options, correct_answer, explanation, why_others_wrong
            FROM question_bank
            WHERE domain = ? AND used = 0
            ORDER BY RANDOM()
            LIMIT ?
        """, (domain, count))
        rows = cursor.fetchall()
        for row in rows:
            cursor.execute("UPDATE question_bank SET used = 1, times_seen = times_seen + 1 WHERE id = ?", (row["id"],))
            try:
                options = json.loads(row["options"]) if isinstance(row["options"], str) else row["options"]
            except (json.JSONDecodeError, TypeError):
                options = []
            try:
                why_others = json.loads(row["why_others_wrong"]) if isinstance(row["why_others_wrong"], str) else row["why_others_wrong"]
            except (json.JSONDecodeError, TypeError):
                why_others = {}
            results.append({
                "id": row["id"],
                "domain": row["domain"],
                "question": row["question"],
                "options": options,
                "correct_answer": row["correct_answer"],
                "explanation": row["explanation"],
                "why_others_wrong": why_others,
            })
    return results


def get_spaced_repetition_questions(count: int = 5) -> list[dict]:
    """Get questions the user previously got wrong, for spaced repetition."""
    import json
    results = []
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT qb.id, qb.domain, qb.question, qb.options, qb.correct_answer,
                   qb.explanation, qb.why_others_wrong
            FROM question_bank qb
            INNER JOIN (
                SELECT question, MAX(is_correct) as was_wrong
                FROM quiz_responses
                WHERE is_correct = 0
                GROUP BY question
            ) qr ON qb.question = qr.question
            WHERE qb.used = 0
            ORDER BY RANDOM()
            LIMIT ?
        """, (count,))
        rows = cursor.fetchall()
        for row in rows:
            cursor.execute("UPDATE question_bank SET used = 1, times_seen = times_seen + 1 WHERE id = ?", (row["id"],))
            try:
                options = json.loads(row["options"]) if isinstance(row["options"], str) else row["options"]
            except (json.JSONDecodeError, TypeError):
                options = []
            try:
                why_others = json.loads(row["why_others_wrong"]) if isinstance(row["why_others_wrong"], str) else row["why_others_wrong"]
            except (json.JSONDecodeError, TypeError):
                why_others = {}
            results.append({
                "id": row["id"],
                "domain": row["domain"],
                "question": row["question"],
                "options": options,
                "correct_answer": row["correct_answer"],
                "explanation": row["explanation"],
                "why_others_wrong": why_others,
            })
    return results


def save_question(domain, question, options_json, correct_answer, explanation, why_others_json):
    """Insert a generated question into the bank."""
    with get_cursor() as cursor:
        cursor.execute("""
            INSERT INTO question_bank (domain, question, options, correct_answer, explanation, why_others_wrong, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (domain, question, options_json, correct_answer, explanation, why_others_json, datetime.now().isoformat()))


def reset_used_flags():
    """Recycle all used questions back to unused."""
    with get_cursor() as cursor:
        cursor.execute("UPDATE question_bank SET used = 0")
    logger.info("Reset all question_bank used flags")


def clear_all_data():
    """Delete all quiz responses and question bank entries."""
    with get_cursor() as cursor:
        cursor.execute("DELETE FROM quiz_responses")
        cursor.execute("DELETE FROM question_bank")
        cursor.execute("DELETE FROM question_feedback")
    logger.info("All data cleared")


# ── Quiz Response Operations ───────────────────────────────────────────────

def _flatten_answer(value):
    """Serialize a possible multi-select answer (list) into a display string."""
    if isinstance(value, (list, tuple, set)):
        return ", ".join(str(v) for v in value)
    return value


def save_response(question_data, selected_answer, is_correct, marks_earned,
                  domain, question_number, user_reasoning="", difficulty=""):
    """Save a quiz response."""
    with get_cursor() as cursor:
        import json
        cursor.execute("""
            INSERT INTO quiz_responses
            (timestamp, question_number, domain, question, options, correct_answer,
             selected_answer, is_correct, marks_earned, explanation, why_others_wrong,
             user_reasoning, difficulty)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(),
            question_number,
            domain,
            question_data.get("question", ""),
            json.dumps(question_data.get("options", [])),
            _flatten_answer(question_data.get("correct_answer", "")),
            _flatten_answer(selected_answer),
            is_correct,
            marks_earned,
            question_data.get("explanation", ""),
            json.dumps(question_data.get("why_others_wrong", {})),
            user_reasoning,
            difficulty,
        ))


def get_all_responses():
    """Get all quiz responses ordered by most recent."""
    with get_cursor() as cursor:
        cursor.execute("SELECT * FROM quiz_responses ORDER BY timestamp DESC")
        return [dict(row) for row in cursor.fetchall()]


def get_responses_for_export():
    """Get responses formatted for CSV export."""
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT timestamp, question_number, domain, question, correct_answer,
                   selected_answer, is_correct, marks_earned, explanation, difficulty
            FROM quiz_responses
            ORDER BY timestamp DESC
        """)
        return [dict(row) for row in cursor.fetchall()]


def get_cumulative_stats():
    """Get per-domain cumulative statistics."""
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT domain,
                   COALESCE(SUM(marks_earned), 0) as total_marks,
                   COUNT(*) as total_questions,
                   COALESCE(SUM(CASE WHEN is_correct=1 THEN 1 ELSE 0 END), 0) as correct_count
            FROM quiz_responses
            GROUP BY domain
        """)
        return [dict(row) for row in cursor.fetchall()]


def get_overall_stats():
    """Get overall statistics."""
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT COALESCE(SUM(marks_earned), 0) as total_marks,
                   COUNT(*) as total_questions,
                   COALESCE(SUM(CASE WHEN is_correct=1 THEN 1 ELSE 0 END), 0) as correct_count
            FROM quiz_responses
        """)
        row = cursor.fetchone()
        return dict(row) if row else {"total_marks": 0, "total_questions": 0, "correct_count": 0}


def get_domain_stats(domain: str):
    """Get stats for a specific domain."""
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT COALESCE(SUM(marks_earned), 0) as total_marks,
                   COUNT(*) as total_questions,
                   COALESCE(SUM(CASE WHEN is_correct=1 THEN 1 ELSE 0 END), 0) as correct_count
            FROM quiz_responses
            WHERE domain = ?
        """, (domain,))
        row = cursor.fetchone()
        return dict(row) if row else {"total_marks": 0, "total_questions": 0, "correct_count": 0}


def get_weak_domains() -> list[str]:
    """Identify domains where accuracy < 60%."""
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT domain,
                   COUNT(*) as total_q,
                   SUM(CASE WHEN is_correct=1 THEN 1 ELSE 0 END) as correct_q
            FROM quiz_responses
            GROUP BY domain
            HAVING total_q >= 2
        """)
        weak = []
        for row in cursor.fetchall():
            accuracy = (row["correct_q"] / row["total_q"] * 100) if row["total_q"] > 0 else 100
            if accuracy < 60:
                weak.append(row["domain"])
        return weak


def get_last_n_responses(n: int = 10):
    """Get the last N responses for skill analysis."""
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT id, question_number, domain, question, is_correct, user_reasoning,
                   explanation, why_others_wrong, selected_answer, correct_answer
            FROM quiz_responses
            ORDER BY timestamp DESC
            LIMIT ?
        """, (n,))
        return [dict(row) for row in cursor.fetchall()]


def save_question_feedback(question_id: int, rating: int, feedback_text: str = ""):
    """Save user feedback on a question."""
    with get_cursor() as cursor:
        cursor.execute("""
            INSERT INTO question_feedback (question_id, rating, feedback_text, created_at)
            VALUES (?, ?, ?, ?)
        """, (question_id, rating, feedback_text, datetime.now().isoformat()))
