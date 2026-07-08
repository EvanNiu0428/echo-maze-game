# Echo Maze AI Training Guide

## Overview

This guide explains how to train a local AI model to autoplay Echo Maze on Hard difficulty using your M5 MacBook Pro 16GB.

## Game Summary

**Echo Maze** is a 2D procedural maze game with procedural generation using DFS algorithm. The game features:

### Core Mechanics
- **Movement** (W/A/S/D): Costs 0.02 energy per frame
- **Ping** (Space): Costs 15 energy, reveals 600-unit radius
- **Sprint** (Shift): Costs 30 energy, dashes 80 pixels, 60-frame cooldown
- **Shoot** (N): Fires in last movement direction, bounces 6 times max
- **Enemies**: Hard mode has speed 2.0, trigger distance 600, 2-4 per chunk
- **Energy Management**: Depleting energy = game over

### Hard Difficulty Settings
```
- Enemy Speed: 2.0
- Enemy Trigger Distance: 600
- Max Player Speed: 2.8
- Visibility Fade Rate: 0.96 per frame
- Movement Energy Cost: 0.02 per frame
- Enemies per Chunk: 2-4
- Energy Recovery (kill): +10
- Energy Recovery (item): +40
```

## Training System

### Architecture

The training system consists of:

1. **Training Backend** (`train_server.py` on :9999)
   - Receives training requests from web UI
   - Spawns training process (`train_policy.py`)
   - Spawns evaluation process (`evaluate_policy.py`)
   - Starts policy server (`serve_policy.py` on :8765)

2. **Game UI** (Canvas menu in `game.js`)
   - Main menu → T. Train AI (Hard)
   - Shows training progress, ETA, and logs
   - Auto-integrates model when complete

3. **Policy Model** (Tiny Transformer in `policy_model.py`)
   - Input: Game state features (25 features)
   - Output: 8 actions [up, down, left, right, ping, shoot, dash, idle]
   - Trained via supervised learning on expert trajectories

### Quick Start

#### Step 1: Install Dependencies
```bash
cd /Users/evan/Desktop/JD-DT/EchoMazeWeb

# Install Python dependencies (if not already installed)
pip3 install torch numpy flask psutil requests

# Optional: Install for faster evaluation
pip3 install tqdm
```

#### Step 2: Start Training Server
```bash
# Make script executable
chmod +x start_training_server.sh

# Start server
./start_training_server.sh
```

You should see:
```
🚀 Starting Echo Maze Training Server...
   Training API: http://127.0.0.1:9999
   Policy API:   http://127.0.0.1:8765
```

#### Step 3: Start Game & Train
```bash
# In another terminal, start a simple HTTP server
cd /Users/evan/Desktop/JD-DT
python3 -m http.server 8000

# Open browser to http://localhost:8000/EchoMazeWeb/index.html
```

#### Step 4: Train via Web UI
1. Press **T** or click **"T. Train AI (Hard)"**
2. Click **"🚀 START TRAINING"**
3. Watch progress in real-time:
   - Progress bar shows training completion
   - Live logs show training metrics
   - Estimated time: **15-20 minutes** for M5 with default config

#### Step 5: Use Trained Model
After training completes:
1. Click **"🎮 Watch AI (Hard)"** to see AI play
2. Or press **3** from main menu
3. AI will use the newly trained policy model

### Configuration

Default training config (optimized for M5 16GB):
```javascript
episodes: 35      // Expert trajectories to generate
maxSteps: 650     // Steps per episode
epochs: 20        // Training epochs
```

To modify, in game menu TRAIN state before starting:
```javascript
// In future UI update
this.trainingConfig = { episodes: 50, maxSteps: 800, epochs: 25 }
```

For faster testing (smoke test):
```bash
python3 -m ai_training.train_policy --episodes 8 --max-steps 300 --epochs 3
```

### Training Timeline (M5 MacBook Pro 16GB)

| Stage | Time | Details |
|-------|------|---------|
| Dataset Generation | 3-4 min | 35 episodes × 650 steps |
| Model Training | 8-10 min | 20 epochs on dataset |
| Model Evaluation | 2-3 min | 8 episodes × 600 steps |
| Policy Server Startup | 1-2 min | Server initialization |
| **Total** | **15-20 min** | Conservative estimate |

### Monitor Training

#### Browser Console
```javascript
// Watch real-time progress
game.trainingState    // 'training' | 'evaluating' | 'done'
game.trainingProgress // 0.0 to 1.0
game.trainingLogs     // Latest 5 log lines
```

#### Terminal Output
```bash
# Training logs appear in server terminal
[TRAIN] episode=1/35 frames=612 score=2840 energy=12.3
[TRAIN] epoch=1/20 train_loss=0.2345 train_acc=0.923 val_loss=0.2156 val_acc=0.931
[EVAL] episode=1/8 frames=450 score=1950 energy=35.2
[EVAL] episode=8/8 frames=520 score=2340 energy=28.1
✓ Model integrated and ready to use!
```

### Troubleshooting

**Training server won't start**
```bash
# Check if port 9999 is already in use
lsof -i :9999
# Kill existing process
kill -9 <PID>
```

**Policy server fails to start**
```bash
# Check port 8765
lsof -i :8765
# May need to wait 30 seconds between training runs
```

**Training hangs or is very slow**
- Close other applications to free RAM
- Check Activity Monitor for CPU usage
- M5 should maintain 70-80% CPU utilization during training

**Model not integrating after training**
- Check browser console for errors
- Verify policy server is running: `curl http://127.0.0.1:8765/health`
- Try restarting game/training server

### Advanced Options

#### Manual Training (without web UI)
```bash
cd /Users/evan/Desktop/JD-DT/EchoMazeWeb

# Generate dataset and train
python3 -m ai_training.train_policy \
  --episodes 35 \
  --max-steps 650 \
  --epochs 20

# Evaluate model
python3 -m ai_training.evaluate_policy \
  --episodes 12 \
  --max-steps 900

# Start serving policy
python3 -m ai_training.serve_policy
```

#### Export SFT Data (for fine-tuning)
```bash
# SFT data automatically generated as hard_sft.jsonl
# Use for fine-tuning LLM like Qwen2.5-0.5B

# View sample:
head ai_training/data/hard_sft.jsonl | jq .
```

### File Structure

```
EchoMazeWeb/
├── game.js                     # Main game (now with TRAIN menu)
├── ai_training/
│   ├── train_server.py         # Backend training service (NEW)
│   ├── train_policy.py         # Expert dataset + training
│   ├── evaluate_policy.py      # Model evaluation
│   ├── serve_policy.py         # Policy HTTP server
│   ├── echo_maze_env.py        # Python game simulation
│   ├── policy_model.py         # Tiny Transformer model
│   ├── data/
│   │   ├── hard_expert.jsonl   # Expert trajectories
│   │   └── hard_sft.jsonl      # SFT chat format data
│   └── trained_models/
│       └── echo_maze_hard_policy.pt
├── start_training_server.sh    # Launcher script (NEW)
└── index.html
```

### Expected Performance

After training completes:

- **Survival Duration**: 400-600+ frames (Good) → 700-1000+ frames (Expert)
- **Policy Accuracy**: 92-95% on validation set
- **Game Score**: 2000-4000 in typical run
- **Energy Management**: Balanced between offensive and defensive play

### Next Steps

1. ✓ Train model on Hard difficulty
2. Watch AI play and analyze behavior
3. Optional: Fine-tune with LLM for improved strategy
4. Optional: Train on Easy/Normal for comparison

---

**Questions?** Check logs in browser console or terminal output.
