import os
import sqlite3

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Claude_Question_Bank.db")
conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)
conn.row_factory = sqlite3.Row
c = conn.cursor()

def one(sql):
    return c.execute(sql).fetchone()[0]

print("int integrity:", one("PRAGMA integrity_check"))
print("questions:", one("SELECT COUNT(*) FROM questions"))
print("options:", one("SELECT COUNT(*) FROM options"))
print("tags:", one("SELECT COUNT(*) FROM tags"))
print("question_tags:", one("SELECT COUNT(*) FROM question_tags"))

print("\n=== questions by number of is_correct=1 options ===")
for r in c.execute("""
  SELECT cnt as num_correct, COUNT(*) AS questions
  FROM (SELECT question_id, COUNT(*) cnt FROM options WHERE is_correct=1 GROUP BY question_id)
  GROUP BY cnt ORDER BY cnt"""):
    print("  correct opts:", r["num_correct"], "->", r["questions"], "questions")

print("\n=== letter (questions.correct_answer) vs is_correct flag consistency ===")
print("  single-correct where letter conflicts:",
      one("""
      SELECT COUNT(*) n FROM questions q
      WHERE (SELECT COUNT(*) FROM options o WHERE o.question_id=q.id AND o.is_correct=1)=1
        AND NOT EXISTS (SELECT 1 FROM options o WHERE o.question_id=q.id AND o.is_correct=1
                        AND o.option_letter=q.correct_answer)"""))

print("  multi-correct where letter is not among marked:",
      one("""
      SELECT COUNT(*) n FROM questions q
      WHERE (SELECT COUNT(*) FROM options o WHERE o.question_id=q.id AND o.is_correct=1)>1
        AND NOT EXISTS (SELECT 1 FROM options o WHERE o.question_id=q.id AND o.is_correct=1
                        AND o.option_letter=q.correct_answer)"""))

print("\n=== option count per question (min/max) ===")
for r in c.execute("""
  SELECT MIN(n), MAX(n) FROM (SELECT question_id, COUNT(*) n FROM options GROUP BY question_id)"""):
    print("  min/max options per q:", r[0], r[1])

print("\n=== questions with correct_answer letter not in A-D ===")
print("  ", [r["correct_answer"] for r in c.execute("""SELECT DISTINCT correct_answer FROM questions
       WHERE correct_answer NOT IN ('A','B','C','D')""")])

print("\n=== difficulty label check ===")
print("  ", [r["d"] for r in c.execute("SELECT DISTINCT difficulty d FROM questions")])

conn.close()