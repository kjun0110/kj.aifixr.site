"""
정책기반(ML 아티팩트): 이상치 evaluate 시 FT-Transformer 추론 — 화면·문구에서는 **관계분석**으로 표기.
- 체크포인트·torch 가 없으면 스킵(규칙 물리·시계열·s3만 사용).
- `ft_transformer_train.save_ft_checkpoint` 와 동일 체크포인트 형식.
"""
from __future__ import annotations

import logging
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

_KJ_ROOT = Path(__file__).resolve().parents[6]
if str(_KJ_ROOT) not in sys.path:
    sys.path.insert(0, str(_KJ_ROOT))
from aifixr.apps.anomaly.tabular_features import FEATURE_NAMES_EXTENDED, augment_single_row_6_to_8  # noqa: E402

logger = logging.getLogger(__name__)

_CKPT_FT_VERSION = "ft_transformer_anomaly_v2"

_ft_bundle: dict[str, Any] | None = None


def _anomaly_artifacts_dir() -> Path:
    # agents -> spokes -> v1 -> anomaly
    return Path(__file__).resolve().parent.parent.parent.parent / "artifacts"


def _default_ft_ckpt() -> Path:
    p = os.getenv("ANOMALY_FT_TRANSFORMER_CKPT", "").strip()
    if p:
        return Path(p)
    return _anomaly_artifacts_dir() / "FT-transformer" / "ft_transformer_trained.pt"


@dataclass(frozen=True)
class ArtifactPred:
    """단일 아티팩트 추론 결과."""

    name: str
    loaded: bool
    prediction: str | None  # "normal" | "anomaly"
    anomaly_probability: float | None  # softmax P(class anomaly)
    detail: str | None  # 스킵·오류 메시지


def _row_features(
    *,
    reporting_year: int,
    reporting_month: int,
    electricity_mwh: float,
    waste_ton: float | None,
    production_qty: float | None,
    temperature_c: float | None,
) -> np.ndarray:
    return augment_single_row_6_to_8(
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        electricity_mwh=electricity_mwh,
        waste_ton=waste_ton,
        production_qty=production_qty,
        temperature_c=temperature_c,
    )


try:
    import torch
    import torch.nn as nn

    _TORCH = torch
    _TORCH_AVAILABLE = True
except ImportError:
    _TORCH = None  # type: ignore[assignment]
    nn = None  # type: ignore[assignment]
    _TORCH_AVAILABLE = False


def _ensure_torch() -> bool:
    return _TORCH_AVAILABLE


if _TORCH_AVAILABLE and nn is not None:

    class _FTTransformerBinary(nn.Module):
        """run_pretrain_accuracy_check._FTTransformerBinary 동일."""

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
            assert _TORCH is not None
            self.n_features = n_features
            self.d_token = d_token
            self.register_buffer("cls", _TORCH.zeros(1, 1, d_token))
            self.feature_linears = nn.ModuleList([nn.Linear(1, d_token) for _ in range(n_features)])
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

        def forward(self, x):
            assert _TORCH is not None
            b, f = x.shape
            if f != self.n_features:
                raise ValueError(f"expected {self.n_features} features, got {f}")
            toks = []
            for i in range(f):
                t = self.feature_linears[i](x[:, i : i + 1])
                toks.append(t.unsqueeze(1))
            seq = _TORCH.cat(toks, dim=1)
            cls = self.cls.expand(b, -1, -1)
            seq = _TORCH.cat([cls, seq], dim=1)
            h = self.encoder(seq)
            return self.head(h[:, 0])
else:
    _FTTransformerBinary = None  # type: ignore[misc, assignment]


