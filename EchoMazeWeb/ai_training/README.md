# Echo Maze hard AI training

This folder trains a local hard-mode autoplayer for the actual browser code in this repo.

## What is trained

- `echo_maze_env.py` mirrors the current JavaScript mechanics: chunked DFS maze generation, hard enemy speed/spawn settings, BFS enemy chasing, energy, ping, dash, bullets, items, and collision.
- `train_policy.py` generates expert trajectories on hard difficulty, trains a tiny transformer policy on state features, and also exports `hard_sft.jsonl` for later Qwen/Gemma instruction tuning.
- `serve_policy.py` exposes the trained policy at `http://127.0.0.1:8765/decide` so the browser can use it.

## Recommended local run

For a 16GB MacBook, start with the configuration used for the checked-in model:

```bash
python3 -m ai_training.train_policy --episodes 35 --max-steps 650 --epochs 20
python3 -m ai_training.evaluate_policy --episodes 12 --max-steps 900
python3 -m ai_training.serve_policy
```

Then open `index.html` and choose `3. Watch AI (Hard)`.

## Faster smoke test

```bash
python3 -m ai_training.train_policy --episodes 8 --max-steps 300 --epochs 3
python3 -m ai_training.serve_policy
```

## Optional LLM fine-tuning data

The trainer writes `ai_training/data/hard_sft.jsonl` in chat format. That file can be used later to fine-tune a cached small model such as `Qwen2.5-0.5B-Instruct` with LoRA/MLX when Metal training is available.
