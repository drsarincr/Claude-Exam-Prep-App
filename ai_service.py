"""AI service - Claude API calls for question generation."""

import json
import os
import re
from datetime import datetime

from anthropic import Anthropic

from constants import (
    API_BASE_URL,
    API_MAX_TOKENS,
    DOMAINS,
    DOMAIN_INFO,
    get_logger,
)
from config import get_api_key, get_model

logger = get_logger("ai_service")


def _get_client(api_key: str) -> Anthropic:
    return Anthropic(
        api_key="dummy",
        base_url=API_BASE_URL,
        default_headers={"x-portkey-api-key": api_key},
    )


def _find_correct_letter(options: list[str], correct_answer_text: str) -> str:
    """Determine which letter (A/B/C/D) corresponds to the correct answer text.

    This fixes the critical bug where the old code used a letter_map that always
    defaulted to 'A'. Now we match by substring/normalized comparison against
    the actual option list.
    """
    normalized_correct = correct_answer_text.strip().lower()

    for idx, option in enumerate(options):
        normalized_option = option.strip().lower()
        # Exact match
        if normalized_correct == normalized_option:
            return chr(65 + idx)  # A=0, B=1, C=2, D=3
        # Containment match (AI sometimes returns full text with extra words)
        if normalized_correct in normalized_option or normalized_option in normalized_correct:
            return chr(65 + idx)

    # Fallback: compare first 30 chars (handles minor formatting diffs)
    for idx, option in enumerate(options):
        if normalized_correct[:30] == option.strip().lower()[:30]:
            return chr(65 + idx)

    # Last resort: random letter
    import random
    return random.choice(["A", "B", "C", "D"])


def _find_correct_letters(options: list[str], correct_answer) -> list[str]:
    """Return the ordered list of correct option letters for single OR multi answers."""
    if isinstance(correct_answer, list):
        letters = []
        for text in correct_answer:
            letter = _find_correct_letter(options, str(text))
            if letter not in letters:
                letters.append(letter)
        return letters
    return [_find_correct_letter(options, str(correct_answer))]


def _letters_for_selection(options: list[str], selected_answer) -> list[str]:
    """Resolve a user's answer (text or list of texts) to option letters."""
    if not selected_answer:
        return []
    if isinstance(selected_answer, list):
        letters = []
        for text in selected_answer:
            letter = _find_correct_letter(options, str(text))
            if letter not in letters:
                letters.append(letter)
        return letters
    return [_find_correct_letter(options, str(selected_answer))]


def _answer_display(letters: list[str]) -> str:
    """Format letters for display, e.g. ['A','C'] -> 'A, C'."""
    return ", ".join(letters) if letters else ""


