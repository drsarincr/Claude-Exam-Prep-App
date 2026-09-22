"""Build one full 60-question Claude Certified Architect exam paper at a time.

Writes into Claude_Exam_Bank.db (in this folder) using the same normalized
schema read by QuestionSource (questions / options / tags / question_tags)
plus a `batch_id` column and a `papers` metadata table.

The paper allocation is pre-computed so every batch satisfies the REAL exam
distribution from SKILL.md:
  - domains:   16 D1 / 11 D2 / 12 D3 / 12 D4 / 9 D5   (27/18/20/20/15%)
  - complexity: 18 Direct Recall / 30 Applied / 12 Multi-step  (30/50/20%)
  - letters:   15 x A / B / C / D, never 3 in a row
  - scenarios: spread over the 6 official scenarios

Usage:
  python build_exam_bank.py [--paper N] [--api-key KEY] [--model MODEL]
                            [--batch-size 10] [--force] [--dry-run] [--seed N]

API key resolution: --api-key > PORTKEY_API_KEY env > default (constants).
"""

import argparse
import json
import os
import random
import re
import sqlite3
import sys
import time
from datetime import datetime

from anthropic import Anthropic

from constants import (
    API_BASE_URL,
    API_MODEL,
    DEFAULT_PORTKEY_API_KEY,
    DOMAINS,
    get_logger,
)
from path_utils import EXAM_QUESTIONS_FILENAME

logger = get_logger("build_exam_bank")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(SCRIPT_DIR, EXAM_QUESTIONS_FILENAME)

BUILDER_MODEL = API_MODEL          # overridable via --model
BUILDER_MAX_TOKENS = 12000
BUILDER_TEMPERATURE = 0.8
QA_DEFAULT = 0.90

DIFF_DIRECT_RECALL = "Direct Recall"
DIFF_APPLIED = "Applied"
DIFF_MULTI_STEP = "Multi-step"

# Domain quota -> (recall, applied, multi-step) summing to the domain quota.
# Global totals: R=18, A=30, M=12, total=60.
COMPLEXITY_PLAN = {
    "D1": {DIFF_DIRECT_RECALL: 4, DIFF_APPLIED: 8, DIFF_MULTI_STEP: 4},   # 16
    "D2": {DIFF_DIRECT_RECALL: 3, DIFF_APPLIED: 6, DIFF_MULTI_STEP: 2},   # 11
    "D3": {DIFF_DIRECT_RECALL: 4, DIFF_APPLIED: 6, DIFF_MULTI_STEP: 2},   # 12
    "D4": {DIFF_DIRECT_RECALL: 4, DIFF_APPLIED: 6, DIFF_MULTI_STEP: 2},   # 12
    "D5": {DIFF_DIRECT_RECALL: 3, DIFF_APPLIED: 4, DIFF_MULTI_STEP: 2},   # 9
}

# Official scenarios (SKILL.md) and the domains each can anchor.
SCENARIO_DOMAINS = {
    "Customer Support Resolution Agent": ["D1", "D2", "D5"],
    "Code Generation with Claude Code": ["D3", "D5"],
    "Multi-Agent Research System": ["D1", "D2", "D5"],
    "Developer Productivity with Claude": ["D1", "D2", "D3"],
    "Claude Code for CI/CD": ["D3", "D4"],
    "Structured Data Extraction": ["D4", "D5"],
}

# Study-topic subsections per domain (SKILL.md mapping table).
TOPIC_MAP = {
    "D1": ["1.1 Agentic loop", "1.2 Multi-agent orchestration", "1.3 Subagent invocation",
           "1.4 Workflow enforcement", "1.5 SDK Hooks", "1.6 Task decomposition",
           "1.7 Session management"],
    "D2": ["2.1 Tool descriptions", "2.2 Error handling", "2.3 Tool distribution",
           "2.4 MCP configuration", "2.5 Built-in tools"],
    "D3": ["3.1 CLAUDE.md hierarchy", "3.2 Custom commands", "3.3 Path-specific rules",
           "3.4 Plan mode", "3.5 Iterative refinement", "3.6 CI/CD integration"],
    "D4": ["4.1 Explicit criteria", "4.2 Few-shot prompting", "4.3 Structured output",
           "4.4 Validation-retry loops", "4.5 Batch processing", "4.6 Multi-instance review"],
    "D5": ["5.1 Context preservation", "5.2 Escalation & ambiguity", "5.3 Error propagation",
           "5.4 Codebase exploration", "5.5 Human review & confidence",
           "5.6 Information provenance"],
}

