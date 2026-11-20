"""Claude Certification MCQ Quiz - Main Streamlit Application.

Modular rewrite with:
- UI-based API key entry (no .env dependency)
- Fixed answer letter mapping and comparison logic
- Question recycling
- CSV export
- Spaced repetition
- Question feedback
- Dark mode
- Structured logging
- Proper error handling
"""

import json
import csv
import io
from datetime import datetime, timedelta

import streamlit as st

# ── Module Imports ──────────────────────────────────────────────────────────
from constants import (
    BRAND_COLORS,
    DOMAINS,
    DOMAIN_INFO,
    DOMAIN_NAMES,
    DOMAIN_SHORT_NAMES,
    DOMAIN_COLORS,
    DOMAIN_WEIGHTS,
    SCORE_CORRECT,
    SCORE_INCORRECT,
    EXAM_DURATION_MINUTES,
    EXAM_QUESTIONS,
    EXAM_QUESTION_TIME_SECONDS,
    EXAM_QUESTION_ALERT_REMAINING,
    SKILL_ANALYSIS_MIN_QUESTIONS,
    WEAK_DOMAIN_THRESHOLD,
    QUIZ_MODE_PRACTICE,
    QUIZ_MODE_EXPERTISE,
    QUIZ_MODE_TEST,
    EXPERTISE_FOLLOWUP_COUNT,
    get_logger,
)
from config import get_api_key, is_api_configured, show_api_key_setup, render_api_status
from database import (
    init_database,
    clear_all_data,
    get_all_responses,
    save_question_feedback,
)
from quiz_engine import (
    get_next_question,
    get_next_domain,
    submit_answer,
    generate_mock_exam,
    get_least_used_letter,
    _answer_matches,
    _display_answer,
)
from question_source import get_question_source, is_local_source_available
from analytics import (
    calculate_session_stats,
    calculate_overall_stats,
    get_skill_analysis,
    export_responses_csv,
    get_domain_accuracy_breakdown,
)
from ui_components import (
    render_header,
    render_brand_css,
    render_dark_mode_css,
    render_exam_mode_css,
    render_question_card,
    render_option_buttons,
    render_domain_badge,
    render_sidebar_stats,
    render_feedback_panel,
    extract_scenario,
)
from rapidfire_engine import render_rapidfire_tab

logger = get_logger("main")

# ── Database Initialization ────────────────────────────────────────────────
init_database()

# ── Page Config ────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Claude Certification - Intelligent Learning Assist",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Render Theme ───────────────────────────────────────────────────────────
render_brand_css()
render_dark_mode_css()

# ── API Key Gate ───────────────────────────────────────────────────────────
if not is_api_configured():
    render_header()
    show_api_key_setup()
    st.stop()

# ── Session State Initialization ──────────────────────────────────────────
SESSION_DEFAULTS = {
    "page": "Quiz",
    "conversation_history": [],
    "current_question": None,
    "selected_answer": None,
    "feedback": None,
    "last_submission": None,
    "ai_explanation": "",
    "quiz_count": 0,
    "domain_scores": {d: {"marks": 0, "total": 0} for d in DOMAINS},
    "current_domain": None,
    "domain_order": list(DOMAINS),
    "domain_question_count": {d: 0 for d in DOMAINS},
    "user_reasoning": "",
    "show_analysis": False,
    "question_queue": [],
    "seen_question_ids": set(),
    "generating_questions": False,
    "confirm_delete": False,
    "quiz_mode": None,
    "expertise_topic": None,
    "expertise_followups": 0,
    "exam_mode": False,
    "exam_start_time": None,
    "exam_questions": [],
    "exam_responses": {},
    "exam_current_index": 0,
    "exam_completed": False,
    "exam_flagged": {},
    "answer_letters": [],
    "exam_q_deadline": None,
    "exam_q_deadline_idx": -1,
    "exam_q_alerted": False,
    "exam_timeout_popup": False,
    "quiz_q_deadline": None,
    "quiz_q_deadline_qid": None,
    "quiz_q_alerted": False,
    "quiz_timeout_popup": False,
}

for key, default in SESSION_DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = default


def _question_timer_html(time_text: str, warn: bool, expired: bool) -> None:
    """Shared styled countdown bar for exam and quiz question timers."""
    state_cls = " expired" if expired else (" warn" if warn else "")
    msg = "Time out!" if expired else (f"Only {time_text} remaining!" if warn else "")
    st.html(f"""
    <style>
        #q-timer {{
            display: flex; align-items: center; gap: 14px;
            background: var(--surface); border: 2px solid var(--border);
            border-bottom-width: 5px; border-radius: 12px;
            padding: 12px 18px; margin-bottom: 14px; box-shadow: var(--shadow-sm);
        }}
        #q-timer .qt-label {{
            font-family: var(--font-mono); font-size: 12px; font-weight: 700;
            text-transform: uppercase; letter-spacing: 0.8px; color: var(--muted);
        }}
        #q-timer .qt-time {{
            font-family: var(--font-mono); font-weight: 700; font-size: 20px; color: var(--text);
        }}
        #q-timer .qt-msg {{
            margin-left: auto; font-size: 13px; font-weight: 600; color: var(--text);
        }}
        #q-timer.warn {{ border-color: #d97706; background: #f59e0b; }}
        #q-timer.warn .qt-time, #q-timer.warn .qt-msg, #q-timer.warn .qt-label {{ color: #ffffff; }}
        #q-timer.warn .qt-msg::before {{ content: "Alert:  "; }}
        #q-timer.expired {{
            border-color: #dc2626;
            background: #fee2e2;
            animation: qt-blink 0.9s ease-in-out infinite;
        }}
        #q-timer.expired .qt-time, #q-timer.expired .qt-msg {{ color: #dc2626; }}
        @keyframes qt-blink {{
            0%, 100% {{
                border-color: #dc2626;
                background: #fee2e2;
                box-shadow: 0 0 0 4px rgba(220, 38, 38, 0.35);
            }}
            50% {{
                border-color: #7f1d1d;
                background: #ffffff;
                box-shadow: 0 0 0 8px rgba(220, 38, 38, 0.12);
            }}
        }}
    </style>
    <div id="q-timer"{state_cls}>
        <span class="qt-label">Time left (this question)</span>
        <span class="qt-time">{time_text}</span>
        <span class="qt-msg">{msg}</span>
    </div>
    """)


