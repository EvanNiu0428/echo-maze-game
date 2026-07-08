from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import torch
from torch import nn


@dataclass
class PolicyConfig:
    feature_dim: int
    action_names: List[str]
    d_model: int = 64
    layers: int = 2
    heads: int = 4
    dropout: float = 0.1


class FeatureTransformerPolicy(nn.Module):
    """Tiny transformer over scalar feature tokens.

    It is intentionally small enough for CPU training on a 16GB Mac while still
    giving us an LLM-like sequence model instead of a hand-written rule table.
    """

    def __init__(self, config: PolicyConfig):
        super().__init__()
        self.config = config
        self.value_projection = nn.Linear(1, config.d_model)
        self.position = nn.Parameter(torch.zeros(1, config.feature_dim, config.d_model))
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=config.d_model,
            nhead=config.heads,
            dim_feedforward=config.d_model * 4,
            dropout=config.dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(encoder_layer, num_layers=config.layers)
        self.norm = nn.LayerNorm(config.d_model)
        self.head = nn.Linear(config.d_model, len(config.action_names))

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        tokens = self.value_projection(features.unsqueeze(-1)) + self.position
        encoded = self.encoder(tokens)
        pooled = self.norm(encoded.mean(dim=1))
        return self.head(pooled)


def build_model_from_checkpoint(checkpoint: Dict) -> FeatureTransformerPolicy:
    config = PolicyConfig(
        feature_dim=int(checkpoint["feature_dim"]),
        action_names=list(checkpoint["action_names"]),
        d_model=int(checkpoint.get("d_model", 64)),
        layers=int(checkpoint.get("layers", 2)),
        heads=int(checkpoint.get("heads", 4)),
        dropout=float(checkpoint.get("dropout", 0.0)),
    )
    model = FeatureTransformerPolicy(config)
    model.load_state_dict(checkpoint["model"])
    model.eval()
    return model

