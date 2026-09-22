"""Centralized constants for the Claude Certification MCQ Quiz app."""

# ── Brand Colors (ai-certification clay theme) ─────────────────────────────
BRAND_COLORS = {
    "dark_teal": "#b85f43",      # clay strong (headings / primary)
    "white": "#FFFFFF",
    "navy": "#7a3e2b",           # deep clay (strong accents)
    "sky_blue": "#d97757",       # clay primary
    "mint_teal": "#059669",      # success
    "dark": "#191816",           # text primary
    "gray": "#e6e1d8",           # border
    "gray2": "#faf1ed",          # accent-light surface
    "alert": "#dc2626",          # danger
}

# ── Domain Definitions ─────────────────────────────────────────────────────
DOMAINS = ["D1", "D2", "D3", "D4", "D5"]

DOMAIN_NAMES = {
    "D1": "Agentic Architecture & Orchestration",
    "D2": "Tool Design & MCP Integration",
    "D3": "Claude Code Configuration & Workflows",
    "D4": "Prompt Engineering & Structured Output",
    "D5": "Context Management & Reliability",
}

DOMAIN_SHORT_NAMES = {
    "D1": "Agentic Arch",
    "D2": "Tool Design",
    "D3": "Claude Code",
    "D4": "Prompt Eng",
    "D5": "Context Mgmt",
}

DOMAIN_COLORS = {
    "D1": "#3B82F6",  # blue
    "D2": "#10B981",  # green
    "D3": "#8B5CF6",  # purple
    "D4": "#F59E0B",  # amber
    "D5": "#F43F5E",  # rose
}

# Official exam weight distribution (out of 60 questions)
DOMAIN_WEIGHTS = {
    "D1": 16,  # 27%
    "D2": 11,  # 18%
    "D3": 12,  # 20%
    "D4": 12,  # 20%
    "D5": 9,   # 15%
}

# ── Domain Info for Question Generation ────────────────────────────────────
DOMAIN_INFO = {
    "D1": {
        "title": "Agentic Architecture & Orchestration",
        "concepts": [
            "agentic loop", "stop_reason", "multi-agent orchestration",
            "hub-and-spoke", "subagent invocation", "workflow enforcement",
            "SDK hooks", "PostToolUse", "task decomposition", "session management",
        ],
        "scenarios": [
            "Customer Support Resolution Agent",
            "Multi-Agent Research System",
            "Developer Productivity with Claude",
        ],
    },
    "D2": {
        "title": "Tool Design & MCP Integration",
        "concepts": [
            "tool descriptions", "error handling", "tool distribution",
            "MCP configuration", "built-in tools", "Grep", "Glob",
            "Edit", "Bash", "tool_choice",
        ],
        "scenarios": [
            "Developer Productivity with Claude",
            "Multi-Agent Research System",
            "Customer Support Resolution Agent",
        ],
    },
    "D3": {
        "title": "Claude Code Configuration & Workflows",
        "concepts": [
            "CLAUDE.md hierarchy", "custom commands", "skills",
            "path-specific rules", "plan mode", "iterative refinement",
            "CI/CD integration", "-p flag", "--output-format json",
        ],
        "scenarios": [
            "Code Generation with Claude Code",
            "Developer Productivity with Claude",
            "Claude Code for CI/CD",
        ],
    },
    "D4": {
        "title": "Prompt Engineering & Structured Output",
        "concepts": [
            "explicit criteria", "few-shot prompting", "structured output",
            "tool_use", "validation-retry loops", "batch processing",
            "multi-instance review", "JSON schema", "strict mode",
        ],
        "scenarios": [
            "Claude Code for CI/CD",
            "Structured Data Extraction",
            "Code Generation with Claude Code",
        ],
    },
    "D5": {
        "title": "Context Management & Reliability",
        "concepts": [
            "context preservation", "case facts block", "escalation",
            "ambiguity handling", "error propagation", "codebase exploration",
            "context degradation", "human review", "information provenance",
        ],
        "scenarios": [
            "Customer Support Resolution Agent",
            "Multi-Agent Research System",
            "Structured Data Extraction",
        ],
    },
}

# ── Scoring ────────────────────────────────────────────────────────────────
SCORE_CORRECT = 2
SCORE_INCORRECT = -2

# ── Exam Settings ──────────────────────────────────────────────────────────
EXAM_QUESTIONS = 60
EXAM_DURATION_MINUTES = 90

# Per-question countdown timer in the mock exam
EXAM_QUESTION_TIME_SECONDS = 120   # 2 minutes per question
EXAM_QUESTION_ALERT_REMAINING = 60  # show an alert when 1 minute (or less) is left

# ── Question Bank ──────────────────────────────────────────────────────────
QUESTION_BANK_THRESHOLD = 50
QUESTION_BANK_REPLENISH = 50
ANSWER_LETTER_HISTORY_SIZE = 10

# ── Skill Analysis ─────────────────────────────────────────────────────────
SKILL_ANALYSIS_MIN_QUESTIONS = 10
WEAK_DOMAIN_THRESHOLD = 60  # accuracy % below which domain is "weak"

# ── API Configuration ──────────────────────────────────────────────────────
API_BASE_URL = "https://portkeygateway.perficient.com"
API_MODEL = "@dsvertex/anthropic.claude-haiku-4-5@20251001"
API_MAX_TOKENS = 350
API_DELAY_SECONDS = 0.1

# Default Portkey API key prefilled in the UI (visible on first open)
DEFAULT_PORTKEY_API_KEY = "xXxPL4C3H0LD3R_N0T_A_R34L_K3Y"

# ── Difficulty Levels ──────────────────────────────────────────────────────
DIFFICULTY_STARTED = "started"
DIFFICULTY_INTERMEDIATE = "intermediate"
DIFFICULTY_ADVANCED = "advanced"

# ── Quiz Modes ─────────────────────────────────────────────────────────────
QUIZ_MODE_PRACTICE = "practice"
QUIZ_MODE_EXPERTISE = "expertise"
QUIZ_MODE_TEST = "test"

# Number of same-topic questions to enqueue after a wrong answer in Expertise mode
EXPERTISE_FOLLOWUP_COUNT = 5

# ── Logging ────────────────────────────────────────────────────────────────
import logging

LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
LOG_LEVEL = logging.INFO

def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        logger.addHandler(handler)
        logger.setLevel(LOG_LEVEL)
    return logger