def _alert_bubble_html(message: str, tone: str) -> None:
    """Pulsing alert bubble shown under the timer at the 1-minute mark and on timeout."""
    st.html(f"""
    <style>
        .alert-bubble {{
            display: inline-flex; align-items: center; gap: 10px;
            margin: 14px auto 6px auto;
            padding: 10px 18px;
            border-radius: 999px;
            font-family: 'Fira Code', Consolas, monospace;
            font-size: 14px; font-weight: 700; letter-spacing: 0.4px;
            animation: bubble-pulse 1.2s ease-in-out infinite;
        }}
        .alert-bubble.warn {{
            color: #ffffff; background: #f59e0b; border: 1.5px solid #d97706;
            box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.22);
        }}
        .alert-bubble.danger {{
            color: #991b1b; background: #fee2e2; border: 1.5px solid #dc2626;
            box-shadow: 0 0 0 3px rgba(220, 38, 38, 0.18);
        }}
        .alert-bubble .bell {{
            font-size: 18px; line-height: 1;
        }}
        @keyframes bubble-pulse {{
            0%, 100% {{ transform: scale(1); opacity: 1; }}
            50% {{ transform: scale(1.04); opacity: 0.88; }}
        }}
    </style>
    <div class="alert-bubble {tone}">
        <span class="bell">&#9202;</span>
        <span>{message}</span>
    </div>
    """)


@st.fragment(run_every="1s")
def exam_question_timer_fragment():
    """Per-question 2-minute countdown. Alerts at 1 minute left; on timeout,
    shows a popup and auto-advances to the next question (or submits the exam)."""
    deadline = st.session_state.get("exam_q_deadline")
    if not deadline:
        return

    remaining = max(0.0, deadline - datetime.now().timestamp())
    total_s = int(remaining)
    minutes, secs = divmod(total_s, 60)
    time_text = f"{minutes:02d}:{secs:02d}"

    warn = 0 < total_s <= EXAM_QUESTION_ALERT_REMAINING
    expired = total_s <= 0
    _question_timer_html(time_text, warn, expired)

    if warn:
        _alert_bubble_html(f"Only {time_text} left — answer soon!", "warn")
    elif expired:
        _alert_bubble_html("Time is up!", "danger")

    if warn and not st.session_state.get("exam_q_alerted"):
        st.session_state.exam_q_alerted = True
        st.toast(f"Alert: only {time_text} remaining for this question!")

    if expired and not st.session_state.get("exam_timeout_popup"):
        st.session_state.exam_timeout_popup = True
        st.session_state.exam_q_alerted = False
        st.rerun()


def show_exam_timeout_popup():
    """Modal popup shown when a question's 2-minute timer expires."""
    if not st.session_state.get("exam_timeout_popup"):
        return

    @st.dialog("Time Out!")
    def _dialog():
        st.markdown(
            f"Your **2 minutes** for this question are up. "
            f"Moving to the next question (or submitting the exam)."
        )
        if st.button("OK", key="exam_timeout_ok", use_container_width=True):
            st.session_state.exam_timeout_popup = False
            total_q_count = len(st.session_state.get("exam_questions") or [])
            current_q_idx = st.session_state.get("exam_current_index", 0)
            if current_q_idx < total_q_count - 1:
                st.session_state.exam_current_index = current_q_idx + 1
            else:
                st.session_state.exam_completed = True
            st.rerun()

    _dialog()


@st.fragment(run_every="1s")
def quiz_question_timer_fragment():
    """Per-question 2-minute countdown for the Practice/Expertise quiz flow."""
    deadline = st.session_state.get("quiz_q_deadline")
    if not deadline:
        return

    remaining = max(0.0, deadline - datetime.now().timestamp())
    total_s = int(remaining)
    minutes, secs = divmod(total_s, 60)
    time_text = f"{minutes:02d}:{secs:02d}"

    warn = 0 < total_s <= EXAM_QUESTION_ALERT_REMAINING
    expired = total_s <= 0
    _question_timer_html(time_text, warn, expired)

    if warn:
        _alert_bubble_html(f"Only {time_text} left — answer soon!", "warn")
    elif expired:
        _alert_bubble_html("Time is up!", "danger")

    if warn and not st.session_state.get("quiz_q_alerted"):
        st.session_state.quiz_q_alerted = True
        st.toast(f"Alert: only {time_text} remaining for this question!")

    if expired and not st.session_state.get("quiz_timeout_popup"):
        st.session_state.quiz_timeout_popup = True
        st.session_state.quiz_q_alerted = False
        st.rerun()


def show_quiz_timeout_popup():
    """Modal popup shown when the Practice/Expertise question timer expires."""
    if not st.session_state.get("quiz_timeout_popup"):
        return

    @st.dialog("Time Out!")
    def _dialog():
        st.markdown(
            f"Your **2 minutes** for this question are up. "
            f"Moving to the next question."
        )
        if st.button("OK", key="quiz_timeout_ok", use_container_width=True):
            st.session_state.quiz_timeout_popup = False
            st.session_state.current_question = None
            st.session_state.selected_answer = None
            st.session_state.feedback = None
            st.session_state.user_reasoning = ""
            get_next_question()
            st.rerun()

    _dialog()

# ── Header ─────────────────────────────────────────────────────────────────
# Hidden during a mock exam for a clean, full-screen exam view
if not st.session_state.exam_mode:
    render_header()

    # Display source status if local questions are available
    if is_local_source_available():
        source = get_question_source()
        stats = source.get_stats()
        if stats:
            diff_info = ", ".join(f"{v:,} {k}" for k, v in stats.get("difficulty", {}).items()) or "—"
            multi_note = f" | {stats.get('multi_select', 0):,} multi-select" if stats.get("multi_select") else ""
            st.caption(
                f"Question bank: {stats['total']:,} pre-generated questions "
                f"(Direct Recall / Applied / Multi-step: {diff_info}){multi_note}."
            )

# ── Navigation Tabs ────────────────────────────────────────────────────────
tab1, tab_rapid, tab2, tab3, tab4 = st.tabs(["Quiz", "Claude Mode", "History", "Skill Analysis", "Scores"])

# ── Sidebar Stats ──────────────────────────────────────────────────────────
# Hide sidebar stats during the mock exam for a clean, full-screen VUE-style UI
if not st.session_state.exam_mode:
    render_sidebar_stats(st.session_state.domain_scores)

