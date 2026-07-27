@echo off
cd /d "%~dp0"
set PYTHONPATH=%CD%
echo Starting Skylark BI Agent at http://localhost:8501
echo Keep this window open while using the app. Press Ctrl+C to stop.
".venv\Scripts\streamlit.exe" run app.py --server.port 8501