def _load_ft_ckpt(path: Path, device: str) -> tuple[Any, np.ndarray, np.ndarray] | None:
    if not _TORCH_AVAILABLE or _FTTransformerBinary is None:
        return None
    import torch

    try:
        try:
            ckpt = torch.load(path, map_location=device, weights_only=False)
        except TypeError:
            ckpt = torch.load(path, map_location=device)
    except Exception as e:
        logger.warning("FT-Transformer 체크포인트 로드 실패 %s: %s", path, e)
        return None

    if not isinstance(ckpt, dict) or ckpt.get("version") != _CKPT_FT_VERSION:
        logger.warning("FT-Transformer 체크포인트 version 불일치: %s", path)
        return None

    n_features = int(ckpt["n_features"])
    if n_features != len(FEATURE_NAMES_EXTENDED):
        logger.warning("FT-Transformer 특성 수 불일치")
        return None

    d_token = int(ckpt.get("d_token", 64))
    n_layers = int(ckpt.get("n_layers", 2))
    n_heads = int(ckpt.get("n_heads", 4))
    d_ff = int(ckpt.get("d_ff", 128))
    model = _FTTransformerBinary(
        n_features,
        d_token=d_token,
        n_layers=n_layers,
        n_heads=n_heads,
        d_ff=d_ff,
    )
    try:
        model.load_state_dict(ckpt["state_dict"], strict=True)
    except Exception as e:
        logger.warning("FT-Transformer state_dict 불일치: %s", e)
        return None

    mu = np.asarray(ckpt["mu"], dtype=np.float64)
    sigma = np.asarray(ckpt["sigma"], dtype=np.float64)
    model = model.to(device)
    model.eval()
    return model, mu, sigma


def _scale(X: np.ndarray, mu: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    return (X - mu) / sigma


def _get_ft(device: str):
    global _ft_bundle
    if _ft_bundle is not None:
        return _ft_bundle
    path = _default_ft_ckpt()
    if not path.is_file():
        _ft_bundle = {"error": f"파일 없음: {path}"}
        return _ft_bundle
    loaded = _load_ft_ckpt(path, device)
    if loaded is None:
        _ft_bundle = {"error": "로드 실패"}
        return _ft_bundle
    model, mu, sigma = loaded
    _ft_bundle = {"model": model, "mu": mu, "sigma": sigma, "path": str(path)}
    return _ft_bundle


def run_artifact_inference(
    *,
    reporting_year: int,
    reporting_month: int,
    electricity_mwh: float,
    waste_ton: float | None,
    production_qty: float | None,
    temperature_c: float | None,
    device: str | None = None,
) -> ArtifactPred:
    """
    FT-Transformer 추론(표시명: 관계분석).
    torch 없거나 체크포인트 없으면 loaded=False.
    """
    dev = device or os.getenv("ANOMALY_ML_DEVICE", "cpu").strip() or "cpu"

    if not _ensure_torch():
        return ArtifactPred("관계분석", False, None, None, "pip install torch")

    import torch

    X = _row_features(
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        electricity_mwh=electricity_mwh,
        waste_ton=waste_ton,
        production_qty=production_qty,
        temperature_c=temperature_c,
    )

    ft = _get_ft(dev)
    if "error" in ft:
        return ArtifactPred("관계분석", False, None, None, ft["error"])

    model = ft["model"]
    mu = ft["mu"]
    sigma = ft["sigma"]
    Xs = _scale(X, mu, sigma)
    with torch.no_grad():
        logits = model(torch.from_numpy(Xs).float().to(dev))
        prob = torch.softmax(logits, dim=-1)[0, 1].item()
        idx = int(logits.argmax(dim=-1).item())
    pred_label = "anomaly" if idx == 1 else "normal"
    return ArtifactPred(
        "관계분석",
        True,
        pred_label,
        float(prob),
        None,
    )


def _short_artifact_skip_detail(detail: str | None) -> str:
    if not detail:
        return "알 수 없음"
    s = detail.strip()
    if s.startswith("파일 없음:"):
        path_part = s.split(":", 1)[1].strip()
        try:
            name = Path(path_part).name
            return f"파일 없음 ({name})"
        except Exception:
            return s
    if len(s) > 120 and ("\\" in s or "/" in s):
        try:
            return f"…{Path(s).name}"
        except Exception:
            return s[:117] + "…"
    return s


def format_ml_appendix(ft: ArtifactPred) -> str:
    """anomaly_reason 하단에 붙는 관계분석(FT-Transformer) 요약."""

    if not ft.loaded:
        body = f"• 스킵 — {_short_artifact_skip_detail(ft.detail)}"
    else:
        ap = ft.anomaly_probability
        ap_s = f"{ap:.4f}" if ap is not None else "?"
        body = f"• 예측={ft.prediction}, P(이상)={ap_s}"
    return "[관계분석]\n" + body