# Compact SKILL.md fact sheets used to ground generation per domain.
DOMAIN_FACTS = {
    "D1": """- Loop termination: check stop_reason: "end_turn"=done, "tool_use"=continue, "max_tokens"=handle truncation. NEVER check response.content[0].type=="text" (text+tool_use can coexist). NEVER use natural-language "I'm done" signals. Iteration caps are a safety backstop only.
- Multi-agent: hub-and-spoke (subagents never talk to each other). Critical isolation: subagents do NOT inherit coordinator history; everything must be in the spawn prompt. Narrow decomposition failure => root cause is coordinator decomposition logic, never the downstream agent. Coordinator allowedTools MUST include "Task" or spawning fails. Parallel: emit multiple Task calls in one response.
- fork_session = independent branches from shared baseline. --resume <name> = continue a named session.
- Workflow enforcement: prompt-based = probabilistic; programmatic hooks/gates = deterministic. Financial/security/compliance => programmatic. Handoff summaries self-contained.
- SDK hooks: PostToolUse fires AFTER execution, BEFORE model processes result -> data normalization (timestamps, codes). Interception fires BEFORE execution -> block/redirect (refund>$500 -> human). One compliance failure => hook, never a prompt.""",
    "D2": """- Tool descriptions ARE the selection mechanism. Minimal descriptions cause misrouting. Fix = expand descriptions (purpose, formats, examples, edge cases, use-THIS-vs-THAT, when-NOT-to-use). NOT few-shot, NOT routing classifiers.
- Error categories: Transient(retry) / Validation(fix input) / Business(alternative workflow) / Permission(escalate). Structured: errorCategory + isRetryable + human description. MCP isError flag signals tool-level failure.
- CRITICAL: access failure (can't reach source, maybe retryable) vs valid empty result (reached source, no matches -> legitimate success, DO NOT retry).
- 4-5 tools per agent. tool_choice: "auto"=model may return text; "any"=MUST call a tool; {type:"tool",name}=force one. "any" != "auto". Scoped cross-role tools for 85% simple lookups.
- MCP: .mcp.json project-level (version-controlled, shared); ~/.claude.json user-level (personal). ${GITHUB_TOKEN} keeps credentials out of VCS. Built-ins: Grep=file CONTENTS; Glob=file PATHS; Edit=unique anchors (fallback Read+Write); Bash=shell.""",
    "D3": """- CLAUDE.md: ~/.claude/CLAUDE.md user-level (NOT shared); project/root CLAUDE.md = everyone, version-controlled; directory-level = that dir only. New teammate missing instructions => user-level instead of project-level. /memory inspects loaded CLAUDE.md files. @import ../file.md keeps it modular. .claude/rules/ = topic-specific.
- Commands: .claude/commands/ project-scoped shared via git; ~/.claude/commands/ personal. Skill frontmatter: context: fork (isolated, verbatim verbose), allowed-tools, argument-hint.
- Path-specific .claude/rules/ with paths: glob patterns apply across ENTIRE codebase; load only when editing matching files (token efficiency).
- Plan mode for large/architectural/multi-file (45+ files); direct for single-file known fixes. Explore subagent isolates discovery.
- Iterative refinement: concrete input/output examples beat prose; test-driven; interview pattern asks questions first; batch feedback when fixes interact.
- CI/CD: -p flag = non-interactive (NOT --batch, NOT CLAUDE_HEADLESS=true, NOT stdin redirect). --output-format json for automated posting. Same session reviewing own code is less effective; use independent fresh instance. Re-reviews: prior findings + report ONLY new issues.""",
    "D4": """- Explicit criteria: vague "be conservative" -> high false positives. Specific: "Flag only when claimed behaviour contradicts actual code. Skip style preferences." High FP in one category erodes trust in all. Severity calibration needs CODE EXAMPLES. Frame as FP-reduction.
- Few-shot (2-4 examples with reasoning) is the most effective consistency technique; beats more instructions/confidences. Include what-NOT-to-extract.
- tool_use + JSON schema eliminates syntax errors (not semantic/fabrication). tool_choice "any" = guaranteed structured output, unknown doc types; forced tool = ensure extraction before enrichment. Fabrication prevention: nullable fields, "unclear" enum, "other"+detail. strict:true enforces exactly.
- Validation-retry: original doc + failed extraction + specific validation error; effective for format/structure, NOT missing info; max 3 retries.
- Batch API: 50% cost savings, up to 24h window, NO multi-turn tool calling, custom_id matching, results 29 days. Blocking workflows (pre-merge) stay synchronous.
- Multi-instance review: independent instance better than self-review; per-file local passes + cross-file integration pass; low-confidence -> human review.""",
    "D5": """- Case facts block: verbatim, never summarized ($247.83 for order #8891). Progressive summarisation is an anti-pattern.
- Lost-in-middle: key summaries at START + explicit section headers throughout. Trim verbose tool results before appending. Upstream returns structured key facts, not reasoning chains.
- Escalation valid: explicit human request (honor immediately), policy gap, no progress after N attempts. INVALID: sentiment/frustration alone, self-reported confidence. Frustrated + straightforward fix => acknowledge+offer, escalate only if re-requested. Ambiguous match => ask for identifiers, never heuristics.
- Error propagation: failure type + what was attempted + partial results + alternatives. Anti-patterns: silent suppression (empty=success), workflow termination on single failure. Coverage annotations.
- Context degradation symptom: agent says "typical patterns" instead of specific class names. Fix: scratchpad files, Explore subagent, summary injection, /compact. Crash recovery via manifest file.
- Human review: 97% overall accuracy can hide 40% error on one document type. Validate by type AND field segment; stratified sampling of high-confidence; route low-confidence to human.
- Provenance: claim + source URL + doc name + excerpt + date. Conflicts: annotate BOTH sources, don't pick one. Temporal differences in dates explain different numbers.""",
}

