"""
Train server for Echo Maze AI
Handles training requests from the web interface
"""

from __future__ import annotations

import argparse
import json
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict

from flask import Flask, jsonify, request
import psutil


class TrainingManager:
    def __init__(self):
        self.state = "idle"  # idle | training | evaluating | done | error
        self.progress = 0.0
        self.message = ""
        self.logs: list[str] = []
        self.training_process = None
        self.training_thread = None
        self.estimated_seconds = 900
        self.start_time = None
        self.config = None
        self.policy_process = None

    def start_training(self, config: Dict[str, Any]) -> Dict[str, Any]:
        if self.state in ["training", "evaluating"]:
            return {"ok": False, "error": "Training already in progress"}

        self.state = "training"
        self.progress = 0.0
        self.message = "Initializing training..."
        self.logs = []
        self.start_time = time.time()
        self.config = config

        # Estimate training time based on config for M5 MacBook
        episodes = config.get("episodes", 35)
        epochs = config.get("epochs", 20)
        self.estimated_seconds = int(episodes * 8 + epochs * 15 + 60)  # Rough estimate

        # Start training in background thread
        self.training_thread = threading.Thread(target=self._run_training)
        self.training_thread.daemon = True
        self.training_thread.start()

        return {
            "ok": True,
            "estimatedSeconds": self.estimated_seconds,
            "message": "Training started",
        }

    def _run_training(self):
        """Run training process in background"""
        try:
            script_path = Path(__file__).parent / "train_policy.py"
            cmd = [
                "python3",
                "-m",
                "ai_training.train_policy",
                f"--episodes={self.config.get('episodes', 35)}",
                f"--max-steps={self.config.get('maxSteps', 650)}",
                f"--epochs={self.config.get('epochs', 20)}",
            ]

            # Start training process
            self.training_process = subprocess.Popen(
                cmd,
                cwd=Path(__file__).parent.parent,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                bufsize=1,
            )

            # Read output and update progress
            if self.training_process.stdout:
                for line in iter(self.training_process.stdout.readline, ""):
                    if not line:
                        break
                    line = line.strip()
                    if line:
                        self.logs.append(line)
                        print(f"[TRAIN] {line}")

                        # Parse progress from training logs
                        if "epoch=" in line:
                            try:
                                parts = line.split()
                                for part in parts:
                                    if part.startswith("epoch="):
                                        epoch_info = part.split("=")[1]
                                        if "/" in epoch_info:
                                            current, total = map(int, epoch_info.split("/"))
                                            self.progress = current / total * 0.8  # Training is 80%
                            except:
                                pass
                        elif "episode=" in line:
                            try:
                                parts = line.split()
                                for part in parts:
                                    if part.startswith("episode="):
                                        episode_info = part.split("=")[1]
                                        if "/" in episode_info:
                                            current, total = map(int, episode_info.split("/"))
                                            self.progress = current / total * 0.5  # Episodes are first 50%
                            except:
                                pass

            # Wait for process to complete
            self.training_process.wait()

            if self.training_process.returncode == 0:
                # Training succeeded, now evaluate
                self.state = "evaluating"
                self.progress = 0.8
                self.message = "Evaluating model..."
                self._run_evaluation()
            else:
                self.state = "error"
                self.message = f"Training failed with code {self.training_process.returncode}"

        except Exception as e:
            self.state = "error"
            self.message = f"Error: {str(e)}"
            print(f"Training error: {e}")

    def _run_evaluation(self):
        """Run model evaluation"""
        try:
            cmd = [
                "python3",
                "-m",
                "ai_training.evaluate_policy",
                "--episodes=8",
                "--max-steps=600",
            ]

            eval_process = subprocess.Popen(
                cmd,
                cwd=Path(__file__).parent.parent,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                bufsize=1,
            )

            if eval_process.stdout:
                for line in iter(eval_process.stdout.readline, ""):
                    if not line:
                        break
                    line = line.strip()
                    if line:
                        self.logs.append(line)
                        print(f"[EVAL] {line}")

                        if "episode=" in line:
                            try:
                                parts = line.split()
                                for part in parts:
                                    if part.startswith("episode="):
                                        episode_info = part.split("=")[1]
                                        if "/" in episode_info:
                                            current, total = map(int, episode_info.split("/"))
                                            self.progress = 0.8 + (current / total * 0.15)
                            except:
                                pass

            eval_process.wait()

            if eval_process.returncode == 0:
                # Start policy server
                self._start_policy_server()
            else:
                self.state = "error"
                self.message = f"Evaluation failed with code {eval_process.returncode}"

        except Exception as e:
            self.state = "error"
            self.message = f"Evaluation error: {str(e)}"

    def _start_policy_server(self):
        """Start the policy serving server"""
        try:
            # Kill any existing policy server
            self._kill_policy_server()
            time.sleep(1)

            # Start new policy server
            cmd = ["python3", "-m", "ai_training.serve_policy"]
            self.policy_process = subprocess.Popen(
                cmd,
                cwd=Path(__file__).parent.parent,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                preexec_fn=lambda: None,  # Don't inherit file descriptors
            )

            # Wait for server to be ready
            import urllib.request
            for i in range(30):
                try:
                    resp = urllib.request.urlopen("http://127.0.0.1:8765/health", timeout=1)
                    if resp.status == 200:
                        self.state = "done"
                        self.progress = 1.0
                        self.message = (
                            f"Training complete! Policy server running on :8765"
                        )
                        self.logs.append("✓ Model integrated and ready to use!")
                        return
                except:
                    time.sleep(0.5)

            self.state = "done"
            self.message = "Training complete!"
            self.progress = 1.0

        except Exception as e:
            self.state = "error"
            self.message = f"Failed to start policy server: {str(e)}"

    def _kill_policy_server(self):
        """Kill any existing policy server process"""
        try:
            for proc in psutil.process_iter(["pid", "name", "cmdline"]):
                try:
                    cmdline = " ".join(proc.info["cmdline"] or [])
                    if "serve_policy" in cmdline:
                        proc.terminate()
                        proc.wait(timeout=3)
                except:
                    pass
        except:
            pass

    def get_status(self) -> Dict[str, Any]:
        return {
            "state": self.state,
            "progress": self.progress,
            "message": self.message,
            "logs": self.logs[-10:],
        }


# Create Flask app
manager = TrainingManager()
app = Flask(__name__)


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"ok": True, "state": manager.state})


@app.route("/start-training", methods=["POST", "OPTIONS"])
def start_training():
    if request.method == "OPTIONS":
        return ("", 204)

    config = request.get_json(force=True)
    result = manager.start_training(config)
    return jsonify(result)


@app.route("/training-status", methods=["GET"])
def training_status():
    status = manager.get_status()
    return jsonify(status)


@app.route("/cancel-training", methods=["POST"])
def cancel_training():
    if manager.training_process:
        manager.training_process.terminate()
    manager.state = "idle"
    return jsonify({"ok": True})


def main():
    parser = argparse.ArgumentParser(description="Train server for Echo Maze AI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9999)
    args = parser.parse_args()

    print(f"🚀 Training server starting on {args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=False)


if __name__ == "__main__":
    main()
