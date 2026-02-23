#!/bin/bash
# Quick start script for RAG Q&A System
# Usage: bash start.sh

set -e

echo "🚀 RAG Q&A System - Quick Start"
echo "================================"

# Check Python version
python_version=$(python --version 2>&1 | awk '{print $2}')
echo "✓ Python version: $python_version"

# Create virtual environment if not exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python -m venv venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "📚 Installing dependencies..."
pip install -q -r requirements.txt

# Check for .env file
if [ ! -f ".env" ]; then
    echo "⚠️  .env file not found!"
    echo "Please copy .env.example to .env and add your OPENAI_API_KEY"
    echo "  cp .env.example .env"
    echo "  nano .env"
    exit 1
fi

# Download embedding model
echo "🤖 Downloading embedding model (one-time)..."
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')" 2>&1 | grep -v "Downloading" || true

# Start server
echo ""
echo "✅ Everything ready!"
echo ""
echo "🌐 Starting server on http://localhost:8000"
echo "📚 API docs available at http://localhost:8000/api/docs"
echo ""
echo "Press Ctrl+C to stop"
echo ""

python -m app.main