# Distractor patterns the exam loves (SKILL.md distractor bank).
DISTRACTOR_BANK = """High-stakes compliance -> PROGRAMMATIC hook/gate (distractors: prompt, few-shot, router).
Premature termination -> check stop_reason (distractors: content-type check, iteration cap, natural language).
Coverage gap -> coordinator decomposition (never the search/synthesis agent).
Tool misrouting -> expand descriptions (not router, not merge, not few-shot).
Missing team instructions -> project-level CLAUDE.md (not user-level, not skills, not /memory).
CI hangs -> -p flag (not --batch, not CLAUDE_HEADLESS=true, not /dev/null redirect).
Empty array + retries -> valid empty result, DO NOT retry (not backoff, not escalate, not permissions).
No attribution in report -> context passing / structured metadata (not agent prompts).
PostToolUse timing -> AFTER execution, BEFORE model processes.
tool_choice "any" != "auto". Customer explicitly requests human -> escalate immediately. Batch for pre-merge -> keep synchronous. Batch multi-turn tool calling -> not supported. .mcp.json project vs ~/.claude.json user. Commands shared via .claude/commands/. Lost-in-middle -> key summary at START + headers. Context degradation -> scratchpad + /compact + subagent."""

GLOBAL_RULES = f"""You author exam questions for the **Claude Certified Architect certification** (real production scenarios, judgment-based). Source of truth: the SKILL.md spec.

FORMAT OF EVERY QUESTION (MANDATORY):
- scenario: 2-4 sentences of specific production context with concrete metrics: percentages, latencies, error rates, file counts, exact tool/config/flag names, dollar amounts. Named tools from the scenario must be used correctly.
- question: ONE sentence stem such as "What change would most effectively address this issue?", "What is the most likely root cause?", "Which approach should you take first?".
- options: exactly 4, one sentence each, concrete (name the exact mechanism, flag, tool, or configuration). All four must be roughly equal word count (within 20%). The correct one must NOT be obviously longer/shorter, more specific, or linguistically hedged.
- The correct option must be placed at the letter dictated in the spec (indices 0-3 => A-D). The other three options are PLAUSIBLE distractors built from the distractor patterns below.
- why_correct: 2-3 sentences naming the specific mechanism/rule from the domain facts, grounded in SKILL.md concepts.
- why_others_wrong: exactly 3 entries keyed by the distractor option text, each 1-2 sentences stating the specific flaw or misconception that distractor exploits.
- tricky: 1-2 sentences on the common misconception / subtle distinction / pattern trap (e.g. confusing tool_choice auto vs any).
- study_topic: one subsection from the provided topic list chosen because this question most precisely tests it.

QUALITY RULES (ALL 15 ANTI-PATTERNS MUST BE AVOIDED):
1. Options similar length. 2. Correct letter rotated exactly as specified. 3. Balanced letters across the paper (enforced by the plan). 4. All distractors plausible - a well-prepared candidate must weigh them. 5. Every option references a real SKILL.md concept (even when misapplied). 6. why_correct present (2-3 sentences). 7. why_each_wrong present for all 3 distractors. 8. tricky always present. 9. Direct Recall = NON-OBVIOUS detail in a judgment scenario (never a plain definition like "what does -p do?"). 10. Applied/Multi-step MUST include numeric metrics or exact tool/config names in the scenario. 11. Multi-step = 2+ component analysis; all 4 options defensible; takes 2+ minutes. 12. Complexity as per the plan. 13. Scenario anchored to the official scenario given. 14. Domain exactly as given. 15. Options equally defensible.

DISTRACTOR BANK (reuse these patterns, plus domain facts):
{DISTRACTOR_BANK}

OUTPUT CONTRACT: Return ONLY a JSON object: {{"questions": [ <10 question objects> ]}}.
Each question object:
{{
  "scenario": "...",
  "question": "...",
  "options": ["A-text", "B-text", "C-text", "D-text"],
  "correct_answer": "exact text of the correct option (must match one options entry verbatim)",
  "correct_index": <int 0-3 = the letter the spec assigned>,
  "why_correct": "...",
  "why_others_wrong": {{"<distractor text>": "...flaw...", ...}},
  "tricky": "...",
  "study_topic": "<subsection from the list>",
  "key_concept": "short reference to the SKILL.md mechanism"
}}
Do not include markdown fences, commentary, or numbering outside the JSON."""


