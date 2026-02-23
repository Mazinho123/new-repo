@echo off
REM Quick start script for RAG Q&A System (Windows)
REM Usage: start.cmd

echo.
echo 🚀 RAG Q&A System - Quick Start
echo ================================

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python not found. Please install Python 3.10+
    exit /b 1
)

REM Create virtual environment if not exists
if not exist "venv" (
    echo 📦 Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
echo 🔧 Activating virtual environment...
call venv\Scripts\activate.bat

REM Install dependencies
echo 📚 Installing dependencies...
pip install -q -r requirements.txt

REM Check for .env file
if not exist ".env" (
    echo.
    echo ⚠️  .env file not found!
    echo Please copy .env.example to .env and add your OPENAI_API_KEY
    echo   copy .env.example .env
    echo   notepad .env
    exit /b 1
)

REM Download embedding model
echo 🤖 Downloading embedding model (one-time)...
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')" 2>&1 | findstr /v "Downloading" >nul

echo.
echo ✅ Everything ready!
echo.
echo 🌐 Starting server on http://localhost:8000
echo 📚 API docs available at http://localhost:8000/api/docs
echo.
echo Press Ctrl+C to stop
echo.

python -m app.main
