import os
import sqlite3
import sys
import time

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                  "Claude Code Question", "Claude_Question_Bank.db")

def q(sql, params=()):
    for attempt in range(40):
        try:
            conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=3)
            conn.row_factory = sqlite3.Row
            try:
                return conn.execute(sql, params).fetchall()
            finally:
                conn.close()
        except sqlite3.OperationalError as e:
            time.sleep(2)
    raise RuntimeError(f"could not read: {sql[:60]}")

def p(*args):
    print(*args, flush=True)

p('=== questions by number of correct options ===')
for r in q('''
  SELECT cnt as num_correct, COUNT(*) AS questions
  FROM (SELECT question_id, COUNT(*) cnt FROM options WHERE is_correct=1 GROUP BY question_id)
  GROUP BY cnt ORDER BY cnt'''):
    p('  correct opts:', r['num_correct'], '->', r['questions'], 'questions')

p()
p('=== letter (questions.correct_answer) vs is_correct flag consistency ===')
p('  single-correct questions where letter conflicts with is_correct flag:',
  q('''
  SELECT COUNT(*) n FROM questions q
  WHERE (SELECT COUNT(*) FROM options o WHERE o.question_id=q.id AND o.is_correct=1)=1
    AND NOT EXISTS (SELECT 1 FROM options o WHERE o.question_id=q.id AND o.is_correct=1
                    AND o.option_letter=q.correct_answer)''')[0]['n'])

p()
p('=== questions with < 4 options:',
  q('''SELECT COUNT(*) n FROM questions q
       WHERE (SELECT COUNT(*) FROM options o WHERE o.question_id=q.id) < 4''')[0]['n'])

p()
p('=== non-A-D letters:', [r['option_letter'] for r in q(
    "SELECT DISTINCT option_letter FROM options WHERE option_letter NOT IN ('A','B','C','D')")])

p()
p('=== learning_path distribution (sample) ===')
for r in q("SELECT learning_path, COUNT(*) n FROM questions GROUP BY learning_path ORDER BY n DESC LIMIT 12"):
    p('  ', r['learning_path'], '->', r['n'])

p()
p('=== confidence_score distribution ===')
for r in q("SELECT ROUND(confidence_score,0) sc, COUNT(*) n FROM questions GROUP BY sc ORDER BY sc DESC LIMIT 10"):
    p('  ', r['sc'], '->', r['n'])

p('DONE')