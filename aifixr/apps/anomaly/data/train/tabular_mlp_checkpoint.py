"""
`tabular_mlp.pt` 로드·배치 추론 — `epoch_train.py` 산출·`anomaly_ml_inference.py` 와 동일 스키마 (8특성 v2).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

_KJ = Path(__file__).resolve().parents[5]
if str(_KJ) not in sys.path:
    sys.path.insert(0, str(_KJ))
from aifixr.apps.anomaly.tabular_features import FEATURE_NAMES_EXTENDED as FEATURE_COLS_MLP  # noqa: E402

MLP_CKPT_VERSION = "epoch_tabular_mlp_v2"


class TabularMLP(nn.Module):
    def __init__(self, n_features: int, hidden: int, dropout: float) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_features, hidden),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden, hidden // 2),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden // 2, 2),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def _scale(X: np.ndarray, mu: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    return (X - mu) / sigma


def load_mlp_checkpoint(path: Path, device: str) -> tuple[TabularMLP, np.ndarray, np.ndarray] | None:
    try:
        try:
            ckpt = torch.load(path, map_location=device, weights_only=False)
        except TypeError:
            ckpt = torch.load(path, map_location=device)
    except Exception:
        return None
    if not isinstance(ckpt, dict) or ckpt.get("version") != MLP_CKPT_VERSION:
        return None
    cols = ckpt.get("feature_columns") or FEATURE_COLS_MLP
    if list(cols) != FEATURE_COLS_MLP:
        return None
    n_feat = int(ckpt["n_features"])
    hidden = int(ckpt["hidden"])
    dropout = float(ckpt["dropout"])
    model = TabularMLP(n_feat, hidden, dropout)
    try:
        model.load_state_dict(ckpt["state_dict"], strict=True)
    except Exception:
        return None
    model = model.to(device)
    model.eval()
    mu = np.asarray(ckpt["mu"], dtype=np.float64)
    sigma = np.asarray(ckpt["sigma"], dtype=np.float64)
    return model, mu, sigma


def predict_labels_binary(
    model: TabularMLP,
    mu: np.ndarray,
    sigma: np.ndarray,
    X: np.ndarray,
    *,
    device: str,
) -> np.ndarray:
    model.eval()
    Xs = _scale(X.astype(np.float64), mu, sigma)
    with torch.no_grad():
        logits = model(torch.from_numpy(Xs).float().to(device))
        return logits.argmax(dim=-1).cpu().numpy()


def default_mlp_checkpoint_path() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "artifacts" / "dladapter" / "tabular_mlp.pt"
