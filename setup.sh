#!/bin/bash

# Collection Management System - Setup Script

echo "🚀 Setting up Collection Management System..."

# Create virtual environment
echo "📦 Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "🔌 Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "⬆️  Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "📥 Installing dependencies..."
pip install -r requirements.txt

echo "✅ Setup complete!"
echo ""
echo "To activate the virtual environment, run:"
echo "  source venv/bin/activate"
echo ""
echo "To start the backend server:"
echo "  cd backend && python main.py"
echo ""
echo "To start the web app (in a new terminal):"
echo "  cd web_app && streamlit run app.py"
