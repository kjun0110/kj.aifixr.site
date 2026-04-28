"""
FT-Transformer 이진 분류(정상/이상) 학습·저장 — `anomaly_ml_inference.py` 와 동일 체크포인트 스키마.

- 학습 진입점: `epoch_train.py`
- 정확도만 측정: `data/accuracy/run_pretrain_accuracy_check.py` (체크포인트 로드만)
"""
from __future__ import annotations

import random
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn

FT_CKPT_VERSION = "ft_transformer_anomaly_v2"


class FTTransformerBinary(nn.Module):
    """각 수치 특성 1차원 → d_token, CLS + Transformer, 이진 로짓."""

    def __init__(
        self,
        n_features: int,
        *,
        d_token: int = 64,
        n_layers: int = 2,
        n_heads: int = 4,
        d_ff: int = 128,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.n_features = n_features
        self.d_token = d_token
        self.feature_linears = nn.ModuleList([nn.Linear(1, d_token) for _ in range(n_features)])
        self.cls = nn.Parameter(torch.zeros(1, 1, d_token))
        enc_layer = nn.TransformerEncoderLayer(
            d_model=d_token,
            nhead=n_heads,
            dim_feedforward=d_ff,
            dropout=dropout,
            batch_first=True,
            norm_first=True,
            activation="gelu",
        )
        self.encoder = nn.TransformerEncoder(enc_layer, num_layers=n_layers)
        self.head = nn.Linear(d_token, 2)

    def forward(self, x: Any) -> Any:
        b, f = x.shape
        if f != self.n_features:
            raise ValueError(f"expected {self.n_features} features, got {f}")
        toks = []
        for i in range(f):
            t = self.feature_linears[i](x[:, i : i + 1])
            toks.append(t.unsqueeze(1))
        seq = torch.cat(toks, dim=1)
        cls = self.cls.expand(b, -1, -1)
        seq = torch.cat([cls, seq], dim=1)
        h = self.encoder(seq)
        return self.head(h[:, 0])


def _set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def _fit_scaler(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mu = X.mean(axis=0)
    sigma = X.std(axis=0)
    sigma = np.where(sigma < 1e-8, 1.0, sigma)
    return mu.astype(np.float64), sigma.astype(np.float64)


def _scale(X: np.ndarray, mu: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    return (X - mu) / sigma


def train_ft_transformer(
    X_train: np.ndarray,
    y_train: np.ndarray,
    *,
    device: str,
    epochs: int,
    seed: int,
) -> tuple[FTTransformerBinary, np.ndarray, np.ndarray]:
    """전체 학습 행에 대해 단순 에포크 루프(기존 accuracy 스크립트와 동일)."""
    _set_seed(seed)
    mu, sigma = _fit_scaler(X_train)
    Xs = _scale(X_train, mu, sigma)
    n_feat = X_train.shape[1]
    dev = device
    model = FTTransformerBinary(n_feat).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    loss_fn = nn.CrossEntropyLoss()
    Xt = torch.from_numpy(Xs).float().to(dev)
    yt = torch.from_numpy(y_train).long().to(dev)
    model.train()
    for _ in range(epochs):
        opt.zero_grad()
        logits = model(Xt)
        loss = loss_fn(logits, yt)
        loss.backward()
        opt.step()
    model.eval()
    return model, mu, sigma


def save_ft_checkpoint(path: Path, model: FTTransformerBinary, mu: np.ndarray, sigma: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "version": FT_CKPT_VERSION,
            "state_dict": model.state_dict(),
            "mu": mu,
            "sigma": sigma,
            "n_features": model.n_features,
            "d_token": model.d_token,
            "n_layers": 2,
            "n_heads": 4,
            "d_ff": 128,
        },
        path,
    )


def load_ft_checkpoint(path: Path, device: str) -> tuple[FTTransformerBinary, np.ndarray, np.ndarray] | None:
    try:
        try:
            ckpt = torch.load(path, map_location=device, weights_only=False)
        except TypeError:
            ckpt = torch.load(path, map_location=device)
    except Exception:
        return None
    if not isinstance(ckpt, dict) or ckpt.get("version") != FT_CKPT_VERSION:
        return None
    n_features = int(ckpt["n_features"])
    d_token = int(ckpt.get("d_token", 64))
    n_layers = int(ckpt.get("n_layers", 2))
    n_heads = int(ckpt.get("n_heads", 4))
    d_ff = int(ckpt.get("d_ff", 128))
    model = FTTransformerBinary(
        n_features,
        d_token=d_token,
        n_layers=n_layers,
        n_heads=n_heads,
        d_ff=d_ff,
    ).to(device)
    try:
        model.load_state_dict(ckpt["state_dict"], strict=True)
    except Exception:
        return None
    mu = np.asarray(ckpt["mu"], dtype=np.float64)
    sigma = np.asarray(ckpt["sigma"], dtype=np.float64)
    model.eval()
    return model, mu, sigma


def predict_labels_binary(
    model: FTTransformerBinary,
    mu: np.ndarray,
    sigma: np.ndarray,
    X: np.ndarray,
    *,
    device: str,
) -> np.ndarray:
    """행별 이진 클래스 인덱스 (0=normal, 1=anomaly)."""
    model.eval()
    Xs = _scale(X.astype(np.float64), mu, sigma)
    with torch.no_grad():
        logits = model(torch.from_numpy(Xs).float().to(device))
        return logits.argmax(dim=-1).cpu().numpy()


def default_ft_checkpoint_path() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "artifacts" / "FT-transformer" / "ft_transformer_trained.pt"
