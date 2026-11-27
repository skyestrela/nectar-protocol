@echo off
cd /d "%~dp0"
echo Starting NECTAR Protocol ($NCTR)...
python -c "import flask, google.genai, dotenv" 2>nul
if errorlevel 1 (
    echo Installing required Python packages...
    pip install -r requirements.txt
)
python app.py
pause
