from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
from typing import Dict, List, Tuple

import numpy as np
import torch
from torch.utils.data import DataLoader, TensorDataset

from ai_training.echo_maze_env import ACTION_NAMES, ACTION_TO_INDEX, EchoMazeEnv, expert_action, state_to_features
from ai_training.policy_model import FeatureTransformerPolicy, PolicyConfig


def generate_dataset(path: Path, episodes: int, max_steps: int, seed: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    rows_written = 0
    with path.open("w", encoding="utf-8") as handle:
        for episode in range(episodes):
            env = EchoMazeEnv(difficulty="HARD", seed=rng.randint(0, 1_000_000))
            for _ in range(max_steps):
                state = env.get_structured_state()
                action = expert_action(env)
                row = {
                    "features": state_to_features(state),
                    "action": action,
                    "state": compact_state_for_sft(state),
                }
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                rows_written += 1
                env.step(action)
                if env.game_over:
                    break
            print(f"episode={episode + 1}/{episodes} frames={env.frame} score={env.score} energy={env.energy:.1f}")
    print(f"wrote {rows_written} samples to {path}")


def compact_state_for_sft(state: Dict) -> Dict:
    result = {
        "energy": round(state["playerEnergy"], 1),
        "score": state["score"],
        "shootCooldown": state["shootCooldown"],
        "dashCooldown": state["dashCooldown"],
        "cellWalls": state["cellWalls"],
        "openDirections": state["openDirections"],
        "enemies": [
            {
                "dx": round(enemy["rel"][0], 1),
                "dy": round(enemy["rel"][1], 1),
                "dist": round(enemy["dist"], 1),
                "hp": enemy["hp"],
            }
            for enemy in state["enemies"][:4]
        ],
        "items": [
            {"dx": round(item["rel"][0], 1), "dy": round(item["rel"][1], 1), "dist": round(item["dist"], 1)}
            for item in state["nearbyItems"][:3]
        ],
    }
    if state.get("goalPos"):
        goal_pos = state["goalPos"]
        player_pos = state.get("playerPos", [0, 0])
        result["goal"] = {
            "dx": round(goal_pos[0] - player_pos[0], 1),
            "dy": round(goal_pos[1] - player_pos[1], 1),
        }
    return result


def load_dataset(path: Path) -> Tuple[np.ndarray, np.ndarray]:
    features: List[List[float]] = []
    labels: List[int] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            action = row["action"]
            if action not in ACTION_TO_INDEX:
                continue
            features.append(row["features"])
            labels.append(ACTION_TO_INDEX[action])
    if not features:
        raise RuntimeError(f"No training rows found in {path}")
    return np.asarray(features, dtype=np.float32), np.asarray(labels, dtype=np.int64)


def split_dataset(x: np.ndarray, y: np.ndarray, seed: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    indices = np.arange(len(x))
    rng.shuffle(indices)
    split = max(1, int(len(indices) * 0.9))
    train_idx, val_idx = indices[:split], indices[split:]
    return x[train_idx], y[train_idx], x[val_idx], y[val_idx]


def train_model(args: argparse.Namespace) -> None:
    x, y = load_dataset(Path(args.dataset))
    x_train, y_train, x_val, y_val = split_dataset(x, y, args.seed)

    mean = x_train.mean(axis=0, keepdims=True)
    std = x_train.std(axis=0, keepdims=True)
    std[std < 1e-4] = 1.0
    x_train = (x_train - mean) / std
    x_val = (x_val - mean) / std

    device = torch.device("cpu")
    model = FeatureTransformerPolicy(
        PolicyConfig(
            feature_dim=x_train.shape[1],
            action_names=ACTION_NAMES,
            d_model=args.hidden,
            layers=args.layers,
            heads=args.heads,
            dropout=args.dropout,
        )
    ).to(device)

    class_counts = np.bincount(y_train, minlength=len(ACTION_NAMES)).astype(np.float32)
    class_weights = class_counts.sum() / np.maximum(class_counts, 1.0)
    class_weights = class_weights / class_weights.mean()
    criterion = torch.nn.CrossEntropyLoss(weight=torch.tensor(class_weights, dtype=torch.float32, device=device))
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)

    train_ds = TensorDataset(torch.from_numpy(x_train), torch.from_numpy(y_train))
    val_x = torch.from_numpy(x_val).to(device)
    val_y = torch.from_numpy(y_val).to(device)
    loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True)

    for epoch in range(args.epochs):
        model.train()
        total_loss = 0.0
        total = 0
        correct = 0
        for batch_x, batch_y in loader:
            batch_x = batch_x.to(device)
            batch_y = batch_y.to(device)
            logits = model(batch_x)
            loss = criterion(logits, batch_y)
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()

            total_loss += float(loss.item()) * len(batch_x)
            pred = logits.argmax(dim=-1)
            correct += int((pred == batch_y).sum().item())
            total += len(batch_x)

        model.eval()
        with torch.no_grad():
            val_logits = model(val_x)
            val_loss = criterion(val_logits, val_y).item() if len(val_y) else 0.0
            val_acc = float((val_logits.argmax(dim=-1) == val_y).float().mean().item()) if len(val_y) else 0.0
        print(
            f"epoch={epoch + 1}/{args.epochs} "
            f"train_loss={total_loss / max(total, 1):.4f} train_acc={correct / max(total, 1):.3f} "
            f"val_loss={val_loss:.4f} val_acc={val_acc:.3f}"
        )

    checkpoint = {
        "model": model.state_dict(),
        "feature_dim": x_train.shape[1],
        "action_names": ACTION_NAMES,
        "mean": mean.squeeze(0).astype(np.float32),
        "std": std.squeeze(0).astype(np.float32),
        "d_model": args.hidden,
        "layers": args.layers,
        "heads": args.heads,
        "dropout": args.dropout,
    }
    model_out = Path(args.model_out)
    model_out.parent.mkdir(parents=True, exist_ok=True)
    torch.save(checkpoint, model_out)
    print(f"saved model to {model_out}")


