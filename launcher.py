"""Launcher entry point for the packaged (PyInstaller) desktop app.

Runs the Streamlit quiz app in-process and auto-opens the browser. When frozen
into a single EXE, bundled data files (app modules + Claude_Question_Bank.db)
are available under sys._MEIPASS; writable DBs and the extracted question bank
live in the per-user runtime directory (see path_utils).
"""

import os
import socket
import sys
import threading
import time
import webbrowser


def _find_free_port(host="127.0.0.1") -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return s.getsockname()[1]


def _open_browser(url: str, delay: float = 2.0) -> None:
    def _do():
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass
    threading.Thread(target=_do, daemon=True).start()


def _prepare_runtime() -> None:
    """Extract bundled data into the runtime dir and make modules importable."""
    from path_utils import get_bundle_dir, get_question_db_path, get_runtime_dir

    bundle = get_bundle_dir()
    runtime = get_runtime_dir()

    # Ensure the question bank is available in the runtime dir.
    get_question_db_path()

    # Make app modules importable both from the bundle and the runtime dir.
    for d in (runtime, bundle):
        if d not in sys.path:
            sys.path.insert(0, d)


def main() -> int:
    from path_utils import get_bundle_dir, get_runtime_dir

    _prepare_runtime()

    app_file = os.path.join(get_bundle_dir(), "claude_mcq_quiz.py")
    if not os.path.exists(app_file):
        app_file = os.path.join(get_runtime_dir(), "claude_mcq_quiz.py")

    port = _find_free_port()
    url = f"http://localhost:{port}"
    _open_browser(url)

    print("=" * 60)
    print("Claude Certification - Intelligent Learning Assist")
    print("Starting local server...")
    print(f"Open: {url}")
    print("Close this window to stop the app.")
    print("=" * 60)

    sys.argv = [
        "streamlit", "run", app_file,
        "--server.headless", "true",
        "--server.port", str(port),
        "--server.address", "127.0.0.1",
        "--global.developmentMode", "false",
        "--browser.gatherUsageStats", "false",
        "--theme.base", "light",
    ]

    try:
        from streamlit.web import cli
        cli.main()
    except SystemExit:
        pass
    except Exception as e:
        print(f"Failed to start the app: {e}")
        input("Press Enter to exit...")
        return 1
    return 0


if __name__ == "__main__":
    rc = main()
    sys.exit(rc)
