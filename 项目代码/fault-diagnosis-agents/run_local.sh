#!/bin/bash

# Industrial Fault Diagnosis System - Local Run Script

echo "🏭 Industrial Fault Diagnosis System - Local Setup"
echo "=================================================="

# Check Python version
python_version=$(python --version 2>&1)
echo "Python version: $python_version"

# Create virtual environment if not exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Create .env if not exists
if [ ! -f ".env" ]; then
    echo "Creating .env file from .env.example..."
    cp .env.example .env
fi

# Create data directory
mkdir -p data
mkdir -p logs

echo ""
echo "✅ Setup complete!"
echo ""
echo "To start the application:"
echo "1. Start API server:"
echo "   python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload"
echo ""
echo "2. Start PostgreSQL if it is not running:"
echo "   docker compose up -d db"
echo ""
echo "3. Start Frontend (in another terminal):"
echo "   cd web && npm install && npm run dev"
echo ""
echo "Then visit:"
echo "  - Frontend: http://localhost:5173"
echo "  - API Docs: http://localhost:8000/docs"
