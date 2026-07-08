#!/bin/bash

# Quick setup and run script for Echo Maze AI Training
# Runs on M5 MacBook Pro 16GB

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "🎮 Echo Maze AI Training Setup"
echo "=============================="
echo ""

# Check Python
echo "✓ Checking Python..."
if ! command -v python3 &> /dev/null; then
    echo "✗ Python 3 not found. Please install Python 3.9+"
    exit 1
fi
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "  Python version: $PYTHON_VERSION"

# Check and install dependencies
echo ""
echo "✓ Checking dependencies..."
MISSING_PACKAGES=()

for package in torch numpy flask psutil; do
    if ! python3 -c "import $package" 2>/dev/null; then
        MISSING_PACKAGES+=("$package")
    fi
done

if [ ${#MISSING_PACKAGES[@]} -gt 0 ]; then
    echo "  Installing missing packages: ${MISSING_PACKAGES[@]}"
    python3 -m pip install -q "${MISSING_PACKAGES[@]}"
else
    echo "  All dependencies installed ✓"
fi

echo ""
echo "📁 Project structure:"
echo "   Root: $PROJECT_ROOT"
echo "   Training: $SCRIPT_DIR"

echo ""
echo "🚀 Ready to start training!"
echo ""
echo "NEXT STEPS:"
echo "==========="
echo ""
echo "1️⃣  START TRAINING SERVER (Terminal 1):"
echo "   cd $SCRIPT_DIR"
echo "   ./start_training_server.sh"
echo ""
echo "2️⃣  START WEB SERVER (Terminal 2):"
echo "   cd $PROJECT_ROOT"
echo "   python3 -m http.server 8000"
echo ""
echo "3️⃣  OPEN BROWSER & TRAIN:"
echo "   http://localhost:8000/EchoMazeWeb/index.html"
echo "   Press 'T' or click 'Train AI (Hard)'"
echo "   Click 'START TRAINING' and watch progress!"
echo ""
echo "4️⃣  AFTER TRAINING (auto-integrated):"
echo "   Press '3' or click 'Watch AI (Hard)' to see it play"
echo ""
echo "Estimated training time: 15-20 minutes on M5"
echo ""