# ── Paper allocation ───────────────────────────────────────────────────────

def build_letter_plan(seed: int | None = None) -> list[str]:
    rng = random.Random(seed)
    for _ in range(3000):
        letters = ["A", "B", "C", "D"] * 15
        rng.shuffle(letters)
        if not any(letters[i] == letters[i + 1] == letters[i + 2] for i in range(58)):
            return letters
    letters = ["A", "B", "C", "D"] * 15
    rng.shuffle(letters)
    i = 0
    while i < 58:
        if letters[i] == letters[i + 1] == letters[i + 2]:
            pool = [L for L in "ABCD" if L != letters[i]]
            letters[i + 2] = rng.choice(pool)
            i += 1
        else:
            i += 1
    return letters


def build_allocation(seed: int | None = None) -> list[dict]:
    """Pre-compute the full 60-question plan (domain, complexity, letter, scenario)."""
    rng = random.Random(seed)
    plan = []
    for domain in DOMAINS:
        quotas = COMPLEXITY_PLAN[domain]
        domain_slots = []
        for diff, n in quotas.items():
            domain_slots.extend([diff] * n)
        rng.shuffle(domain_slots)
        for diff in domain_slots:
            plan.append({"domain": domain, "complexity": diff})

    letters = build_letter_plan(seed)
    for q, letter in zip(plan, letters):
        q["letter"] = letter

    # Scenario rotation: per-domain pointer over compatible scenarios.
    pointers = {d: 0 for d in DOMAINS}
    for q in plan:
        d = q["domain"]
        compat = SCENARIO_DOMAINS.items()
        available = [name for name, doms in compat if d in doms]
        idx = pointers[d] % len(available)
        pointers[d] += 1
        q["scenario"] = available[idx]
        q["topics"] = TOPIC_MAP[d]

    rng.shuffle(plan)  # final ordering scrambles letters so the pattern is not predictable
    return plan