def explain_answer(question_data: dict, selected_answer: str | list | None,
                   user_reasoning: str = "") -> str:
    """Generate a detailed explanation for an answered question via Claude/Portkey.

    Explains whether the user's answer was correct, why the correct answer(s) is
    right, and why each other option is wrong. Returns a Markdown string.

    Falls back to a locally-generated explanation on any error.
    """
    question = question_data.get("question", "")
    options = question_data.get("options", [])
    correct_answer = question_data.get("correct_answer", "")
    domain = question_data.get("domain", "D1")
    is_multi = bool(question_data.get("is_multi", False))

    correct_letters = question_data.get("correct_letters") or _find_correct_letters(options, correct_answer)
    correct_label = _answer_display(correct_letters)
    selected_letters = _letters_for_selection(options, selected_answer)

    api_key = get_api_key()
    if not api_key:
        return _local_fallback_explanation(question_data, selected_answer, user_reasoning)

    letters = ["A", "B", "C", "D"]
    labels = "".join(f"  {letters[i]}. {opt}\n" for i, opt in enumerate(options) if i < len(options))

    if is_multi and isinstance(correct_answer, list):
        correct_block = f"CORRECT ANSWER (SELECT ALL THAT APPLY): {correct_label}\n" + "".join(
            f"  - {text}\n" for text in correct_answer
        )
    else:
        correct_block = f"CORRECT ANSWER ({correct_label}): {correct_answer}"

    if selected_letters:
        user_pick = f"{_answer_display(selected_letters)}"
    else:
        user_pick = selected_answer or "[No answer selected]"

    correct_instruction = (
        f"3. Why the correct answer(s) ({correct_label}) are right" if is_multi
        else f"3. Why the correct answer ({correct_label}) is right"
    )

    bank_fields = ""
    for label, key in [
        ("WHY CORRECT", "why_correct"),
        ("COMMON MISTAKE", "common_mistake"),
        ("KEY CONCEPT", "key_concept"),
        ("REAL-WORLD IMPACT", "real_world_impact"),
    ]:
        value = (question_data.get(key) or "").strip()
        if value:
            bank_fields += f"{label}: {value}\n"

    user_prompt = f"""You are an expert Claude Certification (Architect Foundations) tutor.
A student answered a multiple-choice question with a written rationale. Critique BOTH the option(s) they chose AND the reasoning behind it.

QUESTION:
{question}

OPTIONS:
{labels}

{correct_block}

STUDENT'S SELECTED OPTION(S): {user_pick}

STUDENT'S REASONING: {user_reasoning or 'none provided'}

BANK EXPLANATION (authoritative reference from the certified question bank - fold these facts into your explanation):
{bank_fields.rstrip()}

Provide:
1. A clear verdict section: whether the selected {'option(s)' if is_multi else 'option'} is correct or incorrect (state the letter(s) and option text(s)).
2. "Your Reasoning" critique: evaluate the student's written reasoning EXPLICITLY — even if they picked the {'correct options' if is_multi else 'correct option'}, point out any gaps, misconceptions, or weak justification in their rationale, and confirm what they got right. If their reasoning is vague, incomplete, or based on the wrong justification, say so directly.
3. {correct_instruction} — tied to the official certification concepts.
4. A "why each option is right or wrong" section for ALL options (A, B, C, D), one short line each. For multi-select questions, state exactly which combination of letters must be selected.
5. One concise study tip.

Keep it clear and scannable. Use Markdown. Do not mention that you are an AI."""

    try:
        client = _get_client(api_key)
        model = get_model()
        response = client.messages.create(
            model=model,
            max_tokens=API_MAX_TOKENS,
            messages=[{"role": "user", "content": user_prompt}],
        )
        text = response.content[0].text.strip()
        if text:
            return text
        return _local_fallback_explanation(question_data, selected_answer, user_reasoning)
    except Exception as e:
        logger.warning("AI explanation failed, using fallback: %s", e)
        return _local_fallback_explanation(question_data, selected_answer, user_reasoning)


def _local_fallback_explanation(question_data: dict, selected_answer,
                                user_reasoning: str = "") -> str:
    """Local explanation used when the AI call is unavailable.

    Uses the question bank's own teaching fields (why_correct, common_mistake,
    key_concept, real_world_impact) plus per-option why_wrong rationales.
    """
    question = question_data.get("question", "")
    options = question_data.get("options", [])
    correct_answer = question_data.get("correct_answer", "")
    option_details = question_data.get("option_details", [])
    is_multi = bool(question_data.get("is_multi", False))

    correct_set = {str(x).strip().lower() for x in correct_answer} if isinstance(correct_answer, list) \
        else {str(correct_answer).strip().lower()}

    def sel_set(value):
        if isinstance(value, list):
            return {str(x).strip().lower() for x in value}
        if value:
            return {str(value).strip().lower()}
        return set()

    sset = sel_set(selected_answer)
    is_correct = selected_answer not in (None, "") and sset == correct_set

    lines = []
    if is_correct:
        lines.append("**Correct!** Your selected option(s) match the correct answer.")
    else:
        lines.append("**Incorrect!** Your selected option(s) did not match the correct answer.")
    if user_reasoning:
        lines.append(f"**Your Reasoning:** {user_reasoning}")
        lines.append("_Re-run with the API enabled to get a critique of your reasoning._")

    letters = ["A", "B", "C", "D"]
    correct_label = _answer_display(question_data.get("correct_letters") or _find_correct_letters(options, correct_answer))
    if is_multi:
        lines.append(f"**Correct Answer (select all):** {correct_label}")
    else:
        lines.append(f"**Correct Answer ({correct_label}):** {correct_answer}")

    if options:
        by_text = {}
        for detail in option_details:
            by_text[str(detail.get("text", "")).strip().lower()] = detail.get("why_wrong")
        lines.append("**Options:**")
        for i, opt in enumerate(options):
            tag = "CORRECT" if opt.strip().lower() in correct_set else "wrong"
            why = by_text.get(opt.strip().lower())
            suffix = f" — {tag}" if tag == "wrong" and why else f" — {tag}"
            if tag == "wrong" and why:
                suffix += f" | {why}"
            lines.append(f"- {letters[i]}. {opt}{suffix}")

    for label, key in [
        ("Why this is correct", "why_correct"),
        ("Common mistake", "common_mistake"),
        ("Key concept", "key_concept"),
        ("Real-world impact", "real_world_impact"),
    ]:
        value = (question_data.get(key) or "").strip()
        if value:
            lines.append(f"**{label}:** {value}")

    lines.append("_Generate a detailed AI explanation when the API is available._")
    return "\n\n".join(lines)


