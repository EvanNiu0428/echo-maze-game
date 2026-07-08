from __future__ import annotations

import argparse
from pathlib import Path
import random

import torch

from ai_training.echo_maze_env import EchoMazeEnv, expert_action, state_to_features
from ai_training.policy_model import build_model_from_checkpoint


def model_action(model, mean, std, action_names, state):
    features = torch.tensor(state_to_features(state), dtype=torch.float32)
    features = (features - mean) / std
    with torch.no_grad():
        logits = model(features.unsqueeze(0)).squeeze(0)
    return action_names[int(torch.argmax(logits).item())]


def run_episode(policy, seed, max_steps):
    env = EchoMazeEnv(difficulty="HARD", seed=seed)
    for _ in range(max_steps):
        state = env.get_structured_state()
        action = policy(env, state)
        env.step(action)
        if env.game_over or env.won:
            break
    return env.frame, env.score, env.energy


def main():
    parser = argparse.ArgumentParser(description="Evaluate Echo Maze policies in the local hard simulator.")
    parser.add_argument("--model", default="trained_models/echo_maze_hard_policy.pt")
    parser.add_argument("--episodes", type=int, default=12)
    parser.add_argument("--max-steps", type=int, default=900)
    parser.add_argument("--seed", type=int, default=101)
    parser.add_argument("--expert", action="store_true")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    seeds = [rng.randint(0, 1_000_000) for _ in range(args.episodes)]

    if args.expert:
        policy = lambda env, state: expert_action(env)
        name = "expert"
    else:
        checkpoint = torch.load(Path(args.model), map_location="cpu", weights_only=False)
        model = build_model_from_checkpoint(checkpoint)
        mean = torch.tensor(checkpoint["mean"], dtype=torch.float32)
        std = torch.tensor(checkpoint["std"], dtype=torch.float32)
        action_names = checkpoint["action_names"]
        policy = lambda env, state: model_action(model, mean, std, action_names, state)
        name = str(args.model)

    frames = []
    scores = []
    for index, seed in enumerate(seeds, start=1):
        frame_count, score, energy = run_episode(policy, seed, args.max_steps)
        frames.append(frame_count)
        scores.append(score)
        print(f"episode={index}/{args.episodes} frames={frame_count} score={score} energy={energy:.1f}")

    print(
        f"policy={name} avg_frames={sum(frames) / len(frames):.1f} "
        f"avg_score={sum(scores) / len(scores):.1f} max_frames={max(frames)}"
    )


if __name__ == "__main__":
    main()

