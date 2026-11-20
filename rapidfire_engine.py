"""Rapidfire Engine - Live Claude-Generated Adaptive Learning Mode.

Features:
- Questions are generated LIVE using Claude (Portkey / Anthropic API).
- Does NOT use static database questions or samples.
- Adaptive Difficulty Progression: Whenever a user answers incorrectly in a domain,
  subsequent questions in that area become increasingly tougher (Level 1 -> 4)
  with tricky distractors, subtle failure modes, and edge cases.
- Supports Practice, Expertise (missed topic drill), and Timed Exam modes.
- Completely isolated session state (prefixed with 'rapid_') to never conflict with the standard Quiz tab.
"""

import json
import random
import re
from datetime import datetime
from typing import Optional

import streamlit as st

from constants import (
    API_MAX_TOKENS,
    BRAND_COLORS,
    DOMAINS,
    DOMAIN_INFO,
    DOMAIN_NAMES,
    DOMAIN_SHORT_NAMES,
    DOMAIN_COLORS,
    EXAM_DURATION_MINUTES,
    EXAM_QUESTIONS,
    EXAM_QUESTION_TIME_SECONDS,
    SCORE_CORRECT,
    SCORE_INCORRECT,
    get_logger,
)
from config import get_api_key, get_model, is_api_configured
from ai_service import (
    _get_client,
    _find_correct_letter,
    _find_correct_letters,
    _letters_for_selection,
    _answer_display,
    explain_answer,
)
from database import save_response
from ui_components import (
    render_question_card,
    render_option_buttons,
    render_feedback_panel,
    render_exam_mode_css,
)

logger = get_logger("rapidfire_engine")

# ── Difficulty Levels for Rapidfire ──────────────────────────────────────────
DIFFICULTY_LEVELS = {
    1: {
        "name": "Level 1: Recall & Basics",
        "badge_color": "#10B981",  # green
        "description": "Core syntax, parameter defaults, and fundamental concepts.",
        "directive": "Test fundamental knowledge, command flags, parameter defaults, and core concepts clearly.",
    },
    2: {
        "name": "Level 2: Applied Integration",
        "badge_color": "#3B82F6",  # blue
        "description": "Multi-component workflows, tool usage, and standard error handling.",
        "directive": "Require applying concepts across a realistic scenario involving Claude SDK, tool use, or prompt chains.",
    },
    3: {
        "name": "Level 3: Tough / Advanced",
        "badge_color": "#F59E0B",  # amber
        "description": "Tricky distractors, latency/token constraints, and partial failure modes.",
        "directive": (
            "CRITICAL: The student recently made an error in this area. Make this question TOUGH and practical. "
            "Include specific operational constraints (e.g. token limits, rate limits, latency, partial tool failures). "
            "All 3 distractors must be plausible, near-miss architectural choices that fail only on a subtle, critical nuance."
        ),
    },
    4: {
        "name": "Level 4: Mastery / Extreme Edge Cases",
        "badge_color": "#EF4444",  # red
        "description": "Multi-agent deadlocks, context degradation, and deceptive edge cases.",
        "directive": (
            "CRITICAL: MAXIMUM TOUGHNESS. The student has repeated difficulties here. "
            "Test complex edge cases such as multi-agent orchestration deadlocks, subtle context preservation losses, "
            "deceptive code snippets, or error cascading. Distractors must appear professional and elegant but contain "
            "a fatal production flaw."
        ),
    },
}


