"""
training.csv 로 **MLP(dladapter)** 와 **FT-Transformer** 를 같은 라벨 데이터로 학습·저장한다.

  cd kj
  python aifixr/apps/anomaly/data/train/epoch_train.py

  # MLP만 (FT 생략)
  python aifixr/apps/anomaly/data/train/epoch_train.py --no-train-ft

산출 (기본):
  - artifacts/dladapter/tabular_mlp.pt
  - artifacts/dladapter/epoch_train_manifest.json
  - artifacts/FT-transformer/ft_transformer_trained.pt  (CSV 6열 + 전력/생산·폐기물/생산 파생 2열 = 8특성, v2)

정확도 벤치(문제지/정답지 CSV)는 `data/accuracy/run_pretrain_accuracy_check.py` — 학습 없이 체크포인트만 로드.

의존성: pip install torch scikit-learn
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# 동일 폴더의 FT 모듈 + kj 루트에서 tabular_features
_TRAIN_DIR = Path(__file__).resolve().parent
if str(_TRAIN_DIR) not in sys.path:
    sys.path.insert(0, str(_TRAIN_DIR))
_KJ_ROOT = Path(__file__).resolve().parents[5]
if str(_KJ_ROOT) not in sys.path:
    sys.path.insert(0, str(_KJ_ROOT))
from aifixr.apps.anomaly.tabular_features import FEATURE_NAMES_EXTENDED, augment_features_6_to_8  # noqa: E402
import ft_transformer_train as _ftt  # noqa: E402

import numpy as np
import torch
import torch.nn as nn
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, TensorDataset

CSV_FEATURE_COLS = [
    "reporting_year",
    "reporting_month",
    "electricity_mwh",
    "waste_ton",
    "production_qty",
    "temperature_c",
]

REQUIRED = {"label", *CSV_FEATURE_COLS}

_CKPT_VERSION = "epoch_tabular_mlp_v2"


def _artifacts_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "artifacts"


def _default_out_dir() -> Path:
    return _artifacts_root() / "dladapter"


def _default_ft_ckpt_path() -> Path:
    return _artifacts_root() / "FT-transformer" / "ft_transformer_trained.pt"


def _default_train_csv() -> Path:
    return Path(__file__).resolve().parent / "training.csv"


def _norm_label(s: str) -> int:
    t = (s or "").strip().lower()
    if t in ("normal", "ok", "0"):
        return 0
    if t in ("anomaly", "abnormal", "1"):
        return 1
    raise ValueError(f"지원하지 않는 label: {s!r}")


def _load_xy(path: Path) -> tuple[np.ndarray, np.ndarray]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise SystemExit(f"CSV 비어 있음: {path}")
    keys = set(rows[0].keys())
    if not REQUIRED.issubset(keys):
        raise SystemExit(f"CSV 헤더 부족: {sorted(REQUIRED - keys)} — 파일: {path}")
    X6 = np.asarray([[float(r[c]) for c in CSV_FEATURE_COLS] for r in rows], dtype=np.float64)
    X = augment_features_6_to_8(X6)
    y = np.asarray([_norm_label(r["label"]) for r in rows], dtype=np.int64)
    return X, y


def _fit_scale(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mu = X.mean(axis=0)
    sigma = X.std(axis=0)
    sigma = np.where(sigma < 1e-8, 1.0, sigma)
    return mu.astype(np.float64), sigma.astype(np.float64)


def _scale(X: np.ndarray, mu: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    return (X - mu) / sigma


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="training.csv — PyTorch MLP 에포크·배치 학습 → artifacts/dladapter/",
    )
    parser.add_argument(
        "--train-csv",
        type=Path,
        default=_default_train_csv(),
        help="학습 CSV (기본: 이 폴더 training.csv)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=_default_out_dir(),
        help="dladapter 등 체크포인트 출력 폴더 (기본: artifacts/dladapter)",
    )
    parser.add_argument(
        "--epochs",
        type=int,
        default=10,
        help="에포크 수 (기본 10). 전체 데이터를 배치로 여러 번 순회",
    )
    parser.add_argument(
        "--resume",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="out-dir/tabular_mlp.pt 가 있으면 가중치 불러와 이어서 학습 (기본: 켜짐). 처음부터: --no-resume",
    )
    parser.add_argument("--batch-size", type=int, default=16, help="미니배치 크기")
    parser.add_argument("--lr", type=float, default=1e-3, help="Adam 학습률")
    parser.add_argument("--weight-decay", type=float, default=1e-4, help="AdamW weight decay")
    parser.add_argument("--hidden", type=int, default=64, help="은닉층 너비 (첫 Linear)")
    parser.add_argument("--dropout", type=float, default=0.15, help="Dropout 비율")
    parser.add_argument("--val-size", type=float, default=0.2, help="검증 분할 비율 (stratified)")
    parser.add_argument("--seed", type=int, default=42, help="난수 시드")
    parser.add_argument("--device", default="cpu", help="cpu 또는 cuda")
    parser.add_argument(
        "--train-ft",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="같은 CSV로 FT-Transformer 학습 후 ft_transformer_trained.pt 저장 (기본: 켜짐)",
    )
    parser.add_argument(
        "--ft-epochs",
        type=int,
        default=200,
        help="FT-Transformer 전체 데이터 에포크 수 (기본 200)",
    )
    args = parser.parse_args(argv)

    if args.epochs < 1:
        print("--epochs 는 1 이상이어야 합니다.", file=sys.stderr)
        return 1
    if args.ft_epochs < 1:
        print("--ft-epochs 는 1 이상이어야 합니다.", file=sys.stderr)
        return 1
    if args.batch_size < 1:
        print("--batch-size 는 1 이상이어야 합니다.", file=sys.stderr)
        return 1
    if not (0.0 < args.val_size < 1.0):
        print("--val-size 는 0~1 사이여야 합니다.", file=sys.stderr)
        return 1

    if not args.train_csv.is_file():
        print(f"학습 CSV 없음: {args.train_csv}", file=sys.stderr)
        return 1

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    X, y = _load_xy(args.train_csv)
    if X.shape[0] < 4:
        raise SystemExit("학습 행이 너무 적습니다 (검증 분할·배치에 최소 4행 권장).")

    X_train, X_val, y_train, y_val = train_test_split(
        X,
        y,
        test_size=args.val_size,
        stratify=y,
        random_state=args.seed,
    )
    mu, sigma = _fit_scale(X_train)
    X_train_s = _scale(X_train, mu, sigma)
    X_val_s = _scale(X_val, mu, sigma)

    device = torch.device(args.device)
    n_feat = X.shape[1]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = args.out_dir / "tabular_mlp.pt"

    hidden_used = args.hidden
    dropout_used = args.dropout
    resume_loaded = False
    if args.resume and ckpt_path.is_file():
        try:
            try:
                old = torch.load(ckpt_path, map_location=device, weights_only=False)
            except TypeError:
                old = torch.load(ckpt_path, map_location=device)
        except Exception as e:
            print(f"경고: 체크포인트 읽기 실패, 처음부터 학습합니다: {e}", file=sys.stderr)
            old = None
        if isinstance(old, dict) and old.get("version") == _CKPT_VERSION:
            if int(old["n_features"]) != n_feat:
                print(
                    f"경고: 체크포인트 특성 수 {old['n_features']} != 현재 {n_feat} — 처음부터 학습합니다.",
                    file=sys.stderr,
                )
                model = TabularMLP(n_feat, args.hidden, args.dropout).to(device)
            else:
                hidden_used = int(old["hidden"])
                dropout_used = float(old["dropout"])
                model = TabularMLP(n_feat, hidden_used, dropout_used).to(device)
                try:
                    model.load_state_dict(old["state_dict"], strict=True)
                    resume_loaded = True
                    print(
                        f"이어서 학습: {ckpt_path} 로드 (hidden={hidden_used}, dropout={dropout_used})",
                    )
                except Exception as e:
                    print(f"경고: state_dict 불일치, 처음부터 학습합니다: {e}", file=sys.stderr)
                    model = TabularMLP(n_feat, args.hidden, args.dropout).to(device)
                    hidden_used = args.hidden
                    dropout_used = args.dropout
        else:
            model = TabularMLP(n_feat, args.hidden, args.dropout).to(device)
    else:
        model = TabularMLP(n_feat, args.hidden, args.dropout).to(device)

    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    loss_fn = nn.CrossEntropyLoss()

    Xt = torch.from_numpy(X_train_s).float()
    yt = torch.from_numpy(y_train).long()
    ds = TensorDataset(Xt, yt)
    loader = DataLoader(ds, batch_size=args.batch_size, shuffle=True, drop_last=False)

    print(f"샘플: train={len(y_train)} val={len(y_val)}  특성 수={n_feat}")
    print(
        f"에포크={args.epochs} batch_size={args.batch_size} lr={args.lr} device={device} "
        f"이어서학습={resume_loaded}",
    )

    best_val_acc = -1.0
    for epoch in range(1, args.epochs + 1):
        model.train()
        total_loss = 0.0
        n_seen = 0
        for xb, yb in loader:
            xb = xb.to(device)
            yb = yb.to(device)
            opt.zero_grad()
            logits = model(xb)
            loss = loss_fn(logits, yb)
            loss.backward()
            opt.step()
            total_loss += float(loss.item()) * xb.size(0)
            n_seen += xb.size(0)
        train_loss = total_loss / max(1, n_seen)

        model.eval()
        with torch.no_grad():
            v_logits = model(torch.from_numpy(X_val_s).float().to(device))
            v_pred = v_logits.argmax(dim=-1).cpu().numpy()
            val_acc = float((v_pred == y_val).mean())

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save(
                {
                    "version": _CKPT_VERSION,
                    "state_dict": model.state_dict(),
                    "mu": mu,
                    "sigma": sigma,
                    "n_features": n_feat,
                    "hidden": hidden_used,
                    "dropout": dropout_used,
                    "feature_columns": FEATURE_NAMES_EXTENDED,
                    "label_normal": 0,
                    "label_anomaly": 1,
                },
                ckpt_path,
            )

        if epoch == 1 or epoch % max(1, args.epochs // 10) == 0 or epoch == args.epochs:
            print(f"  epoch {epoch:4d}/{args.epochs}  train_loss={train_loss:.4f}  val_acc={val_acc:.4f}")

    print(f"저장: {ckpt_path}  (검증 정확도 최고 스냅샷, best_val_acc={best_val_acc:.4f})")

    ft_ckpt_path = _default_ft_ckpt_path()
    ft_saved: str | None = None
    if args.train_ft:
        if X.shape[0] < 2:
            print(
                "경고: FT-Transformer 학습은 행이 2개 이상일 때만 가능합니다 — 건너뜁니다.",
                file=sys.stderr,
            )
        else:
            ft_model, ft_mu, ft_sigma = _ftt.train_ft_transformer(
                X,
                y,
                device=str(device),
                epochs=args.ft_epochs,
                seed=args.seed,
            )
            _ftt.save_ft_checkpoint(ft_ckpt_path, ft_model, ft_mu, ft_sigma)
            ft_saved = str(ft_ckpt_path.resolve())
            print(f"저장(FT-Transformer): {ft_ckpt_path}  (epochs={args.ft_epochs})")

    manifest = {
        "schema_version": 1,
        "script": "epoch_train.py",
        "adapter_kind": "dladapter",
        "adapter_output_dir": str(args.out_dir.resolve()),
        "checkpoint": str(ckpt_path.resolve()),
        "train_csv": str(args.train_csv.resolve()),
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "lr": args.lr,
        "hidden": hidden_used,
        "dropout": dropout_used,
        "resumed_from_checkpoint": resume_loaded,
        "best_val_accuracy": best_val_acc,
        "ft_transformer_checkpoint": ft_saved,
        "ft_epochs": args.ft_epochs if args.train_ft else None,
        "note": "MLP+FT 동일 training.csv. FT는 artifacts/FT-transformer/ft_transformer_trained.pt. 정확도 벤치는 data/accuracy/run_pretrain_accuracy_check.py.",
    }
    (args.out_dir / "epoch_train_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
