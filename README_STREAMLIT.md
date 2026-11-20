# Run with Python + Streamlit (no EXE needed)

## Windows
1. Double-click START_STREAMLIT.bat (or run Launch Quiz.bat - it also works)
2. Browser opens to http://localhost:8501
3. Enter API key when prompted

## macOS/Linux
1. chmod +x START_STREAMLIT.sh
2. ./START_STREAMLIT.sh
3. Browser opens to http://localhost:8501

## Manual
`ash
pip install -r requirements.txt
streamlit run app.py
`

Note: pp.py is a thin wrapper around claude_mcq_quiz.py.
