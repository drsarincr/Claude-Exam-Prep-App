"""Launcher script for the Claude Certification MCQ Quiz.

No longer requires .env - API key is entered via the Streamlit UI.
Auto-opens the browser after a short delay.
"""

import subprocess
import sys
import os
import threading
import time
import webbrowser


def open_browser(url: str, delay: float = 3.0):
    """Open browser after a delay (runs in background thread)."""
    time.sleep(delay)
    webbrowser.open(url)


def check_certification_yaml():
    """Check if certification YAML exists."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    yaml_file = os.path.join(script_dir, "claude-certification.yaml")

    if not os.path.exists(yaml_file):
        print("ERROR: claude-certification.yaml not found!")
        print("  Please ensure the certification file is in the app folder.")
        sys.exit(1)


def install_dependencies():
    """Auto-install required packages from requirements.txt."""
    print("Checking dependencies...")

    script_dir = os.path.dirname(os.path.abspath(__file__))
    requirements_file = os.path.join(script_dir, "requirements.txt")

    # Check if already installed
    try:
        import streamlit  # noqa: F401
        print("Dependencies ready.")
        return
    except ImportError:
        pass

    if os.path.exists(requirements_file):
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "-r", requirements_file, "-q"]
            )
            print("Dependencies installed!")
        except subprocess.CalledProcessError:
            print("Some dependencies failed. Trying individual packages...")
            for package in ["streamlit", "anthropic", "pyyaml"]:
                try:
                    __import__(package)
                except ImportError:
                    print(f"  Installing {package}...")
                    subprocess.check_call(
                        [sys.executable, "-m", "pip", "install", package, "-q"]
                    )
    else:
        print("requirements.txt not found. Installing core packages...")
        for package in ["streamlit", "anthropic", "pyyaml"]:
            try:
                __import__(package)
            except ImportError:
                print(f"  Installing {package}...")
                subprocess.check_call(
                    [sys.executable, "-m", "pip", "install", package, "-q"]
                )
        print("Core packages installed!")


print("\n" + "=" * 60)
print("  Claude Certification - Intelligent Learning Assist")
print("=" * 60 + "\n")

print("Checking configuration files...")
check_certification_yaml()

install_dependencies()

script_dir = os.path.dirname(os.path.abspath(__file__))
quiz_file = os.path.join(script_dir, "claude_mcq_quiz.py")

url = "http://localhost:8501"

print("\nLaunching Streamlit app...")
print(f"  Opening browser to {url}")
print("  (If browser doesn't open, visit the URL manually)")
print("  API key will be entered via the app UI - no .env file needed.\n")

# Start browser open in background
browser_thread = threading.Thread(target=open_browser, args=(url, 3.0), daemon=True)
browser_thread.start()

try:
    subprocess.run([sys.executable, "-m", "streamlit", "run", quiz_file])
except KeyboardInterrupt:
    print("\n\nApp closed. Goodbye!")
    sys.exit(0)
