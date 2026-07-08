from __future__ import annotations

import argparse
from collections import deque
from pathlib import Path
from typing import Any, Dict, List

from flask import Flask, jsonify, request
import torch

from ai_training.echo_maze_env import state_to_features
from ai_training.policy_model import build_model_from_checkpoint

# 与 train_policy.py 保持一致
HISTORY_LENGTH = 4


def create_app(model_path: Path) -> Flask:
    checkpoint = torch.load(model_path, map_location="cpu", weights_only=False)
    model = build_model_from_checkpoint(checkpoint)
    mean = torch.tensor(checkpoint["mean"], dtype=torch.float32)
    std = torch.tensor(checkpoint["std"], dtype=torch.float32)
    action_names = checkpoint["action_names"]
    use_history = checkpoint.get("history_length", 0) > 0

    app = Flask(__name__)
    # 缓存最近的帧特征，用于堆叠
    _feature_buffer: deque[List[float]] = deque(maxlen=HISTORY_LENGTH)

    @app.after_request
    def add_cors_headers(response):
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        return response

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({"ok": True, "model": str(model_path), "actions": action_names, "history": use_history})

    @app.route("/decide", methods=["POST", "OPTIONS"])
    def decide():
        if request.method == "OPTIONS":
            return ("", 204)
        state: Dict[str, Any] = request.get_json(force=True)
        features = state_to_features(state)
        _feature_buffer.append(features)

        if use_history and len(_feature_buffer) >= HISTORY_LENGTH:
            # 堆叠最近4帧
            stacked = []
            for f in _feature_buffer:
                stacked.extend(f)
            feat = torch.tensor(stacked, dtype=torch.float32)
        else:
            # 回退到单帧（未训练或buffer不足时）
            feat = torch.tensor(features, dtype=torch.float32)

        feat = (feat - mean) / std
        with torch.no_grad():
            logits = model(feat.unsqueeze(0)).squeeze(0)
            probs = torch.softmax(logits, dim=-1)
            index = int(torch.argmax(probs).item())
        return jsonify({"action": action_names[index], "confidence": float(probs[index].item())})

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the Echo Maze hard policy over HTTP.")
    parser.add_argument("--model", default="trained_models/echo_maze_hard_policy.pt")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    model_path = Path(args.model)
    if not model_path.exists():
        raise SystemExit(f"Model not found: {model_path}. Run ai_training/train_policy.py first.")
    app = create_app(model_path)
    app.run(host=args.host, port=args.port)


if __name__ == "__main__":
    main()

