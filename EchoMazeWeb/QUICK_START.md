# Echo Maze AI Training - Quick Reference

## 🎯 30-Second Summary

Echo Maze is a 2D maze game. You can now **train a local AI to play it automatically** in 15-20 minutes on your M5 MacBook Pro.

**Default Setup:**
- 35 expert episodes → 650 steps each = 22,750 training samples
- 20 epochs of training on tiny Transformer model
- Result: 92-95% validation accuracy
- Time: ~15-20 minutes

## 🚀 How to Train (3 Steps)

### Step 1: Setup (One-time, 2 minutes)
```bash
cd /Users/evan/Desktop/JD-DT/EchoMazeWeb
chmod +x setup.sh
./setup.sh
```

### Step 2: Start Services (2 terminals)

**Terminal 1:**
```bash
cd /Users/evan/Desktop/JD-DT/EchoMazeWeb
chmod +x start_training_server.sh
./start_training_server.sh
```

**Terminal 2:**
```bash
cd /Users/evan/Desktop/JD-DT
python3 -m http.server 8000
```

### Step 3: Train in Browser
1. Open: http://localhost:8000/EchoMazeWeb/index.html
2. Press **T** key (or click "T. Train AI (Hard)" button)
3. Click **"🚀 START TRAINING"** button
4. Watch progress bar for 15-20 minutes
5. See model automatically integrate!

## 📊 Real-time Monitoring

### Browser
```javascript
// In console (F12):
game.trainingState       // Current state
game.trainingProgress    // 0.0 to 1.0
game.trainingLogs        // Latest logs
game.trainingElapsedTime // Time elapsed (seconds)
```

### Terminal
```bash
# Training server terminal shows:
[TRAIN] episode=1/35 frames=612 score=2840
[TRAIN] epoch=1/20 train_loss=0.2345 train_acc=0.923
[EVAL] episode=1/8 frames=450 score=1950
```

## 🎮 Use Trained Model

After training (or skip step 3):
1. Press **3** key (or click "3. Watch AI (Hard)")
2. Watch AI autoplay using trained model
3. Model runs on policy server (:8765)

## ⏱️ Timeline Breakdown

```
Setup Check:           < 1 min
Start Servers:         1-2 min
─────────────────────────────
Dataset Generation:    3-4 min   (35 episodes × 650 steps)
Model Training:        8-10 min  (20 epochs)
Model Evaluation:      2-3 min   (8 test episodes)
Policy Server Start:   1-2 min   (integration)
─────────────────────────────
Total Training:        15-20 min
Ready to Watch AI:     20-22 min from start
```

## 🔧 Troubleshooting

| Problem | Solution |
|---------|----------|
| Setup.sh fails | Run: `pip3 install torch numpy flask psutil` |
| Training server won't start | Check: `lsof -i :9999`, kill if needed |
| Policy server fails | Wait 30 sec between trainings, restart servers |
| Browser can't connect | Check all 3 servers running (8000, 8765, 9999) |
| Training very slow | Close apps, check Activity Monitor (should see 70%+ CPU) |

## 📁 Important Files

```
start_training_server.sh    ← RUN THIS FIRST
setup.sh                    ← Run once for setup
ai_training/train_server.py ← Backend service
game.js                     ← Game with training UI
```

## 🎯 What Gets Trained

**Input (25 features):**
- Player energy, position
- Nearby enemies (distance, HP, direction)
- Nearby walls (4 directions)
- Items nearby
- Cooldowns (shoot, dash)

**Output (8 actions):**
- Move: up, down, left, right
- Special: ping, shoot, dash
- Idle: do nothing

**Model:** Tiny Transformer (1.5M params, ~10MB)

## 📈 Expected Performance

After training:

| Metric | Value |
|--------|-------|
| Validation Accuracy | 92-95% |
| Training Loss | 0.20-0.25 |
| Avg Game Length | 400-600 frames |
| Good Runs | 700-900+ frames |
| Typical Score | 2000-4000 |

## 🔄 Training Data

- **Expert: 20,000+ samples** (35 × 650 steps)
- **Format**: State features + action labels
- **Stored**: `ai_training/data/hard_expert.jsonl`
- **SFT Export**: `ai_training/data/hard_sft.jsonl`

## 🌐 Service Ports

| Port | Service | Purpose |
|------|---------|---------|
| 8000 | Web Server | Game UI |
| 8765 | Policy Server | AI decisions |
| 9999 | Training Server | Training control |

## 💡 Advanced Options

### Manual Training (no web UI)
```bash
cd /Users/evan/Desktop/JD-DT/EchoMazeWeb

# Generate and train
python3 -m ai_training.train_policy \
  --episodes 35 \
  --max-steps 650 \
  --epochs 20

# Evaluate
python3 -m ai_training.evaluate_policy

# Serve
python3 -m ai_training.serve_policy
```

### Modify Training Config (in code)
Edit `game.js` line ~209:
```javascript
this.trainingConfig = {
  episodes: 35,      // More = better, slower
  maxSteps: 650,     // Steps per episode
  epochs: 20         // Training passes
};
```

### Faster Smoke Test
```bash
python3 -m ai_training.train_policy --episodes 5 --max-steps 200 --epochs 3
```

## ✅ Checklist Before Starting

- [ ] Python 3 installed (`python3 --version`)
- [ ] PyTorch installed (`python3 -c "import torch"`)
- [ ] Flask installed (`python3 -c "import flask"`)
- [ ] At least 1GB free disk space
- [ ] At least 30% RAM available
- [ ] No other heavy apps running
- [ ] M5 CPU accessible (no thermal issues)

## 📚 Full Documentation

- [README_TRAINING.md](README_TRAINING.md) - Complete guide
- [TRAINING_GUIDE.md](TRAINING_GUIDE.md) - Deep dive
- [GAMEPLAY_SUMMARY.md](GAMEPLAY_SUMMARY.md) - Game mechanics
- [AI_GUIDE.md](AI_GUIDE.md) - AI architecture

## 🎓 What This Teaches

1. **Neural Network Training**: Supervised learning on game data
2. **Transformer Models**: Attention-based architecture
3. **Policy Distillation**: Learning from expert demonstrations
4. **Model Serving**: HTTP API with real-time inference
5. **Full-stack**: Web UI + backend integration

## 🚀 Ready?

```bash
cd /Users/evan/Desktop/JD-DT/EchoMazeWeb
./setup.sh
./start_training_server.sh
```

Then open browser to: **http://localhost:8000/EchoMazeWeb/index.html**

Press **T** to train!

---

**Questions?** Check the terminal output for detailed logs during training.