def generate_question(target_domain: str, least_used_letter: str) -> dict | None:
    """Generate a single exam question via Claude API.

    Returns the parsed question dict or None on failure.
    """
    api_key = get_api_key()
    if not api_key:
        logger.error("No API key configured")
        return None

    domain_data = DOMAIN_INFO.get(target_domain, DOMAIN_INFO["D1"])
    concepts = ", ".join(domain_data.get("concepts", [])[:3])
    scenarios = domain_data.get("scenarios", ["production scenario"])[0]

    user_prompt = f"""Generate a Claude Certification exam question for Domain {target_domain}: {domain_data.get('title', 'Unknown')}.

Question must:
- Focus on: {concepts}
- Use scenario context: {scenarios}
- Include specific metrics, tool names, exact flag names
- Test practical application, not just recall
- Correct answer letter: {least_used_letter}

Format as JSON:
{{"question":"2-3 sentence scenario about Claude system", "options":["option text no letters","option text no letters","option text no letters","option text no letters"], "correct_answer":"exact option text that is correct", "explanation":"why this is correct based on certification guidelines", "domain":"{target_domain}", "why_others_wrong":{{"option2":"specific flaw in this distractor","option3":"specific flaw","option4":"specific flaw"}}}}"""

    try:
        client = _get_client(api_key)
        model = get_model()

        response = client.messages.create(
            model=model,
            max_tokens=API_MAX_TOKENS,
            messages=[{"role": "user", "content": user_prompt}],
        )

        assistant_message = response.content[0].text

        # Parse JSON from response
        json_str = assistant_message.strip()
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0].strip()
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0].strip()

        if not json_str.startswith("{"):
            match = re.search(r"\{[\s\S]*\}", json_str)
            if match:
                json_str = match.group(0)

        question_data = json.loads(json_str)

        # Ensure options list exists and has 4 items
        options = question_data.get("options", [])
        if len(options) < 4:
            logger.warning("Question has fewer than 4 options, padding")
            while len(options) < 4:
                options.append(f"Option {len(options) + 1}")
            question_data["options"] = options

        # Fix correct_answer: ensure it's the option TEXT (not "Option A")
        correct_answer = question_data.get("correct_answer", "")
        letter_map = {"Option A": 0, "Option B": 1, "Option C": 2, "Option D": 3}
        if correct_answer in letter_map:
            # AI returned "Option A" instead of the actual text
            idx = letter_map[correct_answer]
            if idx < len(options):
                question_data["correct_answer"] = options[idx]
                logger.info("Fixed correct_answer from '%s' to option text", correct_answer)

        # Validate domain
        domain_code = question_data.get("domain", target_domain).upper()
        if domain_code not in DOMAINS:
            domain_code = target_domain

        question_data["domain"] = domain_code

        # Ensure all required fields
        question_data.setdefault("explanation", "No explanation provided.")
        question_data.setdefault("why_others_wrong", {})

        logger.info("Generated question for %s", domain_code)
        return question_data

    except json.JSONDecodeError as e:
        logger.error("JSON parse error: %s", e)
        return None
    except Exception as e:
        logger.error("Question generation failed: %s", e)
        return None
