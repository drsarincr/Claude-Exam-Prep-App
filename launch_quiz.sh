#!/bin/bash
# ================================================================
#  Claude Certification - Intelligent Learning Assist - Launcher (Mac/Linux)
# ================================================================

cd "$(dirname "$0")"

echo ""
echo "  ================================================================"
echo "   Claude Certification - Intelligent Learning Assist - Launcher"
echo "  ================================================================"
echo ""

# ---- Check Python ----
echo "  [1/5] Checking Python..."
if ! command -v python3 &> /dev/null && ! command -v python &> /dev/null; then
    echo "  ERROR: Python is not installed."
    echo "  Download from: https://www.python.org/downloads/"
    exit 1
fi

PYTHON_CMD="python3"
if ! command -v python3 &> /dev/null; then
    PYTHON_CMD="python"
fi
PYVER=$($PYTHON_CMD --version 2>&1 | awk '{print $2}')
echo "        Python $PYVER found."

# ---- Check files ----
echo "  [2/5] Checking files..."
if [ ! -f "claude-certification.yaml" ]; then
    echo "  ERROR: claude-certification.yaml not found!"
    exit 1
fi
if [ ! -f "claude_mcq_quiz.py" ]; then
    echo "  ERROR: claude_mcq_quiz.py not found!"
    exit 1
fi
echo "        All files OK."

# ---- Create venv ----
echo "  [3/5] Setting up virtual environment..."
if [ ! -d "venv" ]; then
    echo "        Creating new virtual environment..."
    $PYTHON_CMD -m venv venv
    if [ $? -ne 0 ]; then
        echo "  ERROR: Failed to create virtual environment."
        exit 1
    fi
    echo "        Virtual environment created."
else
    echo "        Virtual environment exists."
fi

# ---- Activate and install deps ----
echo "  [4/5] Installing dependencies..."
source venv/bin/activate

python -c "import streamlit" > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "        First-time install - this may take a minute..."
    pip install -r requirements.txt -q
    if [ $? -ne 0 ]; then
        echo "  ERROR: Failed to install dependencies."
        exit 1
    fi
    echo "        Dependencies installed."
else
    echo "        Dependencies ready."
fi

# ---- Launch app ----
echo "  [5/5] Launching app..."
echo ""
echo "  ================================================================"
echo "   App is starting - your browser will open automatically."
echo "   If it doesn't, go to: http://localhost:8501"
echo ""
echo "   Enter your API key in the app when prompted."
echo "   Press Ctrl+C to stop the app."
echo "  ================================================================"
echo ""

# Auto-open browser (non-blocking)
(sleep 3 && (xdg-open http://localhost:8501 2>/dev/null || open http://localhost:8501 2>/dev/null)) &

python -m streamlit run claude_mcq_quiz.py --server.headless true

echo ""
echo "  App has stopped."
