"""Quiz engine - question delivery, answer evaluation, scoring, and session state.

Primary source of questions is the local Claude_Question_Bank.db (25,000
pre-generated questions). No AI call is needed per question. AI generation is
only a fallback when the local source is unavailable.
"""

import json
import random
from typing import Optional

import streamlit as st

from constants import (
    ANSWER_LETTER_HISTORY_SIZE,
    DOMAINS,
    DOMAIN_WEIGHTS,
    SCORE_CORRECT,
    SCORE_INCORRECT,
    QUIZ_MODE_PRACTICE,
    QUIZ_MODE_EXPERTISE,
    QUIZ_MODE_TEST,
    EXPERTISE_FOLLOWUP_COUNT,
    get_logger,
)
from ai_service import _find_correct_letters, _letters_for_selection, _answer_display
from question_source import get_question_source, is_local_source_available
from database import save_question

logger = get_logger("quiz_engine")

# Number of local questions to load into the session queue per batch
LOCAL_BATCH_SIZE = 20


def _answer_matches(user_ans, question_data) -> bool:
    """True when the user's answer (text or list of texts) matches the correct answer."""
    if user_ans is None or user_ans == "":
        return False
    correct = question_data.get("correct_answer")

    def norm_set(value):
        vals = value if isinstance(value, (list, tuple, set)) else [value]
        return {str(v).strip().lower() for v in vals if v}

    return bool(correct) and norm_set(user_ans) == norm_set(correct)


def _display_answer(question_data, user_ans) -> str:
    """Return a human-friendly label for an answer (text or list of texts)."""
    options = question_data.get("options", [])
    if not user_ans:
        return "Not answered"
    if question_data.get("is_multi"):
        texts = user_ans if isinstance(user_ans, (list, tuple, set)) else [user_ans]
        selected = set(str(t) for t in texts)
        ordered_texts = [t for t in options if t in selected]
        letters = _letters_for_selection(options, ordered_texts)
        return _answer_display(letters) or ", ".join(ordered_texts)
    try:
        return _letters_for_selection(options, user_ans)[0] if not isinstance(user_ans, str) else user_ans
    except Exception:
        return str(user_ans)


def get_least_used_letter() -> str:
    """Determine the least-used correct answer letter from recent history."""
    letters = st.session_state.get("answer_letters", [])
    recent = letters[-ANSWER_LETTER_HISTORY_SIZE:] if letters else []

    counts = {"A": 0, "B": 0, "C": 0, "D": 0}
    for letter in recent:
        if letter in counts:
            counts[letter] += 1

    return min(counts, key=counts.get)


def get_next_domain() -> str:
    """Select next domain with round-robin balancing."""
    counts = st.session_state.get("domain_question_count", {d: 0 for d in DOMAINS})
    min_count = min(counts.values())
    candidates = [d for d, c in counts.items() if c == min_count]
    return random.choice(candidates) if candidates else random.choice(DOMAINS)


def _seed_local_queue():
    """Load a batch of questions from the local DB into the session queue (if empty)."""
    if not is_local_source_available():
        return

    queue = st.session_state.get("question_queue", [])
    if len(queue) == 0:
        source = get_question_source()
        mode = st.session_state.get("quiz_mode", QUIZ_MODE_PRACTICE)
        seen = st.session_state.get("seen_question_ids", set())

        # Practice/Expertise serve mixed difficulty; in Expertise mode the queue
        # is never empty while a topic drill is active.
        app_difficulty = mode if mode in (QUIZ_MODE_PRACTICE, QUIZ_MODE_EXPERTISE, QUIZ_MODE_TEST) else QUIZ_MODE_PRACTICE

        questions = source.get_questions(
            count=LOCAL_BATCH_SIZE,
            app_difficulty=app_difficulty,
            exclude_ids=seen,
        )
        st.session_state.question_queue = questions
        logger.info("Seeded %d local questions for mode=%s", len(questions), mode)


def _enqueue_topic_followups(question_data: dict, count: int = EXPERTISE_FOLLOWUP_COUNT) -> int:
    """Enqueue more questions from the same learning_path (topic).

    Expertise mode: after a wrong answer, drill the same topic with additional
    questions so the user masters it before moving on. Returns number enqueued.
    """
    if not is_local_source_available():
        return 0

    source = get_question_source()
    seen = st.session_state.get("seen_question_ids", set())
    qid = question_data.get("id")
    if qid is not None:
        seen.add(qid)

    topic = question_data.get("learning_path") or question_data.get("subconcept")
    if not topic:
        return 0

    followups = source.get_questions_by_topic(topic, count, exclude_ids=seen)
    if len(followups) < count:
        # Fall back to same-domain questions so a drilled topic is never short
        domain = question_data.get("domain")
        missing = count - len(followups)
        for q in source._query(domain=domain, difficulty_filter=None, limit=missing * 3,
                               exclude_ids=seen.union({f["id"] for f in followups})):
            if len(followups) >= count:
                break
            if q.get("domain") == domain:
                followups.append(q)
        if len(followups) > count:
            followups = followups[:count]

    if followups:
        seen.update(f["id"] for f in followups if f.get("id") is not None)
        st.session_state.seen_question_ids = seen
        st.session_state.question_queue = followups + list(st.session_state.get("question_queue", []))
        st.session_state.expertise_topic = topic
        st.session_state.expertise_followups = len(followups)
        logger.info("Expertise mode: enqueued %d follow-up questions for topic '%s'", len(followups), topic)

    return len(followups)


