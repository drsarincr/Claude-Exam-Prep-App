#!/bin/bash
cd "$(dirname "$0")"
if [ -f "venv/bin/python" ]; then
  PY="venv/bin/python"
else
  PY="python3"
fi
(python3 -c "import webbrowser,time; time.sleep(2); webbrowser.open(\"http://localhost:8501\")" 2>/dev/null &)
exec "$PY" -m streamlit run app.py --server.headless true

