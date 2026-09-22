"""Import a pre-authored exam paper (JSON) into Claude_Exam_Bank.db.

Use this for hand-authored / pasted sample-style papers. For API-generated
papers use build_exam_bank.py instead.

JSON format: a list of question objects:
{
  "number": 1, "domain": "D1", "topic": "Agentic loop",
  "complexity": "Direct Recall" | "Applied" | "Multi-step",
  "scenario_name": "<one of the 6 official scenarios>",
  "scenario": "...2-4 sentence context with metrics...",
  "question": "...one-sentence stem...",
  "options": ["A text", "B text", "C text", "D text"],
  "correct": "B",
  "why_correct": "...2-3 sentences...",
  "why_others_wrong": {"<distractor text>": "...1-2 sentences...", ...},
  "tricky": "...1-2 sentences...",
  "study_topic": "Domain 1 -> Agentic loop (1.1)",
  "key_concept": "stop_reason field"
}

Usage:
  python import_paper.py exam_paper_2.json [--paper N] [--force]
"""

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime

from constants import DOMAINS, get_logger
from path_utils import EXAM_QUESTIONS_FILENAME

logger = get_logger("import_paper")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(SCRIPT_DIR, EXAM_QUESTIONS_FILENAME)
QA_DEFAULT = 0.90

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_number INTEGER,
    domain TEXT,
    question_text TEXT,
    scenario TEXT,
    correct_answer TEXT,
    difficulty TEXT,
    learning_path TEXT,
    why_correct TEXT,
    common_mistake TEXT,
    key_concept TEXT,
    real_world_impact TEXT,
    related_concept TEXT,
    tricky_parts TEXT,
    confidence_score REAL,
    batch_id INTEGER
);
CREATE TABLE IF NOT EXISTS options (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER,
    option_letter TEXT,
    option_text TEXT,
    is_correct INTEGER,
    why_wrong TEXT
);
CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tag_name TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS question_tags (
    question_id INTEGER,
    tag_id INTEGER
);
CREATE TABLE IF NOT EXISTS papers (
    paper_id INTEGER PRIMARY KEY,
    created_at TEXT,
    stats TEXT
);
CREATE INDEX IF NOT EXISTS idx_q_batch ON questions(batch_id);
CREATE INDEX IF NOT EXISTS idx_opt_qid ON options(question_id);
CREATE INDEX IF NOT EXISTS idx_qt_qid ON question_tags(question_id);
"""

LETTERS = ["A", "B", "C", "D"]


def validate_paper(questions: list[dict]) -> dict:
    """Basic consistency checks; returns stats + raises on hard failures."""
    if len(questions) > 60:
        raise SystemExit(f"Too many questions: {len(questions)} (max 60).")
    letters = {"A": 0, "B": 0, "C": 0, "D": 0}
    by_domain = {d: 0 for d in DOMAINS}
    by_diff = {}
    triple = False
    prev2 = []
    for q in questions:
        corr = str(q.get("correct", "")).strip().upper()
        if corr not in "ABCD":
            raise SystemExit(f"Q{q.get('number')}: correct letter {corr!r} invalid.")
        opts = q.get("options") or []
        if len(opts) != 4 or len({o.strip().lower() for o in opts if str(o).strip()}) != 4:
            raise SystemExit(f"Q{q.get('number')}: need exactly 4 unique options.")
        letters[corr] += 1
        by_domain[q.get("domain", "?")] = by_domain.get(q.get("domain", "?"), 0) + 1
        by_diff[q.get("complexity", "?")] = by_diff.get(q.get("complexity", "?"), 0) + 1
    # triple detection across the ordering the file gives
    last = questions[0]["correct"].upper()
    streak = 1
    for q in questions[1:]:
        c = q["correct"].upper()
        streak = streak + 1 if c == last else 1
        if streak >= 3:
            triple = True
            break
        last = c
    return {
        "total": len(questions),
        "letters": letters,
        "triple_in_a_row": triple,
        "by_domain": by_domain,
        "by_complexity": by_diff,
    }


def write_paper(questions: list[dict], paper_id: int, stats: dict, force: bool = False):
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(SCHEMA_SQL)
        existing = conn.execute("SELECT 1 FROM questions WHERE batch_id = ? LIMIT 1", (paper_id,)).fetchone()
        if existing:
            if not force:
                raise SystemExit(f"Paper {paper_id} already exists (use --force to rebuild).")
            conn.execute("DELETE FROM question_tags WHERE question_id IN (SELECT id FROM questions WHERE batch_id = ?)", (paper_id,))
            conn.execute("DELETE FROM options WHERE question_id IN (SELECT id FROM questions WHERE batch_id = ?)", (paper_id,))
            conn.execute("DELETE FROM questions WHERE batch_id = ?", (paper_id,))
            conn.execute("DELETE FROM papers WHERE paper_id = ?", (paper_id,))

        conn.execute("INSERT INTO papers (paper_id, created_at, stats) VALUES (?, ?, ?)",
                     (paper_id, datetime.now().isoformat(timespec="seconds"), json.dumps(stats)))
        base_num = (paper_id - 1) * 60
        for q in questions:
            n = int(q.get("number") or 1)
            domain = str(q.get("domain", "D1")).strip().upper()
            difficulty = str(q.get("complexity") or "Applied")
            cur = conn.execute("""
                INSERT INTO questions (
                    question_number, domain, question_text, scenario, correct_answer,
                    difficulty, learning_path, why_correct, key_concept,
                    tricky_parts, confidence_score, batch_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                base_num + n, domain, q["question"], q["scenario"], q["correct"].upper(),
                difficulty, q.get("study_topic", ""), q.get("why_correct", ""),
                q.get("key_concept", ""), q.get("tricky", ""), QA_DEFAULT, paper_id,
            ))
            qid = cur.lastrowid
            why_map = {str(k).strip(): str(v) for k, v in (q.get("why_others_wrong") or {}).items()}
            for letter, text in zip(LETTERS, q["options"]):
                text = str(text).strip()
                is_correct = 1 if letter == q["correct"].upper() else 0
                why_wrong = "" if is_correct else why_map.get(text, "This option is not the correct answer.")
                conn.execute("""
                    INSERT INTO options (question_id, option_letter, option_text, is_correct, why_wrong)
                    VALUES (?, ?, ?, ?, ?)
                """, (qid, letter, text, is_correct, why_wrong))
            tags = [f"domain:{domain}", f"topic:{q.get('topic', '').strip()}",
                    f"scenario:{q.get('scenario_name', '').strip()}", f"batch:{paper_id}"]
            for tag in tags:
                if not tag.endswith(":"):
                    conn.execute("INSERT OR IGNORE INTO tags (tag_name) VALUES (?)", (tag,))
                    conn.execute("INSERT INTO question_tags (question_id, tag_id) VALUES (?, (SELECT id FROM tags WHERE tag_name = ?))",
                                 (qid, tag))
        conn.commit()
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser(description="Import a hand-authored paper into Claude_Exam_Bank.db")
    ap.add_argument("file", help="path to the paper JSON file")
    ap.add_argument("--paper", type=int, default=None, help="paper/batch id (default: next free)")
    ap.add_argument("--force", action="store_true", help="overwrite an existing paper")
    args = ap.parse_args()

    src = args.file
    if not os.path.exists(src):
        src = os.path.join(SCRIPT_DIR, src)
    if not os.path.exists(src):
        sys.exit(f"File not found: {args.file}")

    with open(src, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("questions", data.get("paper", []))
    if not isinstance(data, list):
        sys.exit("JSON must be a list of questions (or {\"questions\": [...]}).")

    print(f"Loaded {len(data)} questions from {os.path.basename(src)}")
    stats = validate_paper(data)
    print("letters:", stats["letters"], "| by domain:", stats["by_domain"],
          "| by complexity:", stats["by_complexity"], "| triple-in-a-row:", stats["triple_in_a_row"])

    conn = sqlite3.connect(DB_PATH)
    paper_id = args.paper if args.paper is not None else \
        int(conn.execute("SELECT COALESCE(MAX(paper_id), 0) + 1 FROM papers").fetchone()[0])
    conn.close()

    print(f"Writing paper {paper_id} to {DB_PATH} ...")
    write_paper(data, paper_id, stats, force=args.force)

    verify = sqlite3.connect(DB_PATH)
    try:
        nq = verify.execute("SELECT COUNT(*) FROM questions WHERE batch_id = ?", (paper_id,)).fetchone()[0]
        no = verify.execute("SELECT COUNT(*) FROM options o JOIN questions q ON q.id = o.question_id WHERE q.batch_id = ?", (paper_id,)).fetchone()[0]
        print(f"Verification: {nq} questions, {no} options in paper {paper_id}.")
    finally:
        verify.close()
    print("Restart the quiz app to pick up the new bank.")


if __name__ == "__main__":
    main()