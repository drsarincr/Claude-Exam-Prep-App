"""Reusable UI components for the quiz app."""

import re

import streamlit as st
from constants import BRAND_COLORS, DOMAIN_NAMES, DOMAIN_COLORS, DOMAIN_SHORT_NAMES


def extract_scenario(question_text: str) -> tuple[str, str]:
    """Split a '[Scenario: ...]' prefix off the question text.

    Returns (question_text, scenario_text) where scenario_text may be empty.
    Works with the pattern '... [Scenario: X] ...' located at the start.
    """
    if not question_text:
        return question_text or "", ""
    m = re.match(r"^\s*\[Scenario:\s*(.*?)\]\s*(.*)$", question_text, re.DOTALL)
    if m:
        return m.group(2), m.group(1).strip()
    return question_text, ""


def render_header():
    """Render the app header with logo and title."""
    import os
    col_logo, col_title = st.columns([0.2, 0.8])
    with col_logo:
        # Try to find logo relative to script directory
        script_dir = os.path.dirname(os.path.abspath(__file__))
        logo_candidates = [
            os.path.join(script_dir, "shared", "brand", "Logo_Perficient_Full-Color.png"),
            os.path.join(script_dir, "Logo_Perficient_Full-Color.png"),
        ]
        logo_found = False
        for logo_path in logo_candidates:
            if os.path.exists(logo_path):
                st.image(logo_path, width=100)
                logo_found = True
                break
        if not logo_found:
            st.html(f"""
            <style>
                .claude-logo {{
                    display: inline-flex;
                    align-items: center;
                    justify-content: center;
                    width: 64px;
                    height: 64px;
                    border-radius: 18px;
                    background: var(--grad-accent, #ffffff);
                    box-shadow: 0 6px 16px rgba(184, 95, 67, 0.35), inset 0 1px 0 rgba(255,255,255,0.5);
                }}
                .claude-logo span {{
                    font-family: 'Fira Code', Consolas, monospace;
                    font-size: 34px;
                    font-weight: 700;
                    line-height: 1;
                    background: linear-gradient(135deg, #191816 15%, #d97757 55%, #ffffff 100%);
                    -webkit-background-clip: text;
                    background-clip: text;
                    -webkit-text-fill-color: transparent;
                }}
            </style>
            <div class="claude-logo"><span>&#9650;</span></div>
            """)

    with col_title:
        st.html(f"""
        <style>
            @keyframes textShine {{
                0% {{ background-position: 0%; }}
                100% {{ background-position: 200%; }}
            }}
            .app-title-1 {{
                font-family: 'Fira Code', Consolas, monospace;
                font-size: clamp(22px, 2.4vw, 30px);
                font-weight: 700;
                letter-spacing: -0.03em;
                line-height: 1.12;
                background: linear-gradient(to right, #191816 20%, #d97757 40%, #b85f43 60%, #191816 80%);
                background-size: 200%;
                -webkit-background-clip: text;
                background-clip: text;
                -webkit-text-fill-color: transparent;
                animation: textShine 6s linear infinite;
                display: inline-block;
            }}
            .app-title-2 {{
                color: var(--muted);
                font-size: 14px;
                font-weight: 600;
                letter-spacing: 0.03em;
                margin-top: 2px;
            }}
            .app-sub {{
                margin: 12px 0 0 0;
                color: var(--accent-primary);
                font-family: 'Fira Code', Consolas, monospace;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 1.2px;
                text-transform: uppercase;
            }}
        </style>
        <div style="padding: 24px 4px 16px 4px;">
            <div style="display: flex; align-items: center; gap: 14px;">
                <div style="width: 5px; height: 44px; border-radius: 6px;
                            background: var(--grad-accent);"></div>
                <div>
                    <div class="app-title-1">Claude Certification</div>
                    <div class="app-title-2">Intelligent Learning Assist</div>
                </div>
            </div>
            <p class="app-sub">Powered by Perficient AI Academy</p>
        </div>
        """)


