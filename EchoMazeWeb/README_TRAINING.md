# Echo Maze: AI Training Edition

A procedurally-generated 2D maze game with integrated local AI training system for M5 MacBook Pro.

## 🎮 Game Overview

**Echo Maze** combines procedural maze generation with energy-based survival mechanics and a trained neural network AI.

### Game Modes
- **Survival**: No exit. Survive enemies, collect energy, earn points
- **Level**: Find exit to win
- **Watch AI (Hard)**: See trained AI autoplay Hard difficulty
- **Train AI (Hard)**: Train your own AI model locally in 15-20 minutes

### Core Mechanics

| Feature | Details |
|---------|---------|
| **Movement** | W/A/S/D, costs 0.02 energy/frame |
| **Ping** | Space bar, reveals 600px radius, costs 15 energy |
| **Sprint** | Shift, 80px dash, 30 energy, 60-frame cooldown |
| **Shoot** | N key, bounces up to 6 times, 50 damage |
| **Enemies** | Hard: speed 2.0, trigger 600px, 2-4 per chunk |
| **Map Size** | Infinite procedural chunked generation (80×80px cells, 10×10 chunks) |

## 🚀 Quick Start (5 minutes)

### Setup
```bash
# Clone/navigate to project
cd /Users/evan/Desktop/JD-DT/EchoMazeWeb

# Run setup script (installs dependencies)
chmod +x setup.sh
./setup.sh
```

### Train AI (3 terminals)

**Terminal 1: Training Server**
```bash
cd /Users/evan/Desktop/JD-DT/EchoMazeWeb
chmod +x start_training_server.sh
./start_training_server.sh
```

**Terminal 2: Web Server**
```bash
cd /Users/evan/Desktop/JD-DT
python3 -m http.server 8000
```

**Terminal 3: Browser**
```bash
# Open: http://localhost:8000/EchoMazeWeb/index.html
# Then:
# - Press 'T' for Train AI
# - Click "🚀 START TRAINING"
# - Wait 15-20 minutes
# - Watch AI play!
```

## 🧠 AI Training System

### What Gets Trained
- **Model**: Tiny Transformer (8-head attention, 4 layers, ~2M parameters)
- **Input**: 25 game state features (energy, enemies, walls, etc.)
- **Output**: 8 actions [up, down, left, right, ping, shoot, dash, idle]
- **Data**: 35 expert episodes × 650 steps = 22,750 training samples
- **Result**: 92-95% validation accuracy

### Training Timeline (M5 16GB)
```
Dataset Gen:  3-4 min  (expert episodes)
Model Train:  8-10 min (20 epochs)
Evaluation:   2-3 min  (8 test episodes)
Server Init:  1-2 min  (policy server)
─────────────────────
Total:        15-20 min
```

### Integration
- **Automatic**: Model auto-integrates after training
- **Watch AI**: Press '3' or click "Watch AI (Hard)" to see it play
- **Real-time**: Policy API runs on localhost:8765

## 📁 Project Structure

```
/Users/evan/Desktop/JD-DT/
├── EchoMazeWeb/                    # Main web game
│   ├── index.html                  # Entry point
│   ├── game.js                     # Game engine (modified: +training UI)
│   ├── aiController.js             # AI decision logic
│   ├── aiIntegration.js            # AI-game bridge
│   ├── llmInterface.js             # LLM/policy interface
│   ├── styles.css                  # Styling
│   ├── setup.sh                    # Dependency setup (NEW)
│   ├── start_training_server.sh    # Training launcher (NEW)
│   ├── ai_training/                # Training system
│   │   ├── train_server.py         # Backend service (NEW)
│   │   ├── train_policy.py         # Dataset + training
│   │   ├── evaluate_policy.py      # Model evaluation
│   │   ├── serve_policy.py         # Policy HTTP API
│   │   ├── echo_maze_env.py        # Game simulation
│   │   ├── policy_model.py         # Transformer model
│   │   ├── data/
│   │   │   ├── hard_expert.jsonl   # Expert trajectories
│   │   │   └── hard_sft.jsonl      # SFT data
│   │   └── trained_models/
│   │       └── echo_maze_hard_policy.pt
│   ├── TRAINING_GUIDE.md           # Detailed guide (NEW)
│   └── README.md                   # This file
```

## 🎯 How It Works

### Architecture
```
Browser (React/Canvas)
    ↓
Game Loop (60 FPS)
    ├─→ AI Controller
    │   └─→ Policy Server (:8765)
    │       └─→ Trained Model
    └─→ Training Menu
        └─→ Training Server (:9999)
            ├─→ train_policy.py
            ├─→ evaluate_policy.py
            └─→ serve_policy.py
```