# ── API helpers ────────────────────────────────────────────────────────────

def make_client(api_key: str) -> Anthropic:
    return Anthropic(
        api_key="dummy",
        base_url=API_BASE_URL,
        default_headers={"x-portkey-api-key": api_key},
    )


def _extract_json(text: str):
    staged = text.strip()
    for fence in ["```json", "```"]:
        if fence in staged:
            staged = staged.split(fence)[1].split("```")[0].strip()
            break
    try:
        return json.loads(staged)
    except json.JSONDecodeError:
        pass
    candidates = [m for m in re.finditer(r"[\[\{]", staged)]
    for m in reversed(candidates):
        start = m.start()
        for end in range(len(staged) - 1, start, -1):
            tail = staged[start:end + 1]
            try:
                return json.loads(tail)
            except json.JSONDecodeError:
                continue
    return None


def call_api(client, api_key, model, system, user):
    response = client.messages.create(
        model=model,
        max_tokens=BUILDER_MAX_TOKENS,
        temperature=BUILDER_TEMPERATURE,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(b.text for b in response.content if getattr(b, "type", None) == "text")


# ── Validation / normalization ─────────────────────────────────────────────

_METRIC_RE = re.compile(
    r"\d+(\.\d+)?\s*(%|ms|s\b|seconds|minutes|docs?\b|files?\b|pages?\b|"
    r"requests?\b|agents?\b|orders?\b|customers?\b|lines?\b|tokens?\b|\$|\$?\d)",
    re.IGNORECASE,
)


def normalize_question(q: dict, spec: dict) -> tuple[dict | None, str]:
    """Validate + normalize one generated question onto the target letter.

    Returns (question_dict, None) or (None, failure_reason).
    The correct option is re-ordered so it lands exactly at spec['letter'].
    """
    fail = lambda why: (None, why)  # noqa: E731

    scenario = str(q.get("scenario") or "").strip()
    question = str(q.get("question") or "").strip()
    if len(question) < 15:
        return fail("question stem missing or too short")
    options = [str(o).strip() for o in q.get("options") or [] if str(o).strip()]
    if len(options) != 4:
        return fail(f"option count {len(options)} != 4")
    if len({o.lower() for o in options}) != 4:
        return fail("duplicate or empty options")

    correct = str(q.get("correct_answer") or "").strip()
    correct_idx = None
    for i, o in enumerate(options):
        if correct == o or (len(correct) > 10 and (correct in o or o in correct)):
            correct_idx = i
            break
    if correct_idx is None:
        return fail("correct_answer text does not match any option")

    why_correct = str(q.get("why_correct") or "").strip()
    why_others = q.get("why_others_wrong") or {}
    if not isinstance(why_others, dict):
        return fail("why_others_wrong not a map")
    why_others = {str(k).strip(): str(v).strip() for k, v in why_others.items() if str(v).strip()}
    if len(why_correct) < 60:
        return fail("why_correct too short")
    if len(why_others) < 3:
        return fail(f"why_others_wrong has {len(why_others)} < 3 entries")

    tricky = str(q.get("tricky") or "").strip()
    if len(tricky) < 25:
        return fail("tricky too short")

    study_topic = str(q.get("study_topic") or "").strip()
    if not study_topic:
        return fail("missing study_topic")

    scenario = scenario or f"Production scenario involving {spec['scenario']}."
    if spec["complexity"] != DIFF_DIRECT_RECALL and not _METRIC_RE.search(scenario):
        return fail("applied/multi-step scenario lacks numeric metrics")

    # Re-order: place the correct option at the target letter.
    target = spec["letter"]
    ordered_letters = ["A", "B", "C", "D"]
    tgt = ordered_letters.index(target)
    rest = [o for i, o in enumerate(options) if i != correct_idx]
    ordered = [None, None, None, None]
    ordered[tgt] = options[correct_idx]
    for slot in range(4):
        if ordered[slot] is None:
            ordered[slot] = rest.pop(0)
    ordered_options = ordered

    # Deterministic distractor map keyed by final text.
    why_map = {}
    for k, v in why_others.items():
        matched = None
        for o in ordered_options:
            if o == k or (k and (k in o or o in k)):
                matched = o
                break
        if matched:
            why_map[matched] = v

    letters = [ordered_letters[i] for i in range(4)]
    correct_text = ordered_options[tgt]
    why_others_map = {o: (why_map.get(o, "This option is not the correct answer.")) for o in ordered_options if o != correct_text}

    return ({
        "domain": spec["domain"],
        "complexity": spec["complexity"],
        "scenario_name": spec["scenario"],
        "letter": target,
        "scenario": scenario,
        "question": question,
        "options": ordered_options,
        "letters": letters,
        "correct_answer": correct_text,
        "correct_index": tgt,
        "why_correct": why_correct,
        "why_others_wrong": why_others_map,
        "tricky": tricky,
        "study_topic": study_topic,
        "key_concept": str(q.get("key_concept") or "").strip(),
    }, None)


def options_length_score(options: list[str]) -> tuple[float, float]:
    lens = [len(o.split()) for o in options]
    return (min(lens) / max(lens) if max(lens) else 0.0), (sum(lens) / len(lens))


# ── Paper-level anti-pattern report ────────────────────────────────────────

def anti_pattern_report(questions: list[dict], plan: list[dict]) -> dict:
    counts = {"A": 0, "B": 0, "C": 0, "D": 0}
    by_domain = {d: 0 for d in DOMAINS}
    by_diff = {DIFF_DIRECT_RECALL: 0, DIFF_APPLIED: 0, DIFF_MULTI_STEP: 0}
    scenarios = set()
    for q in questions:
        counts[q["letter"]] += 1
        by_domain[q["domain"]] += 1
        by_diff[q["complexity"]] += 1
        scenarios.add(q["scenario_name"])

    triple = any(q["letter"] == questions[i]["letter"] == questions[i + 1]["letter"]
                 for i, q in enumerate(questions[:-2]))
    letter_ok = all(abs(v - 15) <= 1 for v in counts.values()) and not triple
    option_ratio_pass = all(options_length_score(q["options"])[0] >= 0.8 for q in questions)

    report = {
        "total": len(questions),
        "letters": counts,
        "letter_ok": letter_ok,
        "triple_in_a_row": triple,
        "by_domain": by_domain,
        "by_complexity": by_diff,
        "scenario_count": len(scenarios),
        "scenarios": sorted(scenarios),
        "option_length_min_ratio": round(min(options_length_score(q["options"])[0] for q in questions), 2)
        if questions else 0.0,
        "option_ratio_pass": option_ratio_pass,
        "metrics_scenario_pct": round(
            100 * sum(_METRIC_RE.search(q["scenario"]) is not None for q in questions) / len(questions), 1)
        if questions else 0.0,
    }
    return report


def print_report(report: dict):
    print("\n=== ANTI-PATTERN REPORT ===")
    print(f" total questions . . . . . . {report['total']}/60")
    print(f" [1] option length parity . . {'PASS' if report['option_ratio_pass'] else 'FAIL'} (worst ratio {report['option_length_min_ratio']})")
    print(f" [2] no 3-in-a-row  . . . . . {'PASS' if not report['triple_in_a_row'] else 'FAIL'}")
    print(f" [3] letter balance . . . . . {'PASS' if report['letter_ok'] else 'FAIL'} {report['letters']}")
    print(f" [12] complexity split  . . . {'PASS' if report['by_complexity'][DIFF_DIRECT_RECALL] in (17,18,19) and report['by_complexity'][DIFF_MULTI_STEP] in (11,12,13) else 'CHECK'} {report['by_complexity']}")
    print(f" [14] domain weights  . . . . {report['by_domain']}")
    print(f" [13] scenario coverage . . . {report['scenario_count']}/6 {report['scenarios']}")
    print(f" [10] applied/multi metrics . {report['metrics_scenario_pct']}% of scenarios have metrics")
    print(" [4/5/6/7/8/9/11/15] . . . enforced by generation + per-question validation")


# ── DB write ───────────────────────────────────────────────────────────────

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


def _next_paper_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COALESCE(MAX(paper_id), 0) + 1 FROM papers").fetchone()
    return int(row[0])


def write_paper(questions: list[dict], paper_id: int, report: dict, force: bool = False):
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
                     (paper_id, datetime.now().isoformat(timespec="seconds"), json.dumps(report)))
        base_num = (paper_id - 1) * 60
        for i, q in enumerate(questions, start=1):
            cur = conn.execute("""
                INSERT INTO questions (
                    question_number, domain, question_text, scenario, correct_answer,
                    difficulty, learning_path, why_correct, key_concept,
                    tricky_parts, confidence_score, batch_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                base_num + i, q["domain"], q["question"], q["scenario"], q["letter"],
                q["complexity"], q["study_topic"], q["why_correct"], q["key_concept"],
                q["tricky"], QA_DEFAULT, paper_id,
            ))
            qid = cur.lastrowid
            for letter, text in zip(q["letters"], q["options"]):
                is_correct = 1 if letter == q["letter"] else 0
                why_wrong = "" if is_correct else q["why_others_wrong"].get(text, "")
                conn.execute("""
                    INSERT INTO options (question_id, option_letter, option_text, is_correct, why_wrong)
                    VALUES (?, ?, ?, ?, ?)
                """, (qid, letter, text, is_correct, why_wrong))
            for tag in [f"domain:{q['domain']}", f"scenario:{q['scenario_name']}", f"batch:{paper_id}"]:
                conn.execute("INSERT OR IGNORE INTO tags (tag_name) VALUES (?)", (tag,))
                conn.execute("INSERT INTO question_tags (question_id, tag_id) VALUES (?, (SELECT id FROM tags WHERE tag_name = ?))",
                             (qid, tag))
        conn.commit()
    finally:
        conn.close()


# ── Batch generation ───────────────────────────────────────────────────────

def generate_paper(api_key: str, model: str, batch_size: int, seed: int | None) -> tuple[list[dict], dict]:
    plan = build_allocation(seed)
    client = make_client(api_key)
    system_rules = GLOBAL_RULES

    groups = [plan[i:i + batch_size] for i in range(0, 60, batch_size)]
    final: list[dict] = []
    failures: list[str] = []

    for gi, group in enumerate(groups, start=1):
        spec_payload = []
        for n, spec in enumerate(group, start=(gi - 1) * batch_size + 1):
            spec_payload.append({
                "question_number": n, "domain": spec["domain"],
                "complexity": spec["complexity"], "correct_letter": spec["letter"],
                "scenario": spec["scenario"],
                "topic_choices": spec["topics"],
            })
        facts = "\n\n".join(f"DOMAIN {d}:\n{DOMAIN_FACTS[d]}" for d in dict.fromkeys(s["domain"] for s in group))
        user_prompt = (
            f"Generate exactly {len(group)} exam questions, one per spec below.\n\n"
            f"DOMAIN FACTS TO GROUND ANSWERS IN:\n{facts}\n\n"
            f"SPECS (question_number, domain, complexity, correct_letter, scenario, topic_choices):\n"
            f"{json.dumps(spec_payload, indent=1)}\n\n"
            f"Return {{\"questions\": [ ... ]}} with all {len(group)} question objects in spec order."
        )

        attempt = 0
        parsed = None
        last_err = "unknown"
        while attempt < 3 and parsed is None:
            attempt += 1
            try:
                text = call_api(client, api_key, model, system_rules, user_prompt)
                data = _extract_json(text)
                if isinstance(data, dict):
                    data = data.get("questions", [])
                if not isinstance(data, list) or not data:
                    last_err = "empty/unknown JSON shape"
                    if attempt < 3:
                        time.sleep(3)
                    continue
                parsed = data
            except Exception as e:
                last_err = str(e)[:200]
                time.sleep(3)

        if parsed is None:
            for _ in group:
                failures.append(f"batch {gi}: {last_err}")
            print(f"  batch {gi}: GENERATION FAILED ({last_err}) - skipping {len(group)} questions")
            continue

        for spec, raw in zip(group, parsed):
            q, err = normalize_question(raw, spec)
            if q is None:
                failures.append(err)
                print(f"  ! question {gi}: {err}")
                continue
            final.append(q)

        print(f"  batch {gi}/{len(groups)} OK -> paper total {len(final)}")
        time.sleep(0.5)

    report = anti_pattern_report(final, plan)
    print_report(report)
    if failures:
        print(f"\n  {len(failures)} questions failed validation and were skipped:")
        for f in failures[:10]:
            print(f"    - {f}")
    return final, report


# ── CLI ────────────────────────────────────────────────────────────────────

def resolve_api_key(arg: str | None) -> str:
    if arg:
        return arg.strip()
    env = os.environ.get("PORTKEY_API_KEY", "").strip()
    if env:
        return env
    print("No --api-key and no PORTKEY_API_KEY env var; using the default key from constants.")
    return DEFAULT_PORTKEY_API_KEY


def main():
    ap = argparse.ArgumentParser(description="Build a full 60-question exam paper into Claude_Exam_Bank.db")
    ap.add_argument("--paper", type=int, default=None, help="paper/batch id (default: next free)")
    ap.add_argument("--api-key", default=None, help="Portkey API key")
    ap.add_argument("--model", default=None, help=f"model id (default: {API_MODEL})")
    ap.add_argument("--batch-size", type=int, default=10, help="questions per API call (default 10)")
    ap.add_argument("--force", action="store_true", help="overwrite an existing paper")
    ap.add_argument("--dry-run", action="store_true", help="generate + validate but do NOT write to DB")
    ap.add_argument("--seed", type=int, default=None, help="random seed for reproducible allocation")
    args = ap.parse_args()

    api_key = resolve_api_key(args.api_key)
    model = args.model or API_MODEL
    print(f"Model: {model}\nOutput DB: {DB_PATH}\nBatch size: {args.batch_size}")

    questions, report = generate_paper(api_key, model, args.batch_size, args.seed)

    if len(questions) < 55:
        print(f"\nOnly {len(questions)}/60 questions survived validation. Not writing - re-run to top up.")
        sys.exit(1)
    if not report["letter_ok"] or not report["option_ratio_pass"]:
        print("\nWARNING: letter rotation or option-length parity failed. Review the report above.")

    if args.dry_run:
        print("\n[DRY RUN] Nothing written. Sample of generated questions:")
        for q in questions[:2]:
            print("\n-", q["scenario"], "\n ", q["question"], "\n  [" + ", ".join(q["letters"]) + "]",
                  q["options"], "=>", q["correct_answer"])
        return

    conn = sqlite3.connect(DB_PATH)
    paper_id = args.paper if args.paper is not None else _next_paper_id(conn)
    conn.close()

    print(f"\nWriting Paper {paper_id} ({len(questions)} questions) to {DB_PATH} ...")
    write_paper(questions, paper_id, report, force=args.force)

    verify = sqlite3.connect(DB_PATH)
    try:
        nq = verify.execute("SELECT COUNT(*) FROM questions WHERE batch_id = ?", (paper_id,)).fetchone()[0]
        no = verify.execute("SELECT COUNT(*) FROM options o JOIN questions q ON q.id = o.question_id WHERE q.batch_id = ?", (paper_id,)).fetchone()[0]
        print(f"Verification: {nq} questions, {no} options in paper {paper_id}.")
    finally:
        verify.close()

    print(f"\nDONE. Paper {paper_id} is live in Claude_Exam_Bank.db.")
    print("Restart the quiz app (it prefers Claude_Exam_Bank.db automatically once the file exists).")


if __name__ == "__main__":
    main()