# Generate Question Panel (collapsible in sidebar)
if st.session_state.get("show_generate_panel", False):
    st.sidebar.markdown("### ⚗ Generate Question")
    st.sidebar.markdown("*Click to have Claude create a new exam question*")
    
    # Domain selection
    target_domain = st.sidebar.selectbox(
        "Select Domain",
        options=DOMAINS,
        format_func=lambda d: DOMAIN_NAMES.get(d, d),
        index=DOMAINS.index(st.session_state.get("generate_domain", "D1")),
        key="generate_domain_selector",
    )
    
    # Topic/concept selection from DOMAIN_INFO
    domain_info = DOMAIN_INFO.get(target_domain, DOMAIN_INFO["D1"])
    concept_options = ["-- Select a concept --"] + domain_info.get("concepts", [])
    selected_concept = st.sidebar.selectbox(
        "Select Topic/Concept",
        options=concept_options,
        index=concept_options.index(st.session_state.get("generate_concept", "-- Select a concept --")),
        key="generate_concept_selector",
    )
    
    st.sidebar.markdown("---")
    
    col_gen1, col_gen2 = st.sidebar.columns(2)
    with col_gen1:
        if st.button("Generate Question", use_container_width=True, type="primary"):
            if not is_api_configured():
                st.sidebar.error("Please configure API key first")
            elif selected_concept == "-- Select a concept --":
                st.sidebar.error("Please select a topic/concept")
            else:
                with st.sidebar.spinner(f"Generating question for {target_domain}..."): 
                    try:
                        from ai_service import _get_client, get_model, API_MAX_TOKENS
                        
                        api_key = get_api_key()
                        client = _get_client(api_key)
                        model = get_model()
                        
                        # Build prompt based on selected concept
                        concepts = ", ".join(domain_info.get("concepts", [])[:3])
                        scenarios = domain_info.get("scenarios", ["production scenario"])[0]
                        
                        user_prompt = f"""Generate a Claude Certification exam question for Domain {target_domain}: {domain_info.get('title', 'Unknown')}.
Focus on: {concepts}
Use scenario context: {scenarios}
Generate ONE question with 4 options (A, B, C, D) about: {selected_concept}
Format as JSON with: question, options (4 texts), correct_answer (exact option text), explanation, domain="{target_domain}", why_others_wrong={{"option2": "specific flaw", "option3": "specific flaw", "option4": "specific flaw"}}
"""
                        
                        response = client.messages.create(
                            model=model,
                            max_tokens=API_MAX_TOKENS,
                            messages=[{"role": "user", "content": user_prompt}],
                        )
                        
                        assistant_message = response.content[0].text
                        json_str = assistant_message.strip()
                        
                        # Extract JSON from response
                        if "```json" in json_str:
                            json_str = json_str.split("```json")[1].split("```")[0].strip()
                        elif "```" in json_str:
                            json_str = json_str.split("```")[1].split("```")[0].strip()
                        
                        if not json_str.startswith("{"):
                            match = re.search(r"\{[\s\S]*\}", json_str)
                            if match:
                                json_str = match.group(0)
                        
                        import json
                        question_data = json.loads(json_str)
                        
                        # Ensure required fields
                        question_data.setdefault("explanation", "No explanation provided.")
                        question_data.setdefault("why_others_wrong", {})
                        question_data.setdefault("id", hash(str(datetime.now())) % 1000000)
                        question_data.setdefault("question", question_data.get("question", "Generated question"))
                        question_data.setdefault("options", question_data.get("options", [""] * 4))
                        question_data.setdefault("correct_answer", question_data.get("correct_answer", "Option A"))
                        question_data.setdefault("domain", target_domain)
                        question_data.setdefault("is_multi", False)
                        question_data.setdefault("difficulty", "Direct Recall")
                        
                        # Store in session state as current question
                        st.session_state.current_question = question_data
                        st.session_state.current_domain = target_domain
                        st.session_state.quiz_mode = st.session_state.get("quiz_mode", "practice")
                        st.session_state.quiz_count = st.session_state.get("quiz_count", 0) + 1
                        st.session_state.show_generate_panel = False
                        
                        st.sidebar.success("Question generated successfully!")
                        st.rerun()
                        
                    except json.JSONDecodeError as e:
                        st.sidebar.error(f"Invalid response from AI: {str(e)[:100]}")
                    except Exception as e:
                        st.sidebar.error(f"Generation failed: {str(e)[:100]}")
    
    with col_gen2:
        if st.button("Cancel", use_container_width=True):
            st.session_state.show_generate_panel = False
            st.rerun()