def get_next_question(difficulty: Optional[str] = None):
    """Load the next question into session state.

    Pulls from the local question_queue (backed by Claude_Question_Bank.db).
    Falls back to AI generation only if the local source is empty/unavailable.
    """
    try:
        _seed_local_queue()

        queue = st.session_state.get("question_queue", [])
        if queue:
            # Pop the next local question
            question_data = queue.pop(0)
            st.session_state.question_queue = queue

            # Track shown question id so it isn't served again this session
            qid = question_data.get("id")
            if qid is not None:
                st.session_state.setdefault("seen_question_ids", set()).add(qid)

            # Track the correct answer letters (letters extend across single/multi)
            correct_letters = _find_correct_letters(
                question_data.get("options", []),
                question_data.get("correct_answer", ""),
            )
            st.session_state.setdefault("answer_letters", []).extend(correct_letters)

            st.session_state.current_question = question_data
            st.session_state.current_domain = question_data.get("domain", "D1")
            d = st.session_state.current_domain
            st.session_state.domain_question_count[d] = st.session_state.domain_question_count.get(d, 0) + 1
            st.session_state.selected_answer = None
            st.session_state.feedback = None
            st.session_state.user_reasoning = ""
            st.session_state.quiz_count += 1
            return

        # No local questions available -> AI fallback
        question_data = _generate_single_question_fallback()
        if question_data:
            st.session_state.current_question = question_data
            st.session_state.current_domain = question_data.get("domain", "D1")
            d = st.session_state.current_domain
            st.session_state.domain_question_count[d] = st.session_state.domain_question_count.get(d, 0) + 1
            st.session_state.selected_answer = None
            st.session_state.feedback = None
            st.session_state.user_reasoning = ""
            st.session_state.quiz_count += 1
        else:
            st.warning("No questions available. Please check the question database.")
    except Exception as e:
        st.error(f"Error loading question: {e}")


def _generate_single_question_fallback() -> Optional[dict]:
    """AI fallback used only when the local source is unavailable/empty."""
    from ai_service import generate_question

    target_domain = get_next_domain()
    q = generate_question(target_domain, get_least_used_letter())
    if not q:
        return None

    correct_letter = _find_correct_letters(q.get("options", []), q.get("correct_answer", ""))
    st.session_state.setdefault("answer_letters", []).extend(correct_letter)

    # Persist generated questions so they're reused later
    try:
        save_question(
            domain=q.get("domain", target_domain),
            question=q.get("question", ""),
            options_json=json.dumps(q.get("options", [])),
            correct_answer=q.get("correct_answer", ""),
            explanation=q.get("explanation", ""),
            why_others_json=json.dumps(q.get("why_others_wrong", {})),
        )
    except Exception as e:
        logger.warning("Could not persist fallback question: %s", e)

    return q


