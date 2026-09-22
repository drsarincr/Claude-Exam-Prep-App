"""Analytics - statistics calculation, skill analysis, and export."""

import csv
import io
from typing import Optional

from database import (
    get_all_responses,
    get_cumulative_stats,
    get_domain_stats,
    get_last_n_responses,
    get_overall_stats,
    get_responses_for_export,
)
from constants import DOMAINS, DOMAIN_NAMES, SKILL_ANALYSIS_MIN_QUESTIONS


def calculate_session_stats(domain_scores: dict) -> dict:
    """Calculate current session statistics from domain_scores dict."""
    total_marks = sum(d["marks"] for d in domain_scores.values())
    total_questions = sum(d["total"] for d in domain_scores.values())
    return {
        "total_marks": total_marks,
        "total_questions": total_questions,
    }


def calculate_overall_stats() -> dict:
    """Get overall cumulative statistics from the database."""
    return get_overall_stats()


def calculate_cumulative_by_domain() -> list[dict]:
    """Get per-domain cumulative stats."""
    return get_cumulative_stats()


def get_skill_analysis() -> Optional[dict]:
    """Analyze last N responses and return domain-level skill breakdown.

    Returns None if fewer than SKILL_ANALYSIS_MIN_QUESTIONS responses exist.
    """
    responses = get_last_n_responses(SKILL_ANALYSIS_MIN_QUESTIONS)
    if len(responses) < SKILL_ANALYSIS_MIN_QUESTIONS:
        return None

    domain_analysis = {
        d: {"correct": 0, "total": 0, "missed_questions": []}
        for d in DOMAINS
    }

    for resp in responses:
        domain = resp["domain"]
        if domain in domain_analysis:
            domain_analysis[domain]["total"] += 1
            if resp["is_correct"]:
                domain_analysis[domain]["correct"] += 1
            else:
                domain_analysis[domain]["missed_questions"].append({
                    "question": resp["question"],
                    "your_answer": resp.get("selected_answer", ""),
                    "correct": resp.get("correct_answer", ""),
                    "explanation": resp.get("explanation", ""),
                    "your_reasoning": resp.get("user_reasoning", ""),
                })

    overall_correct = sum(1 for r in responses if r["is_correct"])
    overall_accuracy = (overall_correct / len(responses)) * 100

    return {
        "domain_analysis": domain_analysis,
        "overall_correct": overall_correct,
        "overall_total": len(responses),
        "overall_accuracy": overall_accuracy,
    }


def export_responses_csv() -> str:
    """Export all quiz responses as a CSV string."""
    responses = get_responses_for_export()
    if not responses:
        return ""

    output = io.StringIO()
    fieldnames = [
        "timestamp", "question_number", "domain", "question",
        "correct_answer", "selected_answer", "is_correct",
        "marks_earned", "explanation", "difficulty",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in responses:
        writer.writerow(row)

    return output.getvalue()


def get_domain_accuracy_breakdown() -> dict:
    """Get accuracy percentage for each domain."""
    stats = get_cumulative_stats()
    breakdown = {}
    for row in stats:
        domain = row["domain"]
        total = row["total_questions"]
        correct = row["correct_count"]
        breakdown[domain] = (correct / total * 100) if total > 0 else 0
    return breakdown