# ═══════════════════════════════════════════════════════════════════════════
# QUIZ TAB
# ═══════════════════════════════════════════════════════════════════════════
with tab1:
    # ── Mode Selector ────────────────────────────────────────────────
    if not st.session_state.quiz_mode and not st.session_state.exam_mode:
        st.markdown(
            f"""
            <div style="margin-bottom: 30px;">
                <h3 style="color: {BRAND_COLORS['sky_blue']}; margin: 0 0 8px 0;">Select a Learning Mode</h3>
                <p style="margin: 0; color: var(--muted); font-size: 14px;">
                    Practice, drill weak topics, or take a timed {EXAM_QUESTIONS}-question exam.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col1, col2, col3 = st.columns(3, gap="large")

        def _level_card_html(color: str, title: str, desc: str) -> str:
            return f"""
            <div style="margin-bottom: 18px;">
                <div class="lvl-card" style="--acc: {color}; --acc-glow: {color};">
                    <div style="font-family: var(--font-mono); font-size: 18px; font-weight: 700; color: var(--text);
                                margin-bottom: 6px; letter-spacing: -0.01em;">{title}</div>
                    <p style="font-size: 13px; color: var(--muted); line-height: 1.5; margin: 0;">{desc}</p>
                </div>
            </div>"""

        # Practice card
        with col1:
            st.markdown(
                _level_card_html(
                    BRAND_COLORS["sky_blue"], "Practice",
                    "Answer questions one at a time with instant feedback and detailed explanations.",
                ),
                unsafe_allow_html=True,
            )
            if st.button("Start Practice", key="btn_practice", use_container_width=True):
                st.session_state.quiz_mode = QUIZ_MODE_PRACTICE
                st.session_state.quiz_count = 0
                st.session_state.domain_scores = {d: {"marks": 0, "total": 0} for d in DOMAINS}
                st.session_state.question_queue = []
                st.session_state.seen_question_ids = set()
                st.session_state.current_question = None
                st.session_state.expertise_topic = None
                st.session_state.expertise_followups = 0
                st.session_state.quiz_q_deadline = None
                st.session_state.quiz_q_deadline_qid = None
                st.session_state.quiz_q_alerted = False
                st.session_state.quiz_timeout_popup = False
                st.rerun()

        # Expertise card
        with col2:
            st.markdown(
                _level_card_html(
                    BRAND_COLORS["mint_teal"], "Expertise",
                    f"Master your weak topics. Miss a question and get {EXPERTISE_FOLLOWUP_COUNT} more on that same topic.",
                ),
                unsafe_allow_html=True,
            )
            if st.button("Start Expertise", key="btn_expertise", use_container_width=True):
                st.session_state.quiz_mode = QUIZ_MODE_EXPERTISE
                st.session_state.quiz_count = 0
                st.session_state.domain_scores = {d: {"marks": 0, "total": 0} for d in DOMAINS}
                st.session_state.question_queue = []
                st.session_state.seen_question_ids = set()
                st.session_state.current_question = None
                st.session_state.expertise_topic = None
                st.session_state.expertise_followups = 0
                st.session_state.quiz_q_deadline = None
                st.session_state.quiz_q_deadline_qid = None
                st.session_state.quiz_q_alerted = False
                st.session_state.quiz_timeout_popup = False
                st.rerun()


# Take Test card (timed 60-question exam)
        with col3:
            st.markdown(
                _level_card_html(
                    BRAND_COLORS["alert"], "Take Test",
                    f"Full {EXAM_QUESTIONS}-question timed exam. ({EXAM_DURATION_MINUTES} minutes)",
                ),
                unsafe_allow_html=True,
            )
            if st.button("Start Test", key="btn_exam", use_container_width=True):
                with st.spinner("Generating exam questions..."):
                    st.session_state.exam_questions = generate_mock_exam()
                st.session_state.exam_mode = True
                st.session_state.exam_start_time = datetime.now()
                st.session_state.exam_current_index = 0
                st.session_state.exam_responses = {}
                st.session_state.exam_flagged = {}
                st.session_state.exam_completed = False
                st.session_state.exam_q_deadline = None
                st.session_state.exam_q_deadline_idx = -1
                st.session_state.exam_q_alerted = False
                st.session_state.exam_timeout_popup = False
                st.rerun()

    # ── Active Quiz Mode ───────────────────────────────────────────────
    else:
        render_domain_badge(st.session_state.quiz_mode or "")

        col1, col2 = st.columns([0.85, 0.15])
        with col2:
            if st.button("← Back to Menu", key="change_level", use_container_width=True):
                # Exit both practice and exam mode back to the mode selector
                st.session_state.quiz_mode = None
                st.session_state.current_question = None
                st.session_state.quiz_count = 0
                st.session_state.exam_mode = False
                st.session_state.exam_questions = []
                st.session_state.exam_responses = {}
                st.session_state.exam_current_index = 0
                st.session_state.exam_completed = False
                st.session_state.exam_start_time = None
                st.session_state.exam_q_deadline = None
                st.session_state.exam_q_deadline_idx = -1
                st.session_state.exam_q_alerted = False
                st.session_state.exam_timeout_popup = False
                st.session_state.expertise_topic = None
                st.session_state.expertise_followups = 0
                st.session_state.quiz_q_deadline = None
                st.session_state.quiz_q_deadline_qid = None
                st.session_state.quiz_q_alerted = False
                st.session_state.quiz_timeout_popup = False
                st.rerun()

        st.caption(f"Questions: {st.session_state.quiz_count}")

        # Expertise mode: show active topic drill info
        if st.session_state.quiz_mode == QUIZ_MODE_EXPERTISE and st.session_state.expertise_followups:
            st.success(
                f"Focus drill active: {st.session_state.expertise_followups} more questions on "
                f"'{st.session_state.expertise_topic}'."
            )

    # ── EXAM MODE ──────────────────────────────────────────────────────
    if st.session_state.exam_mode and st.session_state.exam_questions:
        render_exam_mode_css()
        show_exam_timeout_popup()
        exam_questions = st.session_state.exam_questions
        current_idx = st.session_state.exam_current_index

        # Timer
        if st.session_state.exam_start_time:
            elapsed = (datetime.now() - st.session_state.exam_start_time).total_seconds()
            total_seconds = EXAM_DURATION_MINUTES * 60
            remaining_seconds = max(0, total_seconds - int(elapsed))
            remaining_minutes = remaining_seconds // 60
            remaining_secs = remaining_seconds % 60

            if remaining_seconds <= 0 and not st.session_state.exam_completed:
                st.session_state.exam_completed = True
                st.rerun()

            timer_color = "#dc2626" if remaining_minutes < 5 else "rgba(255,255,255,0.18)"
            st.html(f"""
            <div style="display: flex; justify-content: space-between; align-items: center;
                        background: var(--grad-brand);
                        color: white; padding: 14px 22px; border-radius: 12px 12px 0 0;
                        border: 2px solid {BRAND_COLORS['dark_teal']}; border-bottom-width: 5px;
                        box-shadow: 0 4px 0 rgba(0,0,0,0.18);">
                <div style="font-family: var(--font-mono); font-weight: 700; font-size: 15px; letter-spacing: 0.02em;">
                    Claude Certification — Mock Exam
                </div>
                <div style="display: flex; align-items: center; gap: 10px;">
                    <span style="font-size: 13px; opacity: 0.85;">Remaining Time</span>
                    <span style="font-family: var(--font-mono); font-weight: 700; font-size: 17px;
                               background: {timer_color}; padding: 4px 14px; border-radius: 8px;
                               border: 1px solid rgba(255,255,255,0.25);">
                        {remaining_minutes:02d}:{remaining_secs:02d}
                    </span>
                </div>
            </div>
            """)

        if not st.session_state.exam_completed:
            current_q = exam_questions[current_idx]
            domain = current_q["domain"]
            domain_color = DOMAIN_COLORS.get(domain, BRAND_COLORS["dark_teal"])
            options = current_q.get("options", [])
            labels = ["A", "B", "C", "D"]
            total_q = len(exam_questions)

            answered_count = len(st.session_state.exam_responses)
            unanswered_count = total_q - answered_count
            flagged_count = len(st.session_state.exam_flagged)

            # ── Per-question countdown timer (2 min / question) ──
            per_q_seconds = EXAM_QUESTION_TIME_SECONDS
            if (st.session_state.exam_q_deadline is None
                    or st.session_state.exam_q_deadline_idx != current_idx):
                st.session_state.exam_q_deadline = datetime.now().timestamp() + per_q_seconds
                st.session_state.exam_q_deadline_idx = current_idx
                st.session_state.exam_q_alerted = False
            exam_question_timer_fragment()

            # ── Two-column VUE-style layout ──
            col_left, col_right = st.columns([2.2, 1.0], gap="medium")

            # ===== LEFT: Question + options =====
            with col_left:
                exam_q_text, exam_scenario = extract_scenario(current_q.get("question", ""))
                exam_scenario_block = ""
                if exam_scenario:
                    exam_scenario_block = f"""
                    <div style="margin-top: 16px; padding-top: 14px; border-top: 1px solid var(--border);
                                font-size: 13px; color: var(--muted); line-height: 1.5;">
                        <span style="font-family: var(--font-mono); font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; font-size: 11px; color: var(--accent-primary);">Scenario</span><br>
                        {exam_scenario}
                    </div>"""
                st.html(f"""
                <div style="background: var(--surface); border: 2px solid var(--border); border-bottom-width: 5px;
                            border-radius: 14px; box-shadow: var(--shadow-sm); padding: 24px 26px;">
                    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px;">
                        <span style="font-family: var(--font-mono); font-size: 12px; font-weight: 700; color: {domain_color};
                                     text-transform: uppercase; letter-spacing: 0.6px;">
                            Question {current_idx + 1} of {total_q}
                        </span>
                        <span style="font-size: 12px; font-weight: 600; color: var(--muted);">{domain}</span>
                    </div>
                    <hr style="border: none; border-top: 1px solid var(--border); margin: 6px 0 16px 0;">
                    <div style="font-size: 17px; color: var(--text); line-height: 1.6; font-weight: 600; font-family: var(--font);">
                        {exam_q_text}
                    </div>
                    {exam_scenario_block}
                </div>
                """)

                st.html('<div style="height: 6px;"></div>')

                # Option selection for the current question (single or multi-select)
                selected_answer = st.session_state.exam_responses.get(current_idx)
                is_multi = bool(current_q.get("is_multi", False))
                new_sel = render_option_buttons(
                    options, selected_answer,
                    key_prefix=f"exam_q_{current_idx}", multi=is_multi,
                )
                if new_sel is not None:
                    if is_multi and not new_sel:
                        st.session_state.exam_responses.pop(current_idx, None)
                    else:
                        st.session_state.exam_responses[current_idx] = new_sel
                    st.rerun()

                st.markdown("---")
                nav1, nav2, nav3 = st.columns([1, 1, 1])
                with nav1:
                    if current_idx > 0:
                        if st.button("← Previous", use_container_width=True):
                            st.session_state.exam_current_index -= 1
                            st.rerun()
                with nav2:
                    pass
                with nav3:
                    if current_idx < total_q - 1:
                        if st.button("Next →", use_container_width=True, type="primary"):
                            st.session_state.exam_current_index += 1
                            st.rerun()
                    else:
                        if st.button("Submit Exam", key="exam_submit_footer", use_container_width=True, type="primary"):
                            st.session_state.exam_completed = True
                            st.rerun()

            # ===== RIGHT: Navigation grid =====
            with col_right:
                st.html(f"""
                <div style="background: var(--surface); border: 2px solid var(--border); border-bottom-width: 5px;
                            border-radius: 14px; box-shadow: var(--shadow-sm); padding: 18px;">
                    <div style="font-family: var(--font-mono); font-weight: 700; color: var(--text); margin-bottom: 4px;">Questions</div>
                    <div style="font-size: 12px; color: var(--muted); margin-bottom: 12px;">
                        Answered: <b>{answered_count}</b> &nbsp;|&nbsp; Unanswered: <b>{unanswered_count}</b>
                    </div>
                </div>
                """)

                # Question number grid (10 per row)
                grid_cols = st.columns(10)
                for n in range(total_q):
                    col = grid_cols[n % 10]
                    if n % 10 == 0 and n > 0:
                        grid_cols = st.columns(10)
                        col = grid_cols[n % 10]
                    # Visually mark answered/flagged/current via button type
                    if n == current_idx:
                        mark = "primary"
                    elif n in st.session_state.exam_flagged:
                        mark = "secondary"
                    else:
                        mark = "tertiary"
                    with col:
                        if st.button(str(n + 1), key=f"nav_{n}", use_container_width=True, type=mark):
                            st.session_state.exam_current_index = n
                            st.rerun()

                st.markdown('<div style="height: 12px;"></div>', unsafe_allow_html=True)

                # Flag for review toggle
                is_flagged = current_idx in st.session_state.exam_flagged
                if is_flagged:
                    if st.button("Unflag this question", use_container_width=True):
                        del st.session_state.exam_flagged[current_idx]
                        st.rerun()
                else:
                    if st.button("Flag for review", use_container_width=True):
                        st.session_state.exam_flagged[current_idx] = True
                        st.rerun()

                if flagged_count > 0:
                    st.caption(f"{flagged_count} question(s) flagged for review")

                st.markdown("---")

                if st.button("Submit Exam", key="exam_submit_side", use_container_width=True, type="primary"):
                    st.session_state.exam_completed = True
                    st.rerun()

                # Legend
                st.html("""
                <div style="font-size: 12px; color: var(--muted); margin-top: 8px;">
                    <span style="display:inline-block; width:12px; height:12px; background:#059669; border-radius:2px;"></span>
                    Answered<br>
                    <span style="display:inline-block; width:12px; height:12px; background:#f59e0b; border-radius:2px;"></span>
                    Flagged<br>
                    <span style="display:inline-block; width:12px; height:12px; background:#e6e1d8; border-radius:2px;"></span>
                    Unanswered
                </div>
                """)

        # ── Exam Results ───────────────────────────────────────────────
        else:
            st.markdown(f"<h2 style='color: {BRAND_COLORS['dark_teal']}; text-align: center;'>Exam Results</h2>",
                        unsafe_allow_html=True)

            correct_count = 0
            domain_results = {d: {"correct": 0, "total": 0} for d in DOMAINS}

            for idx, q in enumerate(exam_questions):
                user_ans = st.session_state.exam_responses.get(idx)
                domain = q["domain"]
                domain_results[domain]["total"] += 1
                is_correct = _answer_matches(user_ans, q)

                if is_correct:
                    correct_count += 1
                    domain_results[domain]["correct"] += 1

                from database import save_response
                save_response(
                    question_data=q,
                    selected_answer=user_ans or "Not answered",
                    is_correct=is_correct,
                    marks_earned=SCORE_CORRECT if is_correct else SCORE_INCORRECT,
                    domain=domain,
                    question_number=idx + 1,
                    difficulty=QUIZ_MODE_TEST,
                )

            accuracy = (correct_count / len(exam_questions)) * 100

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total Score", f"{correct_count}/{len(exam_questions)}", f"{accuracy:.1f}%")
            with col2:
                st.metric("Correct Answers", correct_count)
            with col3:
                st.metric("Accuracy", f"{accuracy:.1f}%")

            st.markdown("---")
            st.markdown(f"<h3 style='color: {BRAND_COLORS['dark_teal']};'>Domain Breakdown</h3>",
                        unsafe_allow_html=True)

            for d in DOMAINS:
                correct = domain_results[d]["correct"]
                total = domain_results[d]["total"]
                acc = (correct / total * 100) if total > 0 else 0

                st.markdown(f"""
                <div style="background: {BRAND_COLORS['gray2']}; border-left: 4px solid {BRAND_COLORS['dark_teal']};
                            padding: 12px 16px; margin-bottom: 10px; border-radius: 4px;">
                    <div style="display: flex; justify-content: space-between;">
                        <span style="color: {BRAND_COLORS['dark']}; font-weight: 600;">{DOMAIN_NAMES.get(d, d)}</span>
                        <span style="color: {BRAND_COLORS['dark_teal']}; font-weight: 700;">{correct}/{total} ({acc:.1f}%)</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)

            st.markdown("---")
            st.markdown(f"<h3 style='color: {BRAND_COLORS['dark_teal']};'>Detailed Review</h3>",
                        unsafe_allow_html=True)

            with st.expander("View All Answers", expanded=False):
                for idx, q in enumerate(exam_questions):
                    user_ans = st.session_state.exam_responses.get(idx)
                    is_correct = _answer_matches(user_ans, q)
                    domain = q["domain"]
                    d_color = DOMAIN_COLORS.get(domain, BRAND_COLORS["dark_teal"])

                    if q.get("is_multi"):
                        correct_shown = q.get("correct_answer_display") or ", ".join(q.get("correct_letters", []))
                        your_shown = _display_answer(q, user_ans)
                    else:
                        correct_shown = q.get("correct_answer", "")
                        your_shown = user_ans if user_ans else "Not answered"

                    st.markdown(f"""
                    <div style="background: {BRAND_COLORS['gray2']}; border-left: 5px solid {d_color};
                                padding: 14px; margin-bottom: 14px; border-radius: 4px;">
                        <div style="font-weight: 600; color: {BRAND_COLORS['dark']}; margin-bottom: 8px;">
                            Q{idx + 1}. {q['question']}
                        </div>
                        <div style="font-size: 13px; color: {BRAND_COLORS['dark']}; margin-bottom: 6px;">
                            <strong>Your Answer:</strong> {your_shown}
                            <span style="color: {'#4CAF50' if is_correct else BRAND_COLORS['alert']}; font-weight: 700; margin-left: 8px;">
                                {'Correct' if is_correct else 'Wrong'}
                            </span>
                        </div>
                        <div style="font-size: 13px; color: {BRAND_COLORS['dark']}; margin-bottom: 6px;">
                            <strong>Correct Answer:</strong> {correct_shown}
                        </div>
                        <div style="font-size: 12px; color: var(--muted); margin-top: 8px; padding: 8px; background: var(--surface); border-radius: 3px;">
                            <strong>Explanation:</strong> {q.get('explanation', 'No explanation available')}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

            st.markdown("---")
            if st.button("Back to Menu", use_container_width=True):
                st.session_state.exam_mode = False
                st.session_state.exam_questions = []
                st.session_state.exam_responses = {}
                st.session_state.exam_flagged = {}
                st.session_state.exam_current_index = 0
                st.session_state.exam_completed = False
                st.session_state.exam_start_time = None
                st.session_state.exam_q_deadline = None
                st.session_state.exam_q_deadline_idx = -1
                st.session_state.exam_q_alerted = False
                st.session_state.exam_timeout_popup = False
                st.session_state.quiz_mode = None
                st.session_state.expertise_topic = None
                st.session_state.expertise_followups = 0
                st.rerun()

        st.stop()

    # ── Regular Quiz Flow ──────────────────────────────────────────────
    col_main = st.columns(1)[0]

    with col_main:
        if not st.session_state.current_question and st.session_state.quiz_mode:
            with st.spinner("Loading your question..."):
                get_next_question()
            if not st.session_state.current_question:
                st.error("Unable to load question. Click button below to retry.")
                if st.button("Retry Loading", use_container_width=True):
                    st.rerun()
            else:
                st.rerun()

    # Display current question
    if st.session_state.current_question:
        show_quiz_timeout_popup()
        question_data = st.session_state.current_question
        domain = st.session_state.current_domain or "D1"

        render_question_card(question_data, domain, st.session_state.quiz_count, "")

        # ── Per-question countdown timer (Practice / Expertise) ──
        if not st.session_state.feedback:
            qid = question_data.get("id")
            if (st.session_state.quiz_q_deadline is None
                    or st.session_state.quiz_q_deadline_qid != qid):
                st.session_state.quiz_q_deadline = datetime.now().timestamp() + EXAM_QUESTION_TIME_SECONDS
                st.session_state.quiz_q_deadline_qid = qid
                st.session_state.quiz_q_alerted = False
            quiz_question_timer_fragment()

        st.markdown(f"<h3 style='color: {BRAND_COLORS['dark']}; margin-top: 28px; margin-bottom: 18px;'>Choose an option:</h3>",
                    unsafe_allow_html=True)

        options = question_data.get("options", [])
        if not options:
            st.error("Error: No options available for this question")
        else:
            is_multi = question_data.get("is_multi", False)
            new_sel = render_option_buttons(
                options, st.session_state.selected_answer,
                key_prefix="quiz_opt", multi=is_multi,
            )
            if new_sel is not None:
                st.session_state.selected_answer = new_sel
                st.rerun()

        st.markdown("---")

        # Reasoning + Submit
        if st.session_state.selected_answer and not st.session_state.feedback:
            st.write("### Why did you select this option?")
            user_reasoning = st.text_area(
                "Explain your reasoning (optional):",
                value=st.session_state.user_reasoning,
                placeholder="I selected this because...",
                key="reasoning_input",
            )

            col1, col2 = st.columns(2)
            with col1:
                if st.button("Submit Answer", use_container_width=True, key="submit_btn"):
                    with st.spinner("Generating detailed explanation..."):
                        submit_answer(st.session_state.selected_answer, user_reasoning)
                    st.rerun()
            with col2:
                if st.button("Clear Selection", use_container_width=True, key="clear_btn"):
                    st.session_state.selected_answer = None
                    st.session_state.user_reasoning = ""
                    st.rerun()

            st.markdown("---")

        # Feedback display
        if st.session_state.feedback:
            last_sub = st.session_state.get("last_submission") or {}
            render_feedback_panel(
                question_data,
                selected_answer=last_sub.get("selected"),
                is_correct=bool(last_sub.get("is_correct")),
                marks=int(last_sub.get("marks") or 0),
            )

            # Full AI-generated detailed explanation (structured teaching fields)
            ai_explanation = st.session_state.get("ai_explanation") or ""
            if ai_explanation:
                with st.expander("Detailed Explanation", expanded=True):
                    st.markdown(ai_explanation)
            elif question_data.get("explanation"):
                with st.expander("Explanation", expanded=False):
                    st.markdown(question_data["explanation"])

            # ── Question Feedback (Good/Bad) ───────────────────────────
            fb_col1, fb_col2, fb_col3 = st.columns([1, 1, 2])
            with fb_col1:
                if st.button("Good Question", key="feedback_good"):
                    q_id = question_data.get("id")
                    if q_id:
                        save_question_feedback(q_id, 1)
                    st.toast("Thanks for your feedback!")
            with fb_col2:
                if st.button("Bad Question", key="feedback_bad"):
                    q_id = question_data.get("id")
                    if q_id:
                        save_question_feedback(q_id, -1)
                    st.toast("Thanks for your feedback!")

            st.markdown("---")

            if st.button("Next Question", use_container_width=True):
                st.session_state.current_question = None
                st.session_state.selected_answer = None
                st.session_state.feedback = None
                st.session_state.user_reasoning = ""
                get_next_question()
                st.rerun()


# ═══════════════════════════════════════════════════════════════════════════
# RAPIDFIRE TAB
# ═══════════════════════════════════════════════════════════════════════════
with tab_rapid:
    render_rapidfire_tab()


# ═══════════════════════════════════════════════════════════════════════════
# HISTORY TAB
# ═══════════════════════════════════════════════════════════════════════════
with tab2:
    st.subheader("Question & Answer History")

    all_responses = get_all_responses()

    if all_responses:
        st.metric("Total Responses", len(all_responses))

        col1, col2, col3 = st.columns(3)
        with col1:
            filter_domain = st.selectbox("Filter by Domain:", ["All"] + DOMAINS, key="filter_domain")
        with col2:
            filter_correct = st.selectbox("Filter by Result:", ["All", "Correct", "Wrong"], key="filter_correct")

        filtered = all_responses
        if filter_domain != "All":
            filtered = [r for r in filtered if r["domain"] == filter_domain]
        if filter_correct == "Correct":
            filtered = [r for r in filtered if r["is_correct"] == 1]
        elif filter_correct == "Wrong":
            filtered = [r for r in filtered if r["is_correct"] == 0]

        st.markdown("---")
        st.subheader(f"Showing {len(filtered)} responses")

        # CSV Export
        csv_data = export_responses_csv()
        if csv_data:
            st.download_button(
                label="Download CSV",
                data=csv_data,
                file_name="quiz_responses.csv",
                mime="text/csv",
            )

        for idx, resp in enumerate(filtered):
            options = json.loads(resp["options"]) if resp.get("options") else []
            why_others = json.loads(resp["why_others_wrong"]) if resp.get("why_others_wrong") else {}

            with st.container(border=True):
                c1, c2, c3 = st.columns([2, 1, 1])
                with c1:
                    st.markdown(f"**Q{resp['question_number']} | {resp['domain']}** - {resp['timestamp'][:10]}")
                with c2:
                    if resp["is_correct"]:
                        st.success("Correct")
                    else:
                        st.error("Wrong")
                with c3:
                    st.caption(resp["timestamp"])

                st.markdown(f"**Question:** {resp['question']}")

                st.markdown("**Options:**")
                labels = ["A", "B", "C", "D"]
                for oi, opt in enumerate(options):
                    label = labels[oi] if oi < len(labels) else str(oi + 1)
                    st.caption(f"{label}. {opt}")

                st.markdown("---")

                c_left, c_right = st.columns(2)
                with c_left:
                    if resp["is_correct"]:
                        st.success(f"Your Answer: {resp['selected_answer']}")
                    else:
                        st.error(f"Your Answer: {resp['selected_answer']}")
                with c_right:
                    st.info(f"Correct Answer: {resp['correct_answer']}")

                st.markdown("---")
                st.markdown(f"**Explanation:** {resp.get('explanation', '')}")

                if not resp["is_correct"] and why_others:
                    st.markdown("**Why other options are wrong:**")
                    for opt, reason in why_others.items():
                        if opt != resp["selected_answer"]:
                            st.caption(f"{opt}: {reason}")

                st.markdown("")
    else:
        st.info("No quiz responses yet. Start taking the quiz!")


# ═══════════════════════════════════════════════════════════════════════════
# SKILL ANALYSIS TAB
# ═══════════════════════════════════════════════════════════════════════════
with tab3:
    st.subheader("Skill Analysis & Recommendations")

    analysis = get_skill_analysis()

    if analysis is None:
        remaining = SKILL_ANALYSIS_MIN_QUESTIONS - (st.session_state.quiz_count % SKILL_ANALYSIS_MIN_QUESTIONS or SKILL_ANALYSIS_MIN_QUESTIONS)
        st.info(f"Complete {remaining} more questions to see your skill analysis!")
    else:
        st.success(f"Here is your skill analysis from the last {analysis['overall_total']} questions:")

        st.markdown("### Overall Performance")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Correct", f"{analysis['overall_correct']}/{analysis['overall_total']}")
        with col2:
            st.metric("Accuracy", f"{analysis['overall_accuracy']:.1f}%")
        with col3:
            session_marks = sum(
                SCORE_CORRECT if r["is_correct"] else SCORE_INCORRECT
                for r in get_all_responses()[:SKILL_ANALYSIS_MIN_QUESTIONS]
            )
            st.metric("Total Marks", session_marks)

        st.markdown("---")
        st.markdown("### Domain Performance Summary")

        for d in DOMAINS:
            da = analysis["domain_analysis"][d]
            if da["total"] > 0:
                acc = (da["correct"] / da["total"]) * 100
                status = "Good" if acc >= 75 else "Review" if acc >= 50 else "Weak"
                c1, c2, c3 = st.columns([2, 1, 1])
                with c1:
                    st.caption(f"**{d}** - {acc:.0f}%")
                with c2:
                    st.caption(f"{da['correct']}/{da['total']}")
                with c3:
                    st.caption(status)

        st.markdown("---")
        st.markdown("### Knowledge Gap Analysis - All 5 Domains")

        # Improvement map with domain-specific study tips
        improvement_map = {
            "D1": {
                "title": "Agentic Architecture & Orchestration",
                "tips": [
                    ("Agentic loop termination", "Check stop_reason field, not content type. Agent can return text AND tool_use together."),
                    ("Multi-agent coordination", "Hub-and-spoke model. Subagents don't inherit coordinator history. Pass everything explicitly."),
                    ("Tool call interception", "Financial/security = programmatic hooks. Style/formatting = prompt is fine."),
                    ("Session management", "--resume for continuing sessions. fork_session for divergent approaches."),
                ],
            },
            "D2": {
                "title": "Tool Design & MCP Integration",
                "tips": [
                    ("Tool descriptions", "Descriptions ARE the routing mechanism. Include use/don't-use boundaries."),
                    ("Error handling", "4 categories: transient, validation, business, permission. Use isRetryable flag."),
                    ("Tool distribution", "4-5 tools per agent max. tool_choice 'any' != 'auto'."),
                    ("MCP configuration", ".mcp.json = project (shared). ~/.claude.json = user (personal)."),
                ],
            },
            "D3": {
                "title": "Claude Code Configuration & Workflows",
                "tips": [
                    ("CLAUDE.md hierarchy", "User-level personal, project-level shared. /memory for debugging."),
                    ("Path-specific rules", "Glob patterns in .claude/rules/ activate on matching files across codebase."),
                    ("CI/CD integration", "-p flag for non-interactive mode. --output-format json for machine parsing."),
                    ("Plan mode", "Use for 45+ file changes. Direct execution for scoped fixes."),
                ],
            },
            "D4": {
                "title": "Prompt Engineering & Structured Output",
                "tips": [
                    ("Explicit criteria", "Vague criteria = high false positive rate. Use code examples."),
                    ("Few-shot prompting", "2-4 examples with reasoning. Include what NOT to extract."),
                    ("Structured output", "tool_use eliminates syntax errors. Prompt-based JSON can fail."),
                    ("Batch API", "50% cheaper, no multi-turn tool calling. Keep blocking workflows synchronous."),
                ],
            },
            "D5": {
                "title": "Context Management & Reliability",
                "tips": [
                    ("Context preservation", "Case facts block must stay verbatim. Never summarize specific values."),
                    ("Lost-in-middle effect", "Key summaries at START. Use scratchpad files for discoveries."),
                    ("Error propagation", "Structured error context. Never silently suppress errors."),
                    ("Information provenance", "Claim + source URL + document name + excerpt + date."),
                ],
            },
        }

        for d in DOMAINS:
            da = analysis["domain_analysis"][d]
            info = improvement_map.get(d, {})
            title = info.get("title", DOMAIN_NAMES.get(d, d))
            total = da["total"]
            correct = da["correct"]
            acc = (correct / total * 100) if total > 0 else 0
            status = "Mastered" if acc >= 75 else "Review" if acc >= 50 else "Weak"

            with st.container(border=True):
                st.markdown(f"### {d}: {title}")
                c1, c2 = st.columns([2, 1])
                with c1:
                    st.caption(f"Performance: {correct}/{total} questions ({acc:.0f}%)")
                with c2:
                    st.caption(status)
                st.divider()

                for tip_title, tip_desc in info.get("tips", []):
                    st.markdown(f"**{tip_title}**")
                    st.caption(f"  {tip_desc}")
                    st.markdown("")


# ═══════════════════════════════════════════════════════════════════════════
# SCORES TAB
# ═══════════════════════════════════════════════════════════════════════════
with tab4:
    st.subheader("Overall Performance Dashboard")

    overall = calculate_overall_stats()
    if overall["total_questions"] > 0:
        accuracy = (overall["correct_count"] / overall["total_questions"]) * 100

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Marks", overall["total_marks"], border=True)
        with col2:
            st.metric("Questions", overall["total_questions"], border=True)
        with col3:
            st.metric("Correct", overall["correct_count"], border=True)
        with col4:
            st.metric("Accuracy", f"{accuracy:.1f}%", border=True)

        st.markdown("---")
        st.subheader("Domain Performance")

        from database import get_cumulative_stats
        domain_data = get_cumulative_stats()

        for row in domain_data:
            domain = row["domain"]
            marks = row["total_marks"]
            total = row["total_questions"]
            correct = row["correct_count"]
            acc = (correct / total * 100) if total > 0 else 0
            full_name = DOMAIN_NAMES.get(domain, domain)

            c1, c2, c3, c4, c5 = st.columns([2, 1, 1, 1, 1])
            with c1:
                st.caption(f"**{domain}: {full_name}**")
            with c2:
                st.caption(f"{marks} marks")
            with c3:
                st.caption(f"{total} Q")
            with c4:
                st.caption(f"{correct}/{total}")
            with c5:
                st.caption(f"{acc:.0f}%")

        # Export buttons
        st.markdown("---")
        st.subheader("Export Data")
        csv_data = export_responses_csv()
        if csv_data:
            st.download_button(
                label="Download All Responses (CSV)",
                data=csv_data,
                file_name="quiz_responses_all.csv",
                mime="text/csv",
            )
    else:
        st.info("No scores yet. Start taking the quiz!")


# ═══════════════════════════════════════════════════════════════════════════
# SIDEBAR SETTINGS
# ═══════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown("---")

    # API status
    render_api_status()

    with st.expander("Settings"):
        if st.button("Reload Fresh Questions", use_container_width=True):
            # Refresh the in-session queue from the local DB
            st.session_state.question_queue = []
            st.session_state.current_question = None
            st.success("Question queue refreshed from local database.")
            st.rerun()

        if st.button("Recycle Used Questions", use_container_width=True):
            from database import reset_used_flags
            reset_used_flags()
            st.success("All used questions recycled to unused!")
            st.rerun()

        st.markdown("---")

        if st.button("Clear All Data", use_container_width=True):
            st.session_state.confirm_delete = True

        if st.session_state.confirm_delete:
            c1, c2 = st.columns(2)
            with c1:
                if st.button("Confirm Delete", use_container_width=True, type="primary"):
                    clear_all_data()
                    st.session_state.quiz_count = 0
                    st.session_state.domain_scores = {d: {"marks": 0, "total": 0} for d in DOMAINS}
                    st.session_state.current_question = None
                    st.session_state.selected_answer = None
                    st.session_state.feedback = None
                    st.session_state.confirm_delete = False
                    st.session_state.question_queue = []
                    st.rerun()
            with c2:
                if st.button("Cancel", use_container_width=True):
                    st.session_state.confirm_delete = False
                    st.rerun()