def export_sft(dataset: Path, output: Path, limit: int) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with dataset.open("r", encoding="utf-8") as src, output.open("w", encoding="utf-8") as dst:
        for line in src:
            row = json.loads(line)
            prompt = (
                "你是 Echo Maze hard 难度自动玩家。"
                "根据 JSON 状态只输出一个动作，动作集合为 "
                f"{ACTION_NAMES}。\n状态: {json.dumps(row['state'], ensure_ascii=False)}"
            )
            dst.write(
                json.dumps(
                    {
                        "messages": [
                            {"role": "system", "content": "你负责在 Echo Maze hard 难度中生存。"},
                            {"role": "user", "content": prompt},
                            {"role": "assistant", "content": f"ACTION: {row['action']}"},
                        ]
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            count += 1
            if limit and count >= limit:
                break
    print(f"exported {count} SFT rows to {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate hard-mode data and train the Echo Maze local policy.")
    parser.add_argument("--dataset", default="ai_training/data/hard_expert.jsonl")
    parser.add_argument("--model-out", default="trained_models/echo_maze_hard_policy.pt")
    parser.add_argument("--episodes", type=int, default=40)
    parser.add_argument("--max-steps", type=int, default=700)
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--hidden", type=int, default=64)
    parser.add_argument("--layers", type=int, default=2)
    parser.add_argument("--heads", type=int, default=4)
    parser.add_argument("--dropout", type=float, default=0.1)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--skip-generate", action="store_true")
    parser.add_argument("--skip-train", action="store_true")
    parser.add_argument("--sft-out", default="ai_training/data/hard_sft.jsonl")
    parser.add_argument("--sft-limit", type=int, default=5000)
    args = parser.parse_args()

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)

    dataset = Path(args.dataset)
    if not args.skip_generate:
        generate_dataset(dataset, args.episodes, args.max_steps, args.seed)
    if not args.skip_train:
        train_model(args)
    export_sft(dataset, Path(args.sft_out), args.sft_limit)


if __name__ == "__main__":
    main()