def render_brand_css():
    """Inject the ai-certification clay design system (Fira Sans + Fira Code, cream canvas)."""
    st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;500;600;700&family=Fira+Sans:wght@300;400;500;600;700;800&display=swap');

    html {{
        zoom: 100%;
        color-scheme: light;
    }}

    /* ---------- Design tokens (clay theme) ---------- */
    :root {{
        --font: 'Fira Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
        --font-mono: 'Fira Code', Consolas, monospace;
        --brand-teal: {BRAND_COLORS['sky_blue']};       /* clay primary */
        --brand-navy: {BRAND_COLORS['navy']};           /* deep clay */
        --brand-sky: {BRAND_COLORS['sky_blue']};
        --brand-mint: {BRAND_COLORS['mint_teal']};      /* success */
        --brand-alert: {BRAND_COLORS['alert']};
        --accent-primary: {BRAND_COLORS['sky_blue']};
        --accent-secondary: {BRAND_COLORS['dark_teal']};
        --accent-light: {BRAND_COLORS['gray2']};
        --bg: #faf9f6;                                  /* bg-primary cream */
        --bg-secondary: #f4f1ea;
        --surface: #FFFFFF;                             /* bg-elevated */
        --surface-2: #faf1ed;                           /* accent-light */
        --border: #e6e1d8;                              /* border-color */
        --text: #191816;                                /* text-primary */
        --muted: #5c574f;                               /* text-secondary */
        --text-muted: #9e978e;
        --success: #059669;
        --success-light: #ecfdf5;
        --danger: #dc2626;
        --danger-light: #fef2f2;
        --ring: rgba(184, 95, 67, 0.25);
        --shadow-sm: 0 2px 4px rgba(217, 119, 87, 0.05);
        --shadow-md: 0 12px 24px -4px rgba(217, 119, 87, 0.10), 0 4px 12px -2px rgba(0, 0, 0, 0.04);
        --shadow-lg: 0 24px 38px -8px rgba(217, 119, 87, 0.14), 0 12px 20px -6px rgba(0, 0, 0, 0.05);
        --grad-brand: linear-gradient(135deg, #d97757 0%, #b85f43 100%);
        --grad-accent: linear-gradient(135deg, var(--accent-primary) 0%, var(--accent-secondary) 100%);
        --radius-sm: 6px;
        --radius-md: 10px;
        --radius-lg: 16px;
        --radius-xl: 24px;
        --lvl-grad-start: #ffffff;
        --lvl-grad-end: #faf1ed;
    }}

    /* ---------- Base ---------- */
    html, body, [class*="css"] {{ font-family: var(--font) !important; }}
    .stApp {{ background: var(--bg); }}
    .block-container {{ padding-top: 2rem; padding-bottom: 4rem; max-width: 1240px; }}
    .main h1, .main h2, .main h3, .main h4, .main h5, .main h6 {{
        font-family: var(--font-mono) !important;
        color: var(--text) !important;
        border-bottom: none;
        letter-spacing: -0.02em;
    }}
    p, li {{ color: var(--text); line-height: 1.6; }}
    [data-testid="stCaptionContainer"] {{ color: var(--muted); font-size: 0.82rem; }}
    [data-testid="stMarkdownContainer"] hr {{ border: none; border-top: 1px solid var(--border); margin: 18px 0; }}

    /* ---------- Buttons (clay 3D) ---------- */
    [data-testid="stButton"] button,
    [data-testid="stFormSubmitButton"] button {{
        font-family: var(--font-mono);
        color: #FFFFFF !important;
        background: var(--grad-accent);
        border: 2px solid var(--accent-secondary);
        border-bottom-width: 5px;
        box-shadow: 0 4px 0 var(--accent-secondary);
        border-radius: var(--radius-md);
        font-weight: 600;
        letter-spacing: 0.02em;
        padding: 0.6rem 1.2rem;
        transition: transform 0.15s cubic-bezier(0.175, 0.885, 0.32, 1.275), box-shadow 0.15s ease, filter 0.2s ease;
    }}
    [data-testid="stButton"] button:hover,
    [data-testid="stFormSubmitButton"] button:hover {{
        filter: brightness(1.06);
        transform: translateY(-2px);
        box-shadow: 0 6px 0 var(--accent-secondary);
    }}
    [data-testid="stButton"] button:active,
    [data-testid="stFormSubmitButton"] button:active {{
        transform: translateY(4px);
        box-shadow: 0 0 0 var(--accent-secondary);
        border-bottom-width: 1px;
    }}
    [data-testid="stButton"] button:focus-visible {{ outline: 2px solid var(--accent-primary); outline-offset: 2px; }}
    [data-testid="stButton"] button[kind="primary"] {{ background: var(--grad-accent); border-color: var(--accent-secondary); }}
    [data-testid="stButton"] button[kind="secondary"] {{
        background: var(--surface);
        border: 2px solid var(--border);
        border-bottom-width: 4px;
        box-shadow: 0 3px 0 var(--border);
        color: var(--text) !important;
    }}
    [data-testid="stButton"] button[kind="secondary"]:hover {{
        border-color: var(--accent-primary);
        color: var(--accent-primary) !important;
        background: var(--accent-light);
        box-shadow: 0 5px 0 var(--accent-primary);
        transform: translateY(-2px);
    }}
    [data-testid="stButton"] button[kind="secondary"]:active {{
        transform: translateY(3px);
        box-shadow: 0 0 0 var(--border);
        border-bottom-width: 2px;
    }}
    [data-testid="stButton"] button[kind="tertiary"] {{
        background: transparent;
        border: 2px solid var(--border);
        border-bottom-width: 4px;
        box-shadow: 0 3px 0 var(--border);
        color: var(--text) !important;
    }}
    [data-testid="stButton"] button[kind="tertiary"]:hover {{
        border-color: var(--accent-primary);
        color: var(--accent-primary) !important;
        transform: translateY(-2px);
    }}
    [data-testid="stButton"] button *,
    [data-testid="stFormSubmitButton"] button * {{
        color: #FFFFFF !important;
    }}
    [data-testid="stButton"] button[kind="secondary"] *,
    [data-testid="stFormSubmitButton"] button[kind="secondary"] *,
    [data-testid="stButton"] button[kind="tertiary"] *,
    [data-testid="stFormSubmitButton"] button[kind="tertiary"] * {{
        color: var(--text) !important;
    }}
    [data-testid="stButton"] button[kind="secondary"]:hover *,
    [data-testid="stButton"] button[kind="secondary"]:active *,
    [data-testid="stButton"] button[kind="tertiary"]:hover *,
    [data-testid="stButton"] button[kind="tertiary"]:active * {{
        color: var(--accent-primary) !important;
    }}

    /* ---------- Tabs ---------- */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 24px;
        background: transparent;
        border-bottom: 1px solid var(--border);
    }}
    .stTabs [data-baseweb="tab"] {{
        color: var(--muted);
        font-weight: 600;
        font-size: 0.95rem;
        border-radius: 0;
        padding: 8px 4px;
        transition: color 0.2s ease;
    }}
    .stTabs [data-baseweb="tab"]:hover {{ color: var(--accent-primary); background: transparent; }}
    .stTabs [aria-selected="true"] {{
        color: var(--accent-primary) !important;
        background: transparent !important;
        border-bottom: 2px solid var(--accent-primary) !important;
    }}

    /* ---------- Metrics (white clay cards) ---------- */
    [data-testid="stMetric"] {{
        background: var(--surface);
        border: 1px solid var(--border);
        border-bottom-width: 4px;
        border-radius: var(--radius-lg);
        padding: 18px 22px;
        box-shadow: var(--shadow-sm);
        transition: transform 0.2s ease, box-shadow 0.25s ease, border-color 0.2s ease;
    }}
    [data-testid="stMetric"]:hover {{ transform: translateY(-3px); box-shadow: var(--shadow-md); border-color: var(--accent-primary); }}
    [data-testid="stMetric"] .stMetricLabel {{ color: var(--muted); font-weight: 600; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.05em; }}
    [data-testid="stMetric"] .stMetricValue {{
        color: var(--accent-primary);
        font-family: var(--font-mono);
        font-weight: 700;
        letter-spacing: -0.01em;
    }}
    [data-testid="stMetric"] .stMetricDelta {{ color: var(--brand-mint); }}

    /* ---------- Sidebar ---------- */
    section[data-testid="stSidebar"] {{
        background: var(--surface);
        border-right: 1px solid var(--border);
        width: 24rem !important;
        min-width: 24rem !important;
        max-width: 24rem !important;
        flex-basis: 24rem !important;
    }}
    section[data-testid="stSidebar"] hr {{ border-color: var(--border) !important; }}

    /* ---------- Landing level cards (clay cards) ---------- */

    /* ---------- Landing level cards (clay cards) ---------- */
    .lvl-card {{
        position: relative;
        overflow: hidden;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: flex-start;
        min-height: 150px;
        padding: 24px 22px;
        border-radius: var(--radius-lg);
        text-align: left;
        background: var(--surface);
        border: 2px solid var(--border);
        border-bottom-width: 6px;
        border-left: 5px solid var(--acc);
        box-shadow: var(--shadow-sm);
        transition: transform 0.15s cubic-bezier(0.2, 0.8, 0.2, 1), box-shadow 0.25s ease, border-color 0.2s ease;
    }}
    .lvl-card::before {{
        content: "";
        background: var(--grad-accent);
        opacity: 0;
        width: 100%;
        height: 4px;
        transition: opacity 0.3s;
        position: absolute;
        top: 0;
        left: 0;
    }}
    .lvl-card::after {{
        content: "";
        position: absolute;
        top: -40%;
        right: -20%;
        width: 120px;
        height: 120px;
        border-radius: 50%;
        background: radial-gradient(circle at center, var(--acc-glow), transparent 70%);
        opacity: 0.4;
        pointer-events: none;
    }}
    .lvl-card:hover {{
        transform: translateY(-4px);
        box-shadow: var(--shadow-lg);
        border-color: var(--accent-primary);
    }}
    .lvl-card:hover::before {{ opacity: 1; }}
    [data-testid="stButton"] button.lvl-start {{
        background: var(--grad-accent);
        color: #FFFFFF;
        border: 2px solid var(--accent-secondary);
        border-bottom-width: 5px;
        box-shadow: 0 4px 0 var(--accent-secondary);
    }}
    [data-testid="stButton"] button.lvl-start:hover {{
        filter: brightness(1.08);
        box-shadow: 0 7px 0 var(--accent-secondary);
    }}
    [data-testid="stButton"] button.lvl-start:active {{
        transform: translateY(4px);
        box-shadow: 0 0 0 var(--accent-secondary);
        border-bottom-width: 1px;
    }}

    /* ---------- Equal-height mode columns (Practice / Expertise / Test) ---------- */
    [data-testid="stHorizontalBlock"] > [data-testid="column"]:has(.lvl-card) {{
        display: flex;
        flex-direction: column;
    }}
    [data-testid="stHorizontalBlock"] > [data-testid="column"]:has(.lvl-card) > [data-testid="stVerticalBlock"] {{
        flex: 1 1 auto;
        display: flex;
        flex-direction: column;
    }}
    [data-testid="stHorizontalBlock"] > [data-testid="column"]:has(.lvl-card) [data-testid="stMarkdown"] {{
        flex: 1 1 auto;
        display: flex;
        flex-direction: column;
    }}
    [data-testid="stHorizontalBlock"] > [data-testid="column"]:has(.lvl-card) [data-testid="stMarkdownContainer"] > div {{
        flex: 1 1 auto;
        display: flex;
        flex-direction: column;
        margin-bottom: 18px;
    }}
    [data-testid="stHorizontalBlock"] > [data-testid="column"]:has(.lvl-card) .lvl-card {{
        flex: 1 1 auto;
        min-height: 170px;
        box-sizing: border-box;
    }}
    [data-testid="stHorizontalBlock"] > [data-testid="column"]:has(.lvl-card) [data-testid="stButton"] {{
        margin-top: auto;
    }}
    [data-testid="stHorizontalBlock"] > [data-testid="column"]:has(.lvl-card) [data-testid="stButton"] button {{
        min-height: 44px;
        display: flex;
        align-items: center;
        justify-content: center;
    }}

    /* ---------- Question card ---------- */
    .qx-card {{
        background: var(--surface);
        border: 2px solid var(--border);
        border-bottom-width: 5px;
        border-radius: var(--radius-lg);
        box-shadow: var(--shadow-sm);
        overflow: hidden;
        margin-bottom: 24px;
        transition: box-shadow 0.25s ease, transform 0.2s ease;
    }}
    .qx-card:hover {{ box-shadow: var(--shadow-md); transform: translateY(-2px); }}
    .qx-top {{
        height: 6px;
        background: var(--grad-accent);
    }}

    /* ---------- Feedback result banner ---------- */
    .res-ok {{
        background: var(--success-light);
        border: 2px solid var(--success);
        border-bottom-width: 4px;
        border-radius: var(--radius-md);
    }}
    .res-bad {{
        background: var(--danger-light);
        border: 2px solid var(--danger);
        border-bottom-width: 4px;
        border-radius: var(--radius-md);
    }}

    /* ---------- Inputs & form widgets ---------- */
    [data-testid="stTextInput"] input,
    [data-testid="stTextArea"] textarea,
    [data-testid="stNumberInput"] input,
    [data-testid="stDateInput"] input {{
        background: var(--surface);
        border: 2px solid var(--border) !important;
        border-radius: var(--radius-sm) !important;
        color: var(--text);
    }}
    [data-testid="stTextInput"] input:focus,
    [data-testid="stTextArea"] textarea:focus {{
        border-color: var(--accent-primary) !important;
        box-shadow: 0 0 0 2px var(--ring) !important;
    }}
    [data-testid="stSelectbox"] [data-baseweb="select"] > div {{
        background: var(--surface);
        border-color: var(--border) !important;
        border-radius: var(--radius-sm);
    }}
    [data-testid="stExpander"] {{
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: var(--radius-md);
        box-shadow: var(--shadow-sm);
    }}
    [data-testid="stExpander"] summary {{ color: var(--text); font-weight: 600; }}
    [data-testid="stDownloadButton"] button {{ font-family: var(--font-mono); }}

    /* ---------- Custom option cards (radio-free, clickable) ---------- */
    /* Each option = a single st.button styled as a large card.
       No absolute positioning / overlays, so page scrolling is unaffected.
       The A/B/C/D chip = the label's first letter (mono badge). */
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_o_"] button,
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_m_"] button,
    div[data-testid="stElementContainer"][class*="st-key-exam_q_"] button {{
        display: block !important;
        width: 100% !important;
        height: auto !important;
        margin: 0 0 10px 0 !important;
        padding: 16px 20px !important;
        background: var(--surface) !important;
        border: 2px solid var(--border) !important;
        border-bottom-width: 5px !important;
        border-radius: var(--radius-md) !important;
        box-shadow: var(--shadow-sm) !important;
        color: var(--text) !important;
        font-family: var(--font) !important;
        font-size: 16.5px !important;
        font-weight: 550 !important;
        line-height: 1.55 !important;
        text-align: left !important;
        text-transform: none !important;
        letter-spacing: 0 !important;
        white-space: normal !important;
        cursor: pointer;
        transition: transform 0.12s cubic-bezier(0.175, 0.885, 0.32, 1.275), border-color 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;
    }}
    /* A/B/C/D letter chip via the label's first letter */
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_o_"] button::first-letter,
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_m_"] button::first-letter,
    div[data-testid="stElementContainer"][class*="st-key-exam_q_"] button::first-letter {{
        font-family: var(--font-mono);
        font-weight: 700;
        font-size: 17px;
        color: var(--accent-secondary);
        margin-right: 16px;
        padding: 11px 8px;
        line-height: 0;
        background: var(--bg-secondary);
        border: 2px solid var(--border);
        border-bottom-width: 4px;
        border-radius: 50%;
    }}
    /* Hover */
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_o_"] button:hover,
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_m_"] button:hover,
    div[data-testid="stElementContainer"][class*="st-key-exam_q_"] button:hover {{
        transform: translateY(-2px);
        border-color: #d97757 !important;
        box-shadow: 0 8px 0 rgba(217, 119, 87, 0.18), var(--shadow-md) !important;
    }}
    /* Press feedback */
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_o_"] button:active,
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_m_"] button:active,
    div[data-testid="stElementContainer"][class*="st-key-exam_q_"] button:active {{
        transform: translateY(3px);
        box-shadow: 0 1px 0 rgba(217, 119, 87, 0.25) !important;
    }}
    /* Selected = type="primary" (clay fill, filled chip) */
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_o_"] button[data-testid="stBaseButton-primary"],
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_m_"] button[data-testid="stBaseButton-primary"],
    div[data-testid="stElementContainer"][class*="st-key-exam_q_"] button[data-testid="stBaseButton-primary"] {{
        background: var(--surface-2) !important;
        border-color: var(--accent-primary) !important;
        box-shadow: 0 6px 0 rgba(217, 119, 87, 0.35) !important;
    }}
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_o_"] button[data-testid="stBaseButton-primary"]::first-letter,
    div[data-testid="stElementContainer"][class*="st-key-quiz_opt_m_"] button[data-testid="stBaseButton-primary"]::first-letter,
    div[data-testid="stElementContainer"][class*="st-key-exam_q_"] button[data-testid="stBaseButton-primary"]::first-letter {{
        background: var(--grad-accent);
        color: #FFFFFF;
        border-color: var(--accent-secondary);
    }}

    /* ---------- Scroll guard: keep the page scrollable ---------- */
    [data-testid="stAppViewContainer"] {{
        overflow-y: auto !important;
        overflow-x: hidden !important;
        height: 100vh !important;
    }}
