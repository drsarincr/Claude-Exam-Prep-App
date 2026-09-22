#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Verification script to ensure all required files are present.
Run this to check if the app folder is complete.
"""

import os
import sys
import io

if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')


def check_files():
    """Check if all required files exist."""
    script_dir = os.path.dirname(os.path.abspath(__file__))

    required_files = {
        "claude_mcq_quiz.py": "Main application",
        "constants.py": "App constants and configuration",
        "config.py": "API key management (UI-based)",
        "database.py": "SQLite database operations",
        "ai_service.py": "Claude API integration",
        "quiz_engine.py": "Quiz logic and scoring",
        "question_source.py": "Local question database source",
        "analytics.py": "Statistics and skill analysis",
        "ui_components.py": "Reusable UI components",
        "run_quiz.py": "Launcher script",
        "requirements.txt": "Python dependencies",
        "claude-certification.yaml": "Exam curriculum",
    }

    optional_files = {
        "START_WINDOWS.bat": "Windows launcher (optional)",
        "START_MAC_LINUX.sh": "Mac/Linux launcher (optional)",
        ".gitignore": "Git ignore rules (optional)",
    }

    print("\n" + "=" * 70)
    print("  CLAUDE MCQ QUIZ - SETUP VERIFICATION")
    print("=" * 70 + "\n")

    print("REQUIRED FILES:")
    all_required_present = True
    for filename, description in required_files.items():
        filepath = os.path.join(script_dir, filename)
        if os.path.exists(filepath):
            size = os.path.getsize(filepath)
            print(f"  OK  {filename:<35} ({description}) - {size:,} bytes")
        else:
            print(f"  MISS {filename:<35} ({description}) - MISSING!")
            all_required_present = False

    print("\nOPTIONAL FILES:")
    for filename, description in optional_files.items():
        filepath = os.path.join(script_dir, filename)
        if os.path.exists(filepath):
            size = os.path.getsize(filepath)
            print(f"  OK  {filename:<35} ({description}) - {size:,} bytes")
        else:
            print(f"  --  {filename:<35} ({description}) - not found")

    # Check database
    print("\nDATA:")
    db_filepath = os.path.join(script_dir, "quiz_responses.db")
    if os.path.exists(db_filepath):
        size = os.path.getsize(db_filepath)
        print(f"  OK  quiz_responses.db - {size:,} bytes")
    else:
        print(f"  --  quiz_responses.db - will be created on first run")

    # Check question bank (new normalized schema: Claude_Question_Bank.db)
    qb_filepath = os.path.join(script_dir, "Claude_Question_Bank.db")
    if os.path.exists(qb_filepath):
        size = os.path.getsize(qb_filepath)
        print(f"  OK  Claude_Question_Bank.db (script dir) - {size:,} bytes (25,000 pre-generated questions)")
    else:
        print(f"  !!  Claude_Question_Bank.db not found - the app will fall back to AI generation")

    print("\n" + "=" * 70)
    if all_required_present:
        print("SUCCESS! All required files are present.")
        print("\nNEXT STEPS:")
        print("  1. Run: python run_quiz.py")
        print("  2. Enter your API key in the app UI when prompted")
        print("  3. No .env file needed - API key is entered via the UI!")
    else:
        print("ERROR! Some required files are missing.")
        print("\nPlease ensure all files are in the same folder.")
    print("=" * 70 + "\n")

    return all_required_present


if __name__ == "__main__":
    success = check_files()
    sys.exit(0 if success else 1)
