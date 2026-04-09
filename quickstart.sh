#!/bin/bash
# quickstart.sh — SafeCity AI one-command setup
# Run with: bash quickstart.sh

set -e

echo ""
echo "╔══════════════════════════════════════╗"
echo "║   SafeCity AI — Quick Start          ║"
echo "╚══════════════════════════════════════╝"
echo ""

# 1. Virtual environment
echo "▶  Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
echo "▶  Installing Python dependencies..."
pip install -q -r requirements.txt
echo "   Done."

# 3. Environment file
if [ ! -f .env ]; then
  cp .env.example .env
  echo "▶  Created .env from template (edit it to add credentials)"
else
  echo "▶  .env already exists — skipping"
fi

# 4. Run tests
echo ""
echo "▶  Running tests..."
python test_all.py
echo ""

# 5. Run demo simulation
echo "▶  Running demo simulation..."
python demo_simulation.py

# 6. Start backend
echo ""
echo "▶  Starting backend API on port 8000..."
echo "   Open another terminal and run: streamlit run dashboard/app.py"
echo ""
cd backend && python main.py