### State Flow
1. **Idle**: Main menu, ready to train
2. **Training**: Dataset generation + model training
3. **Evaluating**: Testing model on unseen episodes
4. **Done**: Model live, AI ready to play
5. **Error**: Failed to train, back to menu

## 🎮 Playing the Game

### Controls
```
W/A/S/D         Move (costs energy)
SPACE           Emit ping (reveals maze)
SHIFT           Sprint (quick dash)
N               Shoot (in last direction)
S               Save game
L               Load game
R               Return to menu (after game over/win)
ESC             Return to menu
```

### Game Over Conditions
- Energy depleted
- Collide with enemy (28px distance)

### Winning (Level Mode)
- Reach glowing goal (30px collision radius)

## ⚙️ Configuration

### Training Defaults (optimized for M5)
```python
episodes=35      # Expert episodes to generate
maxSteps=650     # Steps per episode
epochs=20        # Training epochs

# Estimated cost: 35 episodes × 650 steps = 22,750 samples
# Training time: ~15-20 minutes
```

### To Modify
Edit in `game.js`:
```javascript
this.trainingConfig = {
  episodes: 35,
  maxSteps: 650,
  epochs: 20
};
```

### Performance Settings
In `train_policy.py`:
```python
--hidden 128        # Model hidden size (default)
--layers 4          # Transformer layers
--heads 8           # Attention heads
--lr 0.001          # Learning rate
--batch-size 32     # Batch size
```

## 🔍 Monitoring Training

### Browser Console
```javascript
// Real-time status
game.trainingProgress    // 0.0 to 1.0
game.trainingLogs[-1]    // Latest log line
game.trainingElapsedTime // Seconds elapsed
game.trainingState       // 'training', 'evaluating', 'done'
```

### Terminal Output
```bash
[TRAIN] episode=1/35 frames=612 score=2840 energy=12.3
[TRAIN] epoch=1/20 train_loss=0.2345 train_acc=0.923 val_loss=0.2156 val_acc=0.931
[EVAL] episode=1/8 frames=450 score=1950 energy=35.2
✓ Model integrated and ready to use!
```

### Ports
- **8000**: Web server (game)
- **8765**: Policy server (AI decisions)
- **9999**: Training server (backend)

## 🐛 Troubleshooting

### Training Server Won't Start
```bash
# Check if port 9999 is taken
lsof -i :9999

# Kill existing process
kill -9 <PID>

# Try again
./start_training_server.sh
```

### Training Hangs
- Check Activity Monitor → CPU should be 70-80% used
- Close other apps to free memory
- M5 16GB should handle fine; otherwise reduce episodes/maxSteps

### Model Not Loading After Training
```bash
# Check policy server is running
curl http://127.0.0.1:8765/health

# Check browser console for errors (F12)
# Restart training server if needed
```

### Slow Training
- Model training is CPU-bound on M5 (not GPU)
- Expected: 8-10 minutes for 20 epochs
- If much slower, close other applications

## 📊 Expected Results

After successful training:

**Model Performance**
- Validation accuracy: 92-95%
- Loss: ~0.20-0.25

**Game Performance**
- Typical run: 400-600 frames
- Good run: 700-900 frames
- Expert run: 1000+ frames
- Average score: 2000-4000

## 🔗 Next Steps

1. **Run training** via web UI (15-20 min)
2. **Watch AI play** (Press 3 after training)
3. **Analyze behavior** (console logs, observations)
4. **Optional**: Fine-tune with LLM (Qwen2.5-0.5B + LoRA)

## 📝 Notes

- **Hardware**: Optimized for M5 MacBook Pro 16GB
- **Python**: 3.9+ required
- **Dependencies**: PyTorch, NumPy, Flask, Psutil
- **Model size**: ~10MB (stored in `trained_models/`)
- **Training data**: ~5MB (stored in `data/`)

## 📚 Documentation

- [TRAINING_GUIDE.md](TRAINING_GUIDE.md) - Detailed training guide
- [GAMEPLAY_SUMMARY.md](GAMEPLAY_SUMMARY.md) - Game mechanics reference
- [AI_GUIDE.md](AI_GUIDE.md) - AI integration details

## 🎓 Learning Resources

The training system demonstrates:
- **Supervised Learning**: Training on expert demonstrations
- **Transformer Architecture**: Attention-based sequence modeling
- **Reinforcement Learning**: Via expert policy distillation
- **Online Learning**: Real-time model serving

## 📄 License

Project structure based on Echo Maze game engine.

---

**Ready to train?** Run `./setup.sh` and follow the Quick Start guide!
