# Start the Skylark BI Agent Streamlit app.
# Keep this terminal open while using the app.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONPATH = $PSScriptRoot
Write-Host "Starting Skylark BI Agent at http://localhost:8501 ..."
Write-Host "Press Ctrl+C to stop."
& ".\.venv\Scripts\streamlit.exe" run app.py --server.port 8501
