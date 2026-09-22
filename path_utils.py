"""Path resolution helpers that work both in dev (source tree) and when the
app is packaged into a single PyInstaller EXE.

When frozen (PyInstaller), bundled data files are extracted to ``sys._MEIPASS``,
which is read-only/transient. Writable files (``quiz_responses.db``) and the
large question bank (copied out of the bundle) are placed in a per-user
runtime directory so the app works reliably and persists progress.
"""

import os
import shutil
import sys

APP_DIR_NAME = "ClaudeCertQuiz"
QUESTIONS_FILENAME = "Claude_Question_Bank.db"
EXAM_QUESTIONS_FILENAME = "Claude_Exam_Bank.db"
LEGACY_QUESTIONS_FILENAME = "exam_questions.db"
RESPONSES_FILENAME = "quiz_responses.db"


def is_frozen() -> bool:
    """True when running from a PyInstaller one-file bundle."""
    return bool(getattr(sys, "frozen", False))


def get_bundle_dir() -> str:
    """Directory where bundled data files are extracted at runtime."""
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def get_runtime_dir() -> str:
    """A persistent, writable directory for runtime data (DBs)."""
    if is_frozen():
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        path = os.path.join(base, APP_DIR_NAME)
    else:
        path = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(path, exist_ok=True)
    return path


def get_question_db_path() -> str:
    """Return the path to the question bank DB, extracting it from the bundle
    into the runtime dir on first run when frozen.

    In dev, prefer the new Claude_Exam_Bank.db (exam-grade papers) in the
    script dir. The legacy Claude_Question_Bank.db is kept one folder up
    (parent of the app) so only ONE question bank lives in the app folder.
    Falls back to the old bank until the new one is created.
    """
    if not is_frozen():
        script_dir = os.path.dirname(os.path.abspath(__file__))
        parent = os.path.dirname(script_dir)
        candidates = (
            os.path.join(script_dir, EXAM_QUESTIONS_FILENAME),
            os.path.join(script_dir, QUESTIONS_FILENAME),
            os.path.join(parent, QUESTIONS_FILENAME),
            os.path.join(parent, LEGACY_QUESTIONS_FILENAME),
        )
        for p in candidates:
            if os.path.exists(p):
                return p
        return os.path.join(script_dir, EXAM_QUESTIONS_FILENAME)

    runtime = get_runtime_dir()
    exam_target = os.path.join(runtime, EXAM_QUESTIONS_FILENAME)
    if os.path.exists(exam_target):
        return exam_target
    target = os.path.join(runtime, QUESTIONS_FILENAME)
    bundled = os.path.join(get_bundle_dir(), QUESTIONS_FILENAME)
    # Always refresh the bank from the bundle when frozen: a bundled update
    # (e.g. a schema change or a question re-authoring) must not be shadowed by
    # a stale runtime copy from an older build. Compare by size to keep the
    # common no-change case cheap.
    if not os.path.exists(target) or (
        os.path.exists(bundled) and os.path.getsize(bundled) != os.path.getsize(target)
    ):
        try:
            shutil.copy2(bundled, target)
        except Exception:
            pass
    return target


def get_responses_db_path() -> str:
    """Return the path to the writable responses DB (always in runtime dir)."""
    return os.path.join(get_runtime_dir(), RESPONSES_FILENAME)