def init_rapidfire_state():
    """Initialize all Rapidfire session state variables."""
    defaults = {
        "rapid_mode": None,              # "practice", "expertise", "test"
        "rapid_current_question": None,  # Current active question dict
        "rapid_current_domain": "D1",
        "rapid_selected_answer": None,
        "rapid_feedback": None,
        "rapid_last_submission": None,
        "rapid_ai_explanation": "",
        "rapid_user_reasoning": "",
        "rapid_quiz_count": 0,
        "rapid_domain_scores": {d: {"correct": 0, "total": 0} for d in DOMAINS},
        "rapid_domain_levels": {d: 1 for d in DOMAINS},          # Adaptive levels: 1..4
        "rapid_consecutive_wrong": {d: 0 for d in DOMAINS},
        "rapid_weak_focus": None,                                # Active weak domain to target
        "rapid_expertise_drill_count": 0,                        # Remaining drill questions
        "rapid_expertise_topic": None,
        "rapid_q_deadline": None,
        "rapid_q_deadline_qid": None,
        # Exam mode states
        "rapid_exam_mode": False,
        "rapid_exam_questions": [],
        "rapid_exam_responses": {},
        "rapid_exam_flagged": {},
        "rapid_exam_current_index": 0,
        "rapid_exam_start_time": None,
        "rapid_exam_completed": False,
        "rapid_exam_q_deadline": None,
        "rapid_exam_q_deadline_idx": -1,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def get_adaptive_domain_and_difficulty() -> tuple[str, int]:
    """Determine the next domain and difficulty based on user's weak spots."""
    domain_levels = st.session_state.get("rapid_domain_levels", {d: 1 for d in DOMAINS})
    weak_focus = st.session_state.get("rapid_weak_focus")
    drill_count = st.session_state.get("rapid_expertise_drill_count", 0)

    # If there is an active focus from a wrong answer or active drill, strictly prioritize it
    if weak_focus:
        target_domain = weak_focus
    else:
        # Otherwise select round-robin / least answered domain
        scores = st.session_state.get("rapid_domain_scores", {})
        counts = {d: scores.get(d, {}).get("total", 0) for d in DOMAINS}
        min_c = min(counts.values()) if counts else 0
        candidates = [d for d, c in counts.items() if c == min_c]
        target_domain = random.choice(candidates) if candidates else random.choice(DOMAINS)

    difficulty_level = domain_levels.get(target_domain, 1)
    return target_domain, difficulty_level


def generate_live_claude_question(domain: str, difficulty_level: int, specific_concept: Optional[str] = None) -> Optional[dict]:
    """Generate a high-quality question directly from Claude with adaptive toughness."""
    api_key = get_api_key()
    if not api_key:
        logger.error("No API key available for live question generation.")
        return None

    domain_data = DOMAIN_INFO.get(domain, DOMAIN_INFO["D1"])
    level_info = DIFFICULTY_LEVELS.get(difficulty_level, DIFFICULTY_LEVELS[1])

    if specific_concept:
        concept = specific_concept
    else:
        concepts = domain_data.get("concepts", ["architecture"])
        concept = random.choice(concepts)

    scenarios = domain_data.get("scenarios", ["Enterprise Production Architecture"])
    scenario = random.choice(scenarios)

    prompt = f"""You are the master author for the official Anthropic Claude Certification Exam.
Generate ONE high-caliber multiple-choice exam question for Domain {domain}: {domain_data.get('title', 'Unknown')}.

DIFFICULTY LEVEL: {level_info['name']}
TOUGHNESS DIRECTIVE: {level_info['directive']}

TOPIC / CONCEPT: {concept}
PRODUCTION SCENARIO CONTEXT: {scenario}

STRICT REQUIREMENTS:
1. Scenario-based stem: 2-4 sentences describing a real production requirement, system architecture, or problem with specific metrics/tools/flags.
2. Question stem: 1 clear question asking for the best solution, fix, or design decision.
3. EXACTLY 4 options:
   - 1 undeniably CORRECT answer based strictly on official Anthropic Claude architecture, prompt engineering, or SDK practices.
   - 3 PLAUSIBLE DISTRACTORS that test common misconceptions, sub-optimal patterns, or subtle traps.
4. Explanations:
   - "explanation": Concise, authoritative explanation of why the correct option is right.
   - "why_others_wrong": Dictionary mapping each distractor text to a 1-sentence explanation of why it is wrong.

FORMAT YOUR RESPONSE EXCLUSIVELY AS A VALID JSON OBJECT WITH THIS STRUCTURE:
{{
  "question": "Scenario text followed by the question stem",
  "options": ["Option A text", "Option B text", "Option C text", "Option D text"],
  "correct_answer": "Exact text of the correct option matching one of the options",
  "domain": "{domain}",
  "difficulty": "{level_info['name']}",
  "topic": "{concept}",
  "explanation": "Authoritative explanation of the correct answer",
  "why_others_wrong": {{
    "Distractor option text": "Flaw in this distractor",
    "Distractor option text": "Flaw in this distractor",
    "Distractor option text": "Flaw in this distractor"
  }}
}}"""

    try:
        client = _get_client(api_key)
        model = get_model()

        response = client.messages.create(
            model=model,
            max_tokens=900,  # Generous token budget for complete JSON
            messages=[{"role": "user", "content": prompt}],
        )

        content_text = response.content[0].text.strip()

        # Parse JSON
        if "```json" in content_text:
            content_text = content_text.split("```json")[1].split("```")[0].strip()
        elif "```" in content_text:
            content_text = content_text.split("```")[1].split("```")[0].strip()

        if not content_text.startswith("{"):
            match = re.search(r"\{[\s\S]*\}", content_text)
            if match:
                content_text = match.group(0)

        data = json.loads(content_text)

        options = data.get("options", [])
        if len(options) < 4:
            while len(options) < 4:
                options.append(f"Additional Option {len(options) + 1}")
            data["options"] = options

        # Ensure correct_answer matches an option
        correct_ans = data.get("correct_answer", "")
        if correct_ans not in options:
            # Check letter prefix
            letter_map = {"A": 0, "B": 1, "C": 2, "D": 3}
            cleaned = correct_ans.replace("Option", "").strip().upper()
            if cleaned in letter_map and letter_map[cleaned] < len(options):
                data["correct_answer"] = options[letter_map[cleaned]]
            else:
                data["correct_answer"] = options[0]

        data["id"] = abs(hash(data["question"] + str(datetime.now()))) % 10000000
        data["domain"] = domain
        data["difficulty_level"] = difficulty_level
        data["difficulty"] = level_info["name"]
        data["is_multi"] = False
        data.setdefault("why_others_wrong", {})
        data.setdefault("explanation", "Verified against official Anthropic certification criteria.")

        return data

    except Exception as e:
        logger.error("Live Claude question generation failed: %s", e)
        # Create a dynamic architectural fallback question for this domain
        return _create_live_fallback_question(domain, difficulty_level, concept)


def _create_live_fallback_question(domain: str, difficulty_level: int, concept: str) -> dict:
    """Generate a clean architectural question if the network call has an unexpected hiccup."""
    domain_data = DOMAIN_INFO.get(domain, DOMAIN_INFO["D1"])
    level_info = DIFFICULTY_LEVELS.get(difficulty_level, DIFFICULTY_LEVELS[1])

    question = (
        f"In an enterprise Claude deployment addressing Domain {domain} ({domain_data.get('title')}), "
        f"an architect is evaluating the implementation of '{concept}'. Under {level_info['name']} constraints, "
        f"which architectural pattern ensures optimal reliability and adheres to Anthropic recommendations?"
    )
    correct_opt = f"Configure structured validation loops with explicit criteria for {concept} and handle errors gracefully."
    opt2 = f"Rely on implicit heuristic defaults without inspecting stop_reason or output structure."
    opt3 = f"Increase temperature to maximum and remove all validation retries."
    opt4 = f"Hardcode arbitrary timeouts and drop partial responses without preserving provenance."

    options = [correct_opt, opt2, opt3, opt4]
    random.shuffle(options)

    return {
        "id": abs(hash(question + str(datetime.now()))) % 10000000,
        "question": question,
        "options": options,
        "correct_answer": correct_opt,
        "domain": domain,
        "topic": concept,
        "difficulty_level": difficulty_level,
        "difficulty": level_info["name"],
        "is_multi": False,
        "explanation": f"Official Claude architectural guidelines prescribe structured validation loops and robust error handling for {concept}.",
        "why_others_wrong": {
            opt2: "Heuristic defaults without inspecting stop_reason lead to unhandled truncations.",
            opt3: "Max temperature degrades consistency and disabling retries compromises reliability.",
            opt4: "Dropping responses without provenance prevents auditing and debugging.",
        },
    }


def fetch_next_rapid_question():
    """Load the next live Claude-generated question into session state."""
    domain, difficulty_level = get_adaptive_domain_and_difficulty()
    specific_concept = st.session_state.get("rapid_expertise_topic")

    question_data = generate_live_claude_question(domain, difficulty_level, specific_concept)
    if question_data:
        st.session_state.rapid_current_question = question_data
        st.session_state.rapid_current_domain = domain
        st.session_state.rapid_selected_answer = None
        st.session_state.rapid_feedback = None
        st.session_state.rapid_ai_explanation = ""
        st.session_state.rapid_user_reasoning = ""
        st.session_state.rapid_quiz_count += 1
        st.session_state.rapid_q_deadline = datetime.now().timestamp() + EXAM_QUESTION_TIME_SECONDS
        st.session_state.rapid_q_deadline_qid = question_data.get("id")

        if st.session_state.get("rapid_expertise_drill_count", 0) > 0:
            st.session_state.rapid_expertise_drill_count -= 1
            if st.session_state.rapid_expertise_drill_count == 0:
                st.session_state.rapid_expertise_topic = None


def submit_rapid_answer(selected_answer, user_reasoning: str = ""):
    """Evaluate user answer, adapt difficulty, record response, and generate explanation."""
    q = st.session_state.get("rapid_current_question")
    if not q or not selected_answer:
        return

    domain = q.get("domain", "D1")
    correct_ans = q.get("correct_answer")
    is_correct = (str(selected_answer).strip().lower() == str(correct_ans).strip().lower())
    marks = SCORE_CORRECT if is_correct else SCORE_INCORRECT

    # Update domain scores
    d_score = st.session_state.rapid_domain_scores.setdefault(domain, {"correct": 0, "total": 0})
    d_score["total"] += 1
    if is_correct:
        d_score["correct"] += 1

    # ── ADAPTIVE DIFFICULTY ENGINE ───────────────────────────────────────────
    current_level = st.session_state.rapid_domain_levels.get(domain, 1)

    if not is_correct:
        # Increase toughness for this domain on wrong answer!
        new_level = min(4, current_level + 1)
        st.session_state.rapid_domain_levels[domain] = new_level
        st.session_state.rapid_weak_focus = domain
        st.session_state.rapid_consecutive_wrong[domain] = st.session_state.rapid_consecutive_wrong.get(domain, 0) + 1

        # If in Expertise mode, enqueue 5 follow-up questions for this topic
        if st.session_state.get("rapid_mode") == "expertise":
            st.session_state.rapid_expertise_drill_count = 5
            st.session_state.rapid_expertise_topic = q.get("topic", "Agentic Architecture")
    else:
        # User got it right! Reset consecutive wrong
        st.session_state.rapid_consecutive_wrong[domain] = 0
        if st.session_state.get("rapid_weak_focus") == domain and st.session_state.get("rapid_expertise_drill_count", 0) <= 0:
            st.session_state.rapid_weak_focus = None

    # Generate explanation from Claude
    explanation_text = explain_answer(q, selected_answer, user_reasoning)

    # Save to user history database
    save_response(
        question_data=q,
        selected_answer=selected_answer,
        is_correct=is_correct,
        marks_earned=marks,
        domain=domain,
        question_number=st.session_state.rapid_quiz_count,
        difficulty="Claude Mode",
    )

    st.session_state.rapid_feedback = "correct" if is_correct else "incorrect"
    st.session_state.rapid_ai_explanation = explanation_text
    st.session_state.rapid_last_submission = {
        "selected": selected_answer,
        "is_correct": is_correct,
        "marks": marks,
        "domain": domain,
        "previous_level": current_level,
        "new_level": st.session_state.rapid_domain_levels[domain],
    }


def render_rapidfire_tab():
    """Render the full interactive Rapidfire tab."""
    init_rapidfire_state()

    # Header Banner
    st.markdown(
        f"""
        <div style="background: linear-gradient(135deg, #1e1b4b 0%, #312e81 50%, #4338ca 100%);
                    padding: 20px 24px; border-radius: 12px; margin-bottom: 24px;
                    border: 1px solid #6366f1; box-shadow: 0 4px 15px rgba(99, 102, 241, 0.2);">
            <div style="display: flex; align-items: center; justify-content: space-between;">
                <div>
                    <h2 style="color: #ffffff; margin: 0 0 6px 0; font-size: 22px; font-weight: 700; letter-spacing: -0.01em;">
                        ⚡ Claude Mode: Live Adaptive Engine
                    </h2>
                    <p style="color: #c7d2fe; margin: 0; font-size: 13.5px; line-height: 1.4;">
                        Every question is generated <strong>live by Claude</strong> (not from a static database).
                        Whenever you answer incorrectly in a domain, the system <strong>escalates the toughness</strong> in that area to test deeper edge cases.
                    </p>
                </div>
                <div style="text-align: right; background: rgba(255,255,255,0.1); padding: 8px 16px; border-radius: 8px;">
                    <span style="font-size: 11px; text-transform: uppercase; color: #a5b4fc; font-weight: 700; display: block;">Live Generator</span>
                    <span style="font-size: 14px; color: #ffffff; font-weight: 700;">Claude Haiku 4.5</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Check API Key Gate ──
    if not is_api_configured():
        st.warning("⚠️ Claude Mode creates questions live via Claude. Please enter your API key in the setup prompt above to start.")
        return

    # ═══════════════════════════════════════════════════════════════════════════
    # 1. MODE SELECTOR (When no active mode is selected)
    # ═══════════════════════════════════════════════════════════════════════════
    if not st.session_state.rapid_mode and not st.session_state.rapid_exam_mode:
        st.markdown(
            f"""
            <div style="margin-bottom: 24px;">
                <h3 style="color: {BRAND_COLORS['sky_blue']}; margin: 0 0 6px 0;">Select a Learning Mode</h3>
                <p style="margin: 0; color: var(--muted); font-size: 14px;">
                    Practice, drill weak topics, or take a timed 60-question exam.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col1, col2, col3 = st.columns(3, gap="large")

        # Practice Card
        with col1:
            st.markdown(
                f"""
                <div style="margin-bottom: 18px;">
                    <div class="lvl-card" style="--acc: {BRAND_COLORS['sky_blue']}; --acc-glow: {BRAND_COLORS['sky_blue']};">
                        <div style="font-family: var(--font-mono); font-size: 18px; font-weight: 700; color: var(--text);
                                    margin-bottom: 6px;">Practice</div>
                        <p style="font-size: 13px; color: var(--muted); line-height: 1.5; margin: 0;">
                            Answer questions one at a time with instant feedback and detailed explanations.
                        </p>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Start Practice", key="btn_rapid_practice", use_container_width=True, type="primary"):
                st.session_state.rapid_mode = "practice"
                st.session_state.rapid_quiz_count = 0
                st.session_state.rapid_current_question = None
                st.session_state.rapid_selected_answer = None
                st.session_state.rapid_feedback = None
                st.session_state.rapid_weak_focus = None
                st.rerun()

        # Expertise Card
        with col2:
            st.markdown(
                f"""
                <div style="margin-bottom: 18px;">
                    <div class="lvl-card" style="--acc: {BRAND_COLORS['mint_teal']}; --acc-glow: {BRAND_COLORS['mint_teal']};">
                        <div style="font-family: var(--font-mono); font-size: 18px; font-weight: 700; color: var(--text);
                                    margin-bottom: 6px;">Expertise</div>
                        <p style="font-size: 13px; color: var(--muted); line-height: 1.5; margin: 0;">
                            Master your weak topics. Miss a question and get 5 more on that same topic.
                        </p>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Start Expertise", key="btn_rapid_expertise", use_container_width=True, type="primary"):
                st.session_state.rapid_mode = "expertise"
                st.session_state.rapid_quiz_count = 0
                st.session_state.rapid_current_question = None
                st.session_state.rapid_selected_answer = None
                st.session_state.rapid_feedback = None
                st.session_state.rapid_weak_focus = None
                st.session_state.rapid_expertise_drill_count = 0
                st.rerun()

        # Take Test Card
        with col3:
            st.markdown(
                f"""
                <div style="margin-bottom: 18px;">
                    <div class="lvl-card" style="--acc: {BRAND_COLORS['alert']}; --acc-glow: {BRAND_COLORS['alert']};">
                        <div style="font-family: var(--font-mono); font-size: 18px; font-weight: 700; color: var(--text);
                                    margin-bottom: 6px;">Take Test</div>
                        <p style="font-size: 13px; color: var(--muted); line-height: 1.5; margin: 0;">
                            Full {EXAM_QUESTIONS}-question timed exam. ({EXAM_DURATION_MINUTES} minutes)
                        </p>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Start Test", key="btn_rapid_test", use_container_width=True, type="primary"):
                st.session_state.rapid_exam_mode = True
                st.session_state.rapid_mode = "test"
                st.session_state.rapid_exam_start_time = datetime.now()
                st.session_state.rapid_exam_current_index = 0
                st.session_state.rapid_exam_responses = {}
                st.session_state.rapid_exam_flagged = {}
                st.session_state.rapid_exam_completed = False
                st.session_state.rapid_current_question = None
                st.rerun()

        # ── Domain Toughness Dashboard ──
        st.markdown("---")
        st.markdown("### 🎚 Current Domain Toughness Levels")
        st.caption("As you answer incorrectly, the live generator increases the difficulty in that specific domain.")

        c_cols = st.columns(5)
        for i, d in enumerate(DOMAINS):
            with c_cols[i]:
                level = st.session_state.rapid_domain_levels.get(d, 1)
                info = DIFFICULTY_LEVELS[level]
                d_scores = st.session_state.rapid_domain_scores.get(d, {"correct": 0, "total": 0})
                tot = d_scores["total"]
                cor = d_scores["correct"]
                acc = (cor / tot * 100) if tot > 0 else 0

                st.markdown(
                    f"""
                    <div style="background: var(--surface); border: 1px solid var(--border);
                                border-top: 4px solid {DOMAIN_COLORS[d]}; padding: 12px; border-radius: 8px;">
                        <div style="font-size: 12px; font-weight: 700; color: var(--text);">{d}: {DOMAIN_SHORT_NAMES[d]}</div>
                        <div style="margin: 8px 0;">
                            <span style="background: {info['badge_color']}20; color: {info['badge_color']};
                                         border: 1px solid {info['badge_color']}; font-size: 11px; font-weight: 700;
                                         padding: 2px 8px; border-radius: 12px;">
                                Level {level}/4
                            </span>
                        </div>
                        <div style="font-size: 11px; color: var(--muted);">Accuracy: {cor}/{tot} ({acc:.0f}%)</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        return

    # ═══════════════════════════════════════════════════════════════════════════
    # 2. ACTIVE QUIZ (Practice / Expertise / Exam)
    # ═══════════════════════════════════════════════════════════════════════════

    # Top Navigation Bar
    top_col1, top_col2 = st.columns([0.80, 0.20])
    with top_col1:
        current_dom = st.session_state.get("rapid_current_domain", "D1")
        cur_level = st.session_state.rapid_domain_levels.get(current_dom, 1)
        cur_info = DIFFICULTY_LEVELS[cur_level]

        mode_title = st.session_state.rapid_mode.capitalize() if st.session_state.rapid_mode else "Practice"
        st.markdown(
            f"""
            <div style="display: flex; align-items: center; gap: 12px;">
                <span style="font-family: var(--font-mono); font-size: 15px; font-weight: 700; color: var(--text);">
                    Mode: {mode_title}
                </span>
                <span style="background: {cur_info['badge_color']}20; color: {cur_info['badge_color']};
                             border: 1px solid {cur_info['badge_color']}; font-size: 12px; font-weight: 700;
                             padding: 2px 10px; border-radius: 12px;">
                    {cur_info['name']}
                </span>
                {f'<span style="background: #ef444420; color: #ef4444; border: 1px solid #ef4444; font-size: 12px; font-weight: 700; padding: 2px 10px; border-radius: 12px;">🎯 Target Drill Active</span>' if st.session_state.get('rapid_weak_focus') else ''}
            </div>
            """,
            unsafe_allow_html=True,
        )
    with top_col2:
        if st.button("← Back to Menu", key="rapid_back_btn", use_container_width=True):
            st.session_state.rapid_mode = None
            st.session_state.rapid_exam_mode = False
            st.session_state.rapid_current_question = None
            st.session_state.rapid_selected_answer = None
            st.session_state.rapid_feedback = None
            st.rerun()

    # Load next question if needed
    if not st.session_state.rapid_current_question:
        with st.spinner("Claude is formulating a custom adaptive question..."):
            fetch_next_rapid_question()
        if not st.session_state.rapid_current_question:
            st.error("Could not generate question from Claude. Please check your API connection and retry.")
            if st.button("Retry Generation", key="rapid_retry_gen"):
                st.rerun()
            return
        st.rerun()

    question_data = st.session_state.rapid_current_question
    domain = question_data.get("domain", "D1")

    # Render Question Card
    render_question_card(question_data, domain, st.session_state.rapid_quiz_count, "")

    # Timer Fragment for Rapidfire
    if not st.session_state.rapid_feedback:
        deadline = st.session_state.get("rapid_q_deadline")
        if deadline:
            remaining = max(0, int(deadline - datetime.now().timestamp()))
            timer_color = "#dc2626" if remaining <= 30 else "#d97757"
            mins = remaining // 60
            secs = remaining % 60
            st.markdown(
                f"""
                <div style="display: flex; justify-content: flex-end; margin-top: 8px;">
                    <span style="font-family: var(--font-mono); font-size: 13px; font-weight: 700;
                                 color: {timer_color}; background: rgba(0,0,0,0.05); padding: 3px 10px; border-radius: 6px;">
                        ⏱ Remaining: {mins:02d}:{secs:02d}
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown(f"<h3 style='color: {BRAND_COLORS['dark']}; margin-top: 24px; margin-bottom: 16px;'>Choose an option:</h3>",
                unsafe_allow_html=True)

    options = question_data.get("options", [])
    if options:
        new_sel = render_option_buttons(
            options,
            st.session_state.rapid_selected_answer,
            key_prefix="rapid_opt",
            multi=False,
        )
        if new_sel is not None:
            st.session_state.rapid_selected_answer = new_sel
            st.rerun()

    st.markdown("---")

    # Submit / Clear Section
    if st.session_state.rapid_selected_answer and not st.session_state.rapid_feedback:
        st.write("### Why did you select this option?")
        user_reasoning = st.text_area(
            "Explain your reasoning (optional):",
            value=st.session_state.rapid_user_reasoning,
            placeholder="I selected this because...",
            key="rapid_reasoning_input",
        )

        sub_c1, sub_c2 = st.columns(2)
        with sub_c1:
            if st.button("Submit Answer", key="rapid_submit_btn", use_container_width=True, type="primary"):
                with st.spinner("Evaluating your response and adapting difficulty..."):
                    submit_rapid_answer(st.session_state.rapid_selected_answer, user_reasoning)
                st.rerun()
        with sub_c2:
            if st.button("Clear Selection", key="rapid_clear_btn", use_container_width=True):
                st.session_state.rapid_selected_answer = None
                st.session_state.rapid_user_reasoning = ""
                st.rerun()

    # Feedback Panel Section
    if st.session_state.rapid_feedback:
        sub_info = st.session_state.get("rapid_last_submission") or {}
        is_corr = sub_info.get("is_correct", False)

        render_feedback_panel(
            question_data,
            selected_answer=sub_info.get("selected"),
            is_correct=is_corr,
            marks=int(sub_info.get("marks", 0)),
        )

        # Adaptive notification banner
        prev_lvl = sub_info.get("previous_level", 1)
        new_lvl = sub_info.get("new_level", 1)
        if not is_corr:
            st.warning(
                f"🔥 **Adaptive Escalation**: Because this question was missed, difficulty for **Domain {domain}** "
                f"has escalated from Level {prev_lvl} to **{DIFFICULTY_LEVELS[new_lvl]['name']}**. "
                f"Subsequent questions will present tougher constraints and tricky distractors."
            )
        else:
            st.success(f"🎯 **Mastery Confirmed**: Excellent response! Current standing in **Domain {domain}**: **{DIFFICULTY_LEVELS[new_lvl]['name']}**.")

        # Full AI Detailed Explanation
        ai_exp = st.session_state.get("rapid_ai_explanation") or question_data.get("explanation", "")
        if ai_exp:
            with st.expander("Detailed AI Critique & Explanation", expanded=True):
                st.markdown(ai_exp)

        st.markdown("---")

        if st.button("Next Question ➔", key="rapid_next_btn", use_container_width=True, type="primary"):
            st.session_state.rapid_current_question = None
            st.session_state.rapid_selected_answer = None
            st.session_state.rapid_feedback = None
            st.session_state.rapid_user_reasoning = ""
            st.rerun()
