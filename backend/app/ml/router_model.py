"""Learned router: a small PyTorch MLP over MiniLM sentence embeddings (384 -> 64 -> 4)."""
from functools import lru_cache
from pathlib import Path

import torch
from torch import nn

from app.ml.data import LABELS
from app.services.embeddings.service import embed_texts

WEIGHTS = Path(__file__).with_name("router.pt")


def build() -> nn.Module:
    return nn.Sequential(nn.Linear(384, 64), nn.ReLU(), nn.Dropout(0.2), nn.Linear(64, len(LABELS)))


def embed_tensor(texts: list[str]) -> torch.Tensor:
    return torch.tensor(embed_texts(texts), dtype=torch.float32)


@lru_cache(maxsize=1)
def _loaded() -> nn.Module:
    model = build()
    model.load_state_dict(torch.load(WEIGHTS, map_location="cpu", weights_only=True))
    return model.eval()


def classify_learned(question: str) -> str:
    with torch.no_grad():
        return LABELS[int(_loaded()(embed_tensor([question])).argmax(dim=1))]
