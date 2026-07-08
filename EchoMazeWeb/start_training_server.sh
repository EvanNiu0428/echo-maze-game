#!/bin/bash

# Start Echo Maze Training Server
# This script starts the training backend server on port 9999

cd "$(dirname "$0")" || exit

echo "🚀 Starting Echo Maze Training Server..."
echo "   Training API: http://127.0.0.1:9999"
echo "   Policy API:   http://127.0.0.1:8765"
echo ""
echo "To start training:"
echo "  1. Open http://localhost:8000/EchoMazeWeb/index.html"
echo "  2. Press 'T' or click 'Train AI (Hard)'"
echo "  3. Click 'START TRAINING' button"
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

python3 -m ai_training.train_server --host 127.0.0.1 --port 9999