</style>
""", unsafe_allow_html=True)


def render_dark_mode_css():
    """Dark-mode refinements on top of the adaptive design tokens."""
    st.markdown("""
<style>
    @media (prefers-color-scheme: dark) {
        header[data-testid="stHeader"] { background: rgba(11, 17, 22, 0.85); backdrop-filter: blur(6px); }
    }
</style>
""", unsafe_allow_html=True)


def render_exam_mode_css():
    """Immersive full-screen styling for the duration of a mock exam.

    Hides the surrounding app chrome (tab bar, extra top padding) so the exam
    fills the view like a dedicated Perficient VUE-style exam screen.
    """
    st.html("""
<style>
    .stTabs [data-baseweb="tab-list"],
    .stTabs [data-baseweb="tab-highlight"] { display: none !important; }
    .block-container { padding-top: 0.5rem !important; }
    #MainMenu, footer { display: none !important; }
</style>
""")


def render_question_card(question_data: dict, domain: str, quiz_count: int,
                         weak_indicator: str = ""):
    """Render a styled question card."""
    domain_color = DOMAIN_COLORS.get(domain, BRAND_COLORS["dark_teal"])
    domain_name = DOMAIN_NAMES.get(domain, domain)

    # Split scenario prefix into a separate lower block
    question_text, scenario = extract_scenario(question_data.get("question", ""))

    scenario_block = ""
    if scenario:
        scenario_block = f"""
        <div style="margin-top: 16px; padding-top: 14px; border-top: 1px solid var(--border);
                    font-size: 13px; color: var(--muted); line-height: 1.5;">
            <span style="font-family: var(--font-mono); font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; font-size: 11px;
                         color: var(--accent-primary);">Scenario</span><br>
            {scenario}
        </div>"""

    st.html(f"""
    <style>
        .qx-num {{
            margin: 0; font-family: var(--font-mono); font-size: 12px;
            letter-spacing: 1px; color: var(--muted); text-transform: uppercase;
        }}
        .qx-title {{
            margin: 8px 0 0 0; color: var(--text); font-size: 23px; line-height: 1.45; font-weight: 600;
        }}
        .qx-domain {{
            background: {domain_color}; color: white; padding: 7px 14px; border-radius: 8px;
            font-family: var(--font-mono); font-size: 11px; font-weight: 700; letter-spacing: 0.04em;
            border: 2px solid rgba(0,0,0,0.15); border-bottom-width: 4px;
            box-shadow: 0 3px 0 rgba(0,0,0,0.12);
        }}
    </style>
    <div class="qx-card">
        <div class="qx-top"></div>
        <div style="padding: 24px 28px;">
            <div style="display: flex; justify-content: space-between; align-items: center; gap: 16px;">
                <div>
                    <p class="qx-num">Question {quiz_count}{weak_indicator}</p>
                    <h2 class="qx-title">{question_text}</h2>
                </div>
                <div style="text-align: right; flex-shrink: 0;">
                    <span class="qx-domain">{domain}</span>
                </div>
            </div>
            {scenario_block}
        </div>
    </div>
    """)


def _render_option_card(letter: str, text: str, is_selected: bool, key: str) -> bool:
    """Render one option as a single clickable card button (no st.radio/overlay).
    The card look and the letter chip come from CSS keyed on the button's st-key.
    Returns True if the card was clicked this frame."""
    return st.button(
        f"{letter}  {text}",
        key=key,
        type="primary" if is_selected else "secondary",
        use_container_width=True,
    )


def render_option_buttons(options: list, selected_answer, key_prefix: str = "btn",
                          multi: bool = False):
    """Render option selection as large clickable cards (no st.radio) and return
    the selected value(s) (or None if unchanged).

    - Single-select: returns the plain option text (str) when the user clicks a
      card that differs from the current selection, else None.
    - Multi-select: toggles membership and returns the ordered list of texts
      when the set changes ([] when every option is deselected), else None.
    """
    labels = ["A", "B", "C", "D"]

    if not options:
        return None

    if multi:
        prev = (
            {str(s) for s in selected_answer}
            if isinstance(selected_answer, (list, tuple, set))
            else set()
        )
        picked = set(prev)
        st.caption("Select ALL options that apply.")
        for i, opt in enumerate(options):
            letter = labels[i] if i < len(labels) else str(i + 1)
            clicked = _render_option_card(letter, opt, opt in picked,
                                          key=f"{key_prefix}_m_{i}")
            if clicked:
                if opt in picked:
                    picked.discard(opt)
                else:
                    picked.add(opt)
        ordered = [opt for opt in options if opt in picked]
        if set(ordered) != prev:
            return ordered
        return None

    # Single-select
    for i, opt in enumerate(options):
        letter = labels[i] if i < len(labels) else str(i + 1)
        is_sel = opt == selected_answer
        clicked = _render_option_card(letter, opt, is_sel, key=f"{key_prefix}_o_{i}")
        if clicked and not is_sel:
            return opt
    return None


def render_domain_badge(difficulty: str):
    """Render the current mode badge."""
    badge_map = {
        "practice": ("Practice", "linear-gradient(135deg, #d97757, #b85f43)"),
        "expertise": ("Expertise", "linear-gradient(135deg, #059669, #047857)"),
        "test": ("Take Test", "linear-gradient(135deg, #191816, #b85f43)"),
    }
    text, grad = badge_map.get(difficulty, (difficulty or "", "linear-gradient(135deg, #191816, #b85f43)"))

    st.html(f"""
    <style>
        .mode-badge {{
            display: inline-block;
            font-family: 'Fira Code', Consolas, monospace;
            background: {grad};
            color: white;
            padding: 8px 18px;
            border-radius: 8px;
            border: 2px solid rgba(0,0,0,0.15);
            border-bottom-width: 4px;
            font-weight: 700;
            font-size: 13px;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            box-shadow: 0 4px 0 rgba(0,0,0,0.18);
        }}
    </style>
    <div style="display: flex; gap: 10px; margin-bottom: 20px;">
        <span class="mode-badge">{text}</span>
    </div>
    """)


def _option_why_others(question_data: dict) -> dict:
    """Return {option_text: why_wrong} from option_details (preferred) or why_others_wrong."""
    why = {}
    for detail in question_data.get("option_details", []):
        text = detail.get("text", "")
        if not detail.get("is_correct"):
            why[text] = detail.get("why_wrong") or "This option is not the correct answer."
    why.update(question_data.get("why_others_wrong", {}))
    return why


def render_feedback_panel(question_data: dict, selected_answer=None,
                          is_correct: bool = False, marks: int = 0):
    """Render the post-answer feedback with a clean, readable per-option breakdown.

    Matches the reference-exam look: a clear Correct/Incorrect banner, your
    answer vs the correct answer, and per-option "why this is wrong" rationale.
    """
    options = question_data.get("options", [])
    details = question_data.get("option_details", []) or []
    labels = ["A", "B", "C", "D"]
    domain = question_data.get("domain", "D1")
    domain_name = DOMAIN_NAMES.get(domain, domain)
    success_color = "#059669"
    danger_color = "#dc2626"

    if is_correct:
        banner_style = f"background: var(--success-light); border: 2px solid var(--success); color: {success_color};"
        banner_icon = "✓"
        banner_text = f"Correct — +{marks} marks"
    else:
        banner_style = f"background: var(--danger-light); border: 2px solid var(--danger); color: {danger_color};"
        banner_icon = "✗"
        banner_text = f"Incorrect — {marks} marks"

    # Normalize selected answer to a list of texts for easy membership checks
    sel_texts = [selected_answer] if isinstance(selected_answer, str) else list(selected_answer or [])
    correct_text = question_data.get("correct_answer", "")
    correct_display = question_data.get("correct_answer_display") or ""

    why_others = _option_why_others(question_data)

    # Build one row per option: letter, text, and correct/wrong/your-answer state
    rows = []
    for i, opt in enumerate(options):
        letter = labels[i] if i < len(labels) else str(i + 1)

        # Resolve correctness via the details list (single + multi)
        ok = False
        for d in details:
            if d.get("text") == opt:
                ok = bool(d.get("is_correct"))
                break
        else:
            ok = opt == correct_text or opt in ([correct_text] if isinstance(correct_text, str) else list(correct_text or []))

        was_selected = opt in sel_texts
        why = why_others.get(opt, "")

        if ok:
            badge = f'<span style="color:{success_color}; font-weight:800; font-size:13px;">✓ Correct</span>'
            row_bg = f"background: var(--success-light); border: 1px solid var(--success);"
        elif was_selected:
            badge = f'<span style="color:{danger_color}; font-weight:800; font-size:13px;">✗ Your answer</span>'
            row_bg = f"background: var(--danger-light); border: 1px solid var(--danger);"
        else:
            badge = ""
            row_bg = "background: var(--surface); border: 1px solid var(--border);"

        rationale = ""
        if (ok or was_selected) and why:
            rationale = f"""
            <div style="margin-top:8px; padding-top:8px; border-top:1px dashed rgba(0,0,0,0.08);
                        font-size:13.5px; color:var(--muted); line-height:1.55;">
                {why}
            </div>"""

        rows.append(f"""
        <div style="border-radius:10px; padding:12px 16px; margin-bottom:10px; {row_bg}">
            <div style="display:flex; align-items:flex-start; gap:10px;">
                <span style="font-family: var(--font-mono); font-weight:700; color:var(--accent-primary); font-size:14px; min-width:22px;">{letter}.</span>
                <span style="font-size:14.5px; color:var(--text); line-height:1.5; flex:1;">{opt}</span>
                <span style="white-space:nowrap;">{badge}</span>
            </div>
            {rationale}
        </div>""")

    rows_html = "".join(rows)

    # Correct-answer callout + deep-dive teaching fields
    deep_dive = []
    if question_data.get("why_correct"):
        deep_dive.append(("Why this is correct", question_data["why_correct"]))
    if question_data.get("common_mistake"):
        deep_dive.append(("Common mistake to avoid", question_data["common_mistake"]))
    if question_data.get("key_concept"):
        deep_dive.append(("Key concept", question_data["key_concept"]))
    if question_data.get("real_world_impact"):
        deep_dive.append(("Real-world impact", question_data["real_world_impact"]))

    deep_html = ""
    if deep_dive:
        blocks = "".join(
            f"""
            <div style="margin-bottom:6px;">
                <p style="margin:0 0 3px 0; font-family: var(--font-mono); font-size:11px; font-weight:700; letter-spacing:0.6px;
                           text-transform:uppercase; color:var(--accent-primary);">{title}</p>
                <p style="margin:0; font-size:13.5px; color:var(--muted); line-height:1.55;">{body}</p>
            </div>"""
            for title, body in deep_dive
        )
        deep_html = f"""
        <div style="background:var(--bg-secondary); border:1px solid var(--border); border-radius:12px; padding:16px 18px; margin-top:6px;">
            {blocks}
        </div>"""

    your_answer_display = f"**Your answer:** {selected_answer if selected_answer is not None else '—'}"
    if question_data.get("is_multi"):
        correct_answer_line = f"**Correct answer:** {correct_display or correct_text}"
        your = ", ".join(str(t) for t in (selected_answer or [])) if isinstance(selected_answer, (list, tuple)) else str(selected_answer or "")
        your_answer_display = f"**Your answer:** {your or '—'}"
    else:
        correct_answer_line = f"**Correct answer:** {correct_text or correct_display}"

    st.html(f"""
    <style>
        .fb-banner {{
            display:flex; align-items:center; gap:10px; border-radius:12px;
            padding:14px 18px; margin-bottom:16px; font-weight:800; font-size:16px;
            box-shadow: var(--shadow-sm);
        }}
        .fb-card {{
            background: var(--surface); border:1px solid var(--border);
            border-radius:14px; box-shadow: var(--shadow-sm);
            padding: 20px 22px; margin-bottom: 14px;
        }}
        .fb-sub {{ font-size:12px; font-weight:800; letter-spacing:0.8px;
                     text-transform:uppercase; color:var(--muted); margin:0 0 10px 0; }}
    </style>
    <div style="margin-top:26px;">
        <div class="fb-banner" style="{banner_style}">
            <span style="font-size:20px;">{banner_icon}</span> {banner_text}
            <span style="margin-left:auto; font-weight:600; font-size:13px; opacity:0.75;">{domain_name} · {domain}</span>
        </div>

        <div class="fb-card">
            <p class="fb-sub">Your answer vs. correct answer</p>
            <p style="margin:0 0 6px 0; font-size:14px;">{your_answer_display} &nbsp;·&nbsp; {correct_answer_line}</p>
        </div>

        <div class="fb-card">
            <p class="fb-sub">Option-by-option breakdown</p>
            {rows_html}
        </div>

        <div class="fb-card">
            <p class="fb-sub">Deep dive</p>
            {deep_html or '<p style="margin:0; font-size:13.5px; color:var(--muted);">No extra teaching notes available.</p>'}
        </div>
    </div>
    """)


def render_sidebar_stats(domain_scores: dict):
    """Render sidebar with session and all-time statistics (compact, styled)."""
    from database import get_overall_stats, get_domain_stats

    total_marks = sum(d["marks"] for d in domain_scores.values())
    total_q = sum(d["total"] for d in domain_scores.values())
    # marks = 2*correct - 1*incorrect, total = correct + incorrect  =>  correct = (marks + total)/3
    session_correct = max(0, (total_marks + total_q) // 3) if total_q else 0
    session_accuracy = f"{(session_correct / total_q * 100):.1f}%" if total_q else "—"

    overall = get_overall_stats()
    if overall["total_questions"] > 0:
        accuracy = (overall["correct_count"] / overall["total_questions"]) * 100
        ov_total_marks = overall["total_marks"]
        ov_total_q = overall["total_questions"]
        ov_acc = f"{accuracy:.1f}%"
    else:
        ov_total_marks = 0
        ov_total_q = 0
        ov_acc = "—"

    domain_rows = []
    for code in DOMAINS:
        name = DOMAIN_SHORT_NAMES.get(code, code)
        scores = domain_scores[code]
        session_status = f"Marks: {scores['marks']} | Q: {scores['total']}" if scores["total"] > 0 else "Not attempted"
        ds = get_domain_stats(code)
        all_status = f"Marks: {ds['total_marks']} | Q: {ds['total_questions']}" if ds["total_questions"] > 0 else "No attempts"
        domain_rows.append((code, name, session_status, all_status))

    card = (
        '<div style="flex:1; min-width:0; border-radius:12px; padding:12px 10px; min-height:64px; '
        'display:flex; flex-direction:column; justify-content:center; align-items:flex-start; text-align:left; '
        'overflow:hidden; background:var(--surface); border:1px solid var(--border); border-bottom-width:3px; '
        'box-shadow:var(--shadow-sm); transition:transform 0.15s ease, box-shadow 0.2s ease;">'
        '<div style="font-size:9.5px; font-family:var(--font-mono); font-weight:700; color:var(--muted); letter-spacing:0.05em; '
        'text-transform:uppercase; line-height:1.25; overflow:hidden; text-overflow:ellipsis;">{label}</div>'
        '<div style="font-size:18px; font-weight:700; color:var(--accent-primary); line-height:1.2; '
        'margin-top:3px; letter-spacing:-0.01em; white-space:nowrap; overflow:hidden; '
        'text-overflow:ellipsis; max-width:100%;">{value}</div>'
        '</div>'
    )

    def _row(cells):
        return '<div style="display:flex; gap:8px; margin-bottom:8px;">' + "".join(cells) + "</div>"

    session_cards = _row(
        [card.format(label="Session Marks", value=total_marks),
         card.format(label="Questions", value=total_q),
         card.format(label="Accuracy", value=session_accuracy)]
    )
    alltime_cards = _row(
        [card.format(label="Total Marks", value=ov_total_marks),
         card.format(label="Questions", value=ov_total_q),
         card.format(label="Accuracy", value=ov_acc)]
    )

    def _section(title: str, cards: str) -> str:
        return f"""
        <div style="font-family:var(--font-mono); font-size:11px; font-weight:700; color:var(--muted); margin:10px 0 7px 0;
                    letter-spacing:0.09em; text-transform:uppercase; display:flex; align-items:center; gap:7px;">
            <span style="width:7px; height:7px; border-radius:50%; background:var(--accent-primary);
                         box-shadow:0 0 8px var(--accent-primary);"></span>{title}
        </div>
        {cards}"""

    with st.sidebar:
        st.html(f"""
        <style>
            .sb-title {{
                font-family: var(--font-mono);
                font-size: 15px;
                font-weight: 700;
                letter-spacing: -0.01em;
                color: var(--accent-primary);
                margin-bottom: 4px;
            }}
            .sb-domain {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 7px 8px;
                border-radius: 8px;
                transition: background 0.15s ease;
            }}
            .sb-domain:hover {{ background: var(--surface-2); }}
            .sb-chip {{
                font-family: var(--font-mono);
                font-size: 10.5px;
                font-weight: 600;
                color: var(--muted);
                background: var(--bg-secondary);
                border: 1px solid var(--border);
                padding: 2px 8px;
                border-radius: 20px;
                white-space: nowrap;
                overflow: hidden;
                text-overflow: ellipsis;
                max-width: 62%;
                flex-shrink: 1;
            }}
        </style>
        <div style="padding: 10px 0 4px 0;">
            <div class="sb-title" style="display:flex; align-items:center; gap:8px;">
                <span style="font-size:16px; filter: drop-shadow(0 0 6px var(--accent-primary));">&#9650;</span> Quiz Stats
            </div>
            {_section("Current Session", session_cards)}
            {_section("All-Time Stats", alltime_cards)}
        </div>
        """)

        st.markdown("---")

        def _domain_block(title: str, use_session: bool):
            rows = ""
            for code, name, sess, alls in domain_rows:
                status = sess if use_session else alls
                dot = DOMAIN_COLORS.get(code, BRAND_COLORS["dark_teal"])
                rows += (
                    f'<div class="sb-domain">'
                    f'<span style="display:flex; align-items:center; gap:8px; font-size:12px; '
                    f'color:var(--text); font-weight:600; min-width:0; overflow:hidden; '
                    f'text-overflow:ellipsis; white-space:nowrap;">'
                    f'<span style="width:8px; height:8px; border-radius:50%; flex-shrink:0; '
                    f'background:{dot}; box-shadow:0 0 6px {dot};"></span>{code}: {name}</span>'
                    f'<span class="sb-chip" title="{status}">{status}</span>'
                    f'</div>'
                )
            st.markdown(
                f"""
                <div style="font-family:var(--font-mono); font-size:11px; font-weight:700; color:var(--muted); margin:0 0 7px 0;
                            letter-spacing:0.09em; text-transform:uppercase; display:flex; align-items:center; gap:7px;">
                    <span style="width:7px; height:7px; border-radius:50%; background:var(--accent-primary);
                                 box-shadow:0 0 8px var(--accent-primary);"></span>{title}
                </div>
                <div style="border:1px solid var(--border); border-bottom-width:3px; border-radius:12px; padding:6px; box-shadow:var(--shadow-sm);">{rows}</div>
                """,
                unsafe_allow_html=True,
            )

        _domain_block("Session Domain Scores", use_session=True)
        st.markdown("---")
        _domain_block("All-Time Domain Breakdown", use_session=False)


from constants import DOMAINS
