@echo off
echo 🏭 Industrial Fault Diagnosis System - Local Setup
echo ==================================================

REM Check Python version
python --version

REM Create virtual environment if not exists
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Install dependencies
echo Installing dependencies...
pip install -r requirements.txt

REM Create .env if not exists
if not exist .env (
    echo Creating .env file from .env.example...
    copy .env.example .env
)

REM Create directories
if not exist data mkdir data
if not exist logs mkdir logs

echo.
echo ✅ Setup complete!
echo.
echo To start the application:
echo 1. Start API server:
echo    python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
echo.
echo 2. Start PostgreSQL if it is not running:
echo    docker compose up -d db
echo.
echo 3. Start Frontend (in another terminal):
echo    cd web
echo    npm install
echo    npm run dev
echo.
echo Then visit:
echo   - Frontend: http://localhost:5173
echo   - API Docs: http://localhost:8000/docs

pause
