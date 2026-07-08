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

# 4-frame history stacking
HISTORY_LENGTH = 4


def generate_dataset(path: Path, episodes: int, max_steps: int, seed: int) -> None:
    """生成训练数据，重点：成功到达终点的样本加倍，短命样本丢弃"""
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    
    warmup_episodes = max(1, episodes // 3)  # 前1/3用Easy难度热身
    hard_episodes = episodes - warmup_episodes
    rows_written = 0
    wins = 0

    with path.open("w", encoding="utf-8") as handle:
        # Phase 1: Easy warmup (learn basic navigation)
        for episode in range(warmup_episodes):
            env = EchoMazeEnv(difficulty="EASY", seed=rng.randint(0, 1_000_000))
            episode_rows = _run_episode(env, max_steps, episode)
            for row in episode_rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                rows_written += 1
            if env.won:
                wins += 1
                # 成功的翻倍写入（学到什么是"到达终点"）
                for row in episode_rows:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                    rows_written += 1
            print(f"warmup={episode+1}/{warmup_episodes} frames={env.frame} won={env.won} score={env.score}")

        # Phase 2: Hard episodes (real challenge)
        for episode in range(hard_episodes):
            env = EchoMazeEnv(difficulty="HARD", seed=rng.randint(0, 1_000_000))
            episode_rows = _run_episode(env, max_steps, episode)
            # 跳过出门即死的短命episode
            if env.frame < 20:
                print(f"hard={episode+1}/{hard_episodes} frames={env.frame} SKIPPED (too short)")
                continue
            for row in episode_rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                rows_written += 1
            if env.won:
                wins += 1
                # 成功到达终点的样本加倍（含金量最高的数据）
                for row in episode_rows:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                    rows_written += 1
            print(f"hard={episode+1}/{hard_episodes} frames={env.frame} won={env.won} score={env.score} energy={env.energy:.1f}")

    print(f"wrote {rows_written} samples ({wins} wins) to {path}")
    print(f"~{rows_written // HISTORY_LENGTH} sequences (4-frame stacks)")


def _run_episode(env: EchoMazeEnv, max_steps: int, episode_idx: int) -> List[Dict]:
    """运行一个回合，返回所有 (state, action) 样本"""
    rows: List[Dict] = []
    for _ in range(max_steps):
        state = env.get_structured_state()
        action = expert_action(env)
        rows.append({
            "features": state_to_features(state),
            "action": action,
        })
        env.step(action)
        if env.game_over or env.won:
            break
    return rows


def load_dataset(path: Path) -> Tuple[np.ndarray, np.ndarray]:
    """加载数据并堆叠4帧历史"""
    features: List[List[float]] = []
    labels: List[int] = []
    raw_features: List[List[float]] = []
    raw_labels: List[int] = []

    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            action = row["action"]
            if action not in ACTION_TO_INDEX:
                continue
            raw_features.append(row["features"])
            raw_labels.append(ACTION_TO_INDEX[action])

    if len(raw_features) < HISTORY_LENGTH:
        raise RuntimeError(f"Not enough training rows ({len(raw_features)}), need at least {HISTORY_LENGTH}")

    # Stack 4 consecutive frames into one feature vector
    for i in range(HISTORY_LENGTH - 1, len(raw_features)):
        stacked = []
        for j in range(i - HISTORY_LENGTH + 1, i + 1):
            stacked.extend(raw_features[j])
        features.append(stacked)
        labels.append(raw_labels[i])  # label = action at frame i

    if not features:
        raise RuntimeError(f"No training rows found in {path}")
    return np.asarray(features, dtype=np.float32), np.asarray(labels, dtype=np.int64)


def split_dataset(x: np.ndarray, y: np.ndarray, seed: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    indices = np.arange(len(x))
    rng.shuffle(indices)
    split = max(1, int(len(indices) * 0.85))
    train_idx, val_idx = indices[:split], indices[split:]
    return x[train_idx], y[train_idx], x[val_idx], y[val_idx]


def train_model(args: argparse.Namespace) -> None:
    x, y = load_dataset(Path(args.dataset))
    x_train, y_train, x_val, y_val = split_dataset(x, y, args.seed)
    print(f"Train: {len(x_train)} samples, Val: {len(x_val)} samples, Features: {x_train.shape[1]} dims")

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

    # Weighted sampling: actions like shoot/ping/dash are underrepresented
    class_counts = np.bincount(y_train, minlength=len(ACTION_NAMES)).astype(np.float32)
    class_weights = class_counts.sum() / np.maximum(class_counts, 1.0)
    class_weights = class_weights / class_weights.mean()
    criterion = torch.nn.CrossEntropyLoss(weight=torch.tensor(class_weights, dtype=torch.float32, device=device))
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.02)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=3, verbose=True)

    train_ds = TensorDataset(torch.from_numpy(x_train), torch.from_numpy(y_train))
    val_x = torch.from_numpy(x_val).to(device)
    val_y = torch.from_numpy(y_val).to(device)
    loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True)

    best_val_acc = 0.0
    best_epoch = 0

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

        scheduler.step(val_loss)

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            best_epoch = epoch + 1

        print(
            f"epoch={epoch + 1}/{args.epochs} "
            f"train_loss={total_loss / max(total, 1):.4f} train_acc={correct / max(total, 1):.3f} "
            f"val_loss={val_loss:.4f} val_acc={val_acc:.3f} lr={optimizer.param_groups[0]['lr']:.6f}"
        )

        # Early stop if plateau for 5+ epochs
        if epoch + 1 - best_epoch >= 6:
            print(f"Early stopping at epoch {epoch + 1} (best val_acc={best_val_acc:.3f} at epoch {best_epoch})")
            break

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
        "history_length": HISTORY_LENGTH,
    }
    model_out = Path(args.model_out)
    model_out.parent.mkdir(parents=True, exist_ok=True)
    torch.save(checkpoint, model_out)
    print(f"saved model to {model_out} (best val_acc={best_val_acc:.3f})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Echo Maze Level-Hard AI — optimized training")
    parser.add_argument("--dataset", default="ai_training/data/hard_expert.jsonl")
    parser.add_argument("--model-out", default="trained_models/echo_maze_hard_policy.pt")
    parser.add_argument("--episodes", type=int, default=60)
    parser.add_argument("--max-steps", type=int, default=800)
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--hidden", type=int, default=128)
    parser.add_argument("--layers", type=int, default=4)
    parser.add_argument("--heads", type=int, default=8)
    parser.add_argument("--dropout", type=float, default=0.15)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--skip-generate", action="store_true")
    parser.add_argument("--skip-train", action="store_true")
    args = parser.parse_args()

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)

    dataset = Path(args.dataset)
    if not args.skip_generate:
        generate_dataset(dataset, args.episodes, args.max_steps, args.seed)
    if not args.skip_train:
        train_model(args)


if __name__ == "__main__":
    main()