def submit_answer(selected_option, user_reasoning: str = ""):
    """Evaluate the selected answer, update scores, save response, and produce feedback.

    selected_option may be a single option text (single-select) or a list of
    option texts (multi-select: '[MULTI: ...]' questions).
    """
    if not st.session_state.current_question:
        st.error("No question loaded")
        return

    question_data = st.session_state.current_question
    options = question_data.get("options", [])
    correct_answer = question_data.get("correct_answer", "")
    is_multi = bool(question_data.get("is_multi", False))
    correct_label = question_data.get("correct_answer_display") or ""

    is_correct = _answer_matches(selected_option, question_data)

    marks_earned = SCORE_CORRECT if is_correct else SCORE_INCORRECT

    domain = st.session_state.current_domain or "D1"
    st.session_state.domain_scores[domain]["marks"] += marks_earned
    st.session_state.domain_scores[domain]["total"] += 1

    mode = st.session_state.get("quiz_mode", QUIZ_MODE_PRACTICE)

    # Expertise mode: a wrong answer drills 5 more questions on the same topic
    if not is_correct and mode == QUIZ_MODE_EXPERTISE:
        _enqueue_topic_followups(question_data)

    from database import save_response
    save_response(
        question_data=question_data,
        selected_answer=selected_option,
        is_correct=is_correct,
        marks_earned=marks_earned,
        domain=domain,
        question_number=st.session_state.quiz_count,
        user_reasoning=user_reasoning,
        difficulty=mode,
    )

    mark_text = f"+{SCORE_CORRECT}" if is_correct else str(SCORE_INCORRECT)
    feedback = f"**{'Correct!' if is_correct else 'Incorrect!'} {mark_text} marks**\n\n"

    if is_multi:
        your_label = _answer_display(_letters_for_selection(options, selected_option))
        feedback += f"**Your Answer:** {your_label}\n\n"
        feedback += f"**Correct Answer:** {correct_label}\n\n"
    else:
        feedback += f"**Your Answer:** {selected_option}\n\n"
        feedback += f"**Correct Answer:** {correct_answer}\n\n"

    # Data-driven breakdown straight from the question bank (why_correct, and
    # per-option rationale from the options table).
    feedback += "## Option Breakdown\n\n"
    for detail in question_data.get("option_details", []):
        letter = detail.get("letter", "?")
        text = detail.get("text", "")
        if detail.get("is_correct"):
            feedback += f"- **{letter}.** {text} — **correct**\n"
        else:
            why = detail.get("why_wrong") or "Not the correct answer."
            feedback += f"- {letter}. {text} — wrong: {why}\n"
    feedback += "\n"

    if question_data.get("why_correct"):
        feedback += f"**Why this is correct:** {question_data['why_correct']}\n\n"
    if question_data.get("common_mistake"):
        feedback += f"**Common mistake:** {question_data['common_mistake']}\n\n"
    if question_data.get("key_concept"):
        feedback += f"**Key concept:** {question_data['key_concept']}\n\n"
    if question_data.get("real_world_impact"):
        feedback += f"**Real-world impact:** {question_data['real_world_impact']}\n\n"

    # Generate a detailed AI explanation (critiques reasoning + each option right/wrong)
    ai_explanation = ""
    try:
        from ai_service import explain_answer
        ai_explanation = explain_answer(
            question_data,
            selected_answer=selected_option,
            user_reasoning=user_reasoning,
        )
        if ai_explanation:
            feedback += "---\n\n## Detailed Explanation\n\n" + ai_explanation + "\n"
    except Exception as e:
        logger.warning("Could not generate AI explanation: %s", e)
        # Keep the stored explanation as a fallback
        explanation = question_data.get("explanation")
        if explanation:
            feedback += f"**Explanation:** {explanation}\n\n"

    st.session_state.ai_explanation = ai_explanation or ""

    if user_reasoning:
        feedback += f"\n**Your Reasoning:** {user_reasoning}\n"

    st.session_state.feedback = feedback

    # Structured result for the redesigned feedback panel
    st.session_state.last_submission = {
        "selected": selected_option,
        "is_correct": is_correct,
        "marks": marks_earned,
        "correct_display": correct_label,
        "correct_text": correct_answer,
    }
    st.session_state.ai_explanation = st.session_state.get("ai_explanation", "") or ""

    from constants import SKILL_ANALYSIS_MIN_QUESTIONS
    if st.session_state.quiz_count >= SKILL_ANALYSIS_MIN_QUESTIONS and st.session_state.quiz_count % SKILL_ANALYSIS_MIN_QUESTIONS == 0:
        st.session_state.show_analysis = True


def generate_mock_exam() -> list[dict]:
    """Generate the mock exam from the local question DB (with official weighting)."""
    source = get_question_source()
    exam_questions = []
    have_local = is_local_source_available()

    if have_local:
        # Pull per-domain weighted questions directly from local source
        for idx, domain in enumerate(["D1", "D2", "D3", "D4", "D5"]):
            count = DOMAIN_WEIGHTS[domain]
            domain_num = idx + 1
            batch = source._query(domain=domain_num, difficulty_filter=None, limit=count * 3)
            # Filter to just the right count (difficulty_filter None = all)
            selected = batch[:count]
            exam_questions.extend(selected)

    # If short (e.g. local not fully available), fall back to AI
    total_needed = sum(DOMAIN_WEIGHTS.values())
    if len(exam_questions) < total_needed:
        shortfall = total_needed - len(exam_questions)
        seen_ids = {q.get("id") for q in exam_questions if q.get("source") == "db"}
        for _ in range(shortfall * 2):
            if len(exam_questions) >= total_needed:
                break
            q = _generate_single_question_fallback()
            if q and q.get("id") not in seen_ids:
                exam_questions.append(q)
                seen_ids.add(q.get("id"))

    # Trim to exactly the weighted total and shuffle
    random.shuffle(exam_questions)
    return exam_questions[:total_needed]
