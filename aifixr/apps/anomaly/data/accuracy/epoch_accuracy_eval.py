"""
에포크 학습한 PyTorch MLP(dladapter/tabular_mlp.pt)만 로드해
문제지·정답지 정확도를 측정한다. (sklearn joblib 4종과 별개)

  cd kj
  python aifixr/apps/anomaly/data/accuracy/epoch_accuracy_eval.py

- 문제지: accuracy_eval_gold_2yr_2024_2025_test.csv
- 정답지: accuracy_eval_gold_2yr_2024_2025_solve.csv (년·월 매칭)
- 가중치: artifacts/dladapter/tabular_mlp.pt (epoch_train.py 산출)

의존성: pip install torch
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

_KJ_ROOT = Path(__file__).resolve().parents[5]
if str(_KJ_ROOT) not in sys.path:
    sys.path.insert(0, str(_KJ_ROOT))
from aifixr.apps.anomaly.tabular_features import FEATURE_NAMES_EXTENDED, augment_features_6_to_8  # noqa: E402

CSV_FEATURE_COLS = [
    "reporting_year",
    "reporting_month",
    "electricity_mwh",
    "waste_ton",
    "production_qty",
    "temperature_c",
]

PROBLEM_REQUIRED = set(CSV_FEATURE_COLS)
GOLD_REQUIRED = {"label", "reporting_year", "reporting_month"}

_CKPT_VERSION = "epoch_tabular_mlp_v2"


def _accuracy_dir() -> Path:
    return Path(__file__).resolve().parent


def _artifacts_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "artifacts"


def _default_ckpt() -> Path:
    return _artifacts_root() / "dladapter" / "tabular_mlp.pt"


def _default_problem_csv() -> Path:
    return _accuracy_dir() / "accuracy_eval_gold_2yr_2024_2025_test.csv"


def _default_gold_csv() -> Path:
    return _accuracy_dir() / "accuracy_eval_gold_2yr_2024_2025_solve.csv"


def _load_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _load_problem_rows(path: Path) -> list[dict[str, str]]:
    rows = _load_csv_rows(path)
    if not rows or not PROBLEM_REQUIRED.issubset(set(rows[0].keys())):
        fn = set(rows[0].keys()) if rows else set()
        missing = PROBLEM_REQUIRED - fn
        raise SystemExit(f"문제지 CSV 헤더 부족: {sorted(missing)} — 필요: {sorted(PROBLEM_REQUIRED)}")
    return rows


def _load_gold_rows(path: Path) -> list[dict[str, str]]:
    rows = _load_csv_rows(path)
    if not rows or not GOLD_REQUIRED.issubset(set(rows[0].keys())):
        fn = set(rows[0].keys()) if rows else set()
        missing = GOLD_REQUIRED - fn
        raise SystemExit(f"정답지 CSV 헤더 부족: {sorted(missing)} — 필요: {sorted(GOLD_REQUIRED)}")
    return rows


def _month_key(r: dict[str, str]) -> tuple[int, int]:
    return (int(r["reporting_year"]), int(r["reporting_month"]))


def _norm_label_str(s: str) -> str:
    t = (s or "").strip().lower()
    if t in ("normal", "ok", "0", "neg", "negative"):
        return "normal"
    if t in ("anomaly", "abnormal", "1", "pos", "positive"):
        return "anomaly"
    raise ValueError(f"지원하지 않는 label: {s!r}")


def _align_gold_labels(
    problem_rows: list[dict[str, str]],
    gold_rows: list[dict[str, str]],
) -> list[str]:
    gold_by = {_month_key(r): r for r in gold_rows}
    y_true: list[str] = []
    for pr in problem_rows:
        k = _month_key(pr)
        gr = gold_by.get(k)
        if gr is None:
            raise SystemExit(f"정답지에 없는 월: {k[0]}-{k[1]:02d}")
        y_true.append(_norm_label_str(gr["label"]))
    return y_true


def _X_matrix(problem_rows: list[dict[str, str]]) -> np.ndarray:
    x6 = np.asarray([[float(r[c]) for c in CSV_FEATURE_COLS] for r in problem_rows], dtype=np.float64)
    return augment_features_6_to_8(x6)


def _scale(X: np.ndarray, mu: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    return (X - mu) / sigma


class TabularMLP(nn.Module):
    """epoch_train.TabularMLP 와 동일 구조 (체크포인트 호환)."""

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


def _load_model_ckpt(path: Path, device: torch.device) -> tuple[TabularMLP, np.ndarray, np.ndarray, list[str]]:
    try:
        try:
            ckpt = torch.load(path, map_location=device, weights_only=False)
        except TypeError:
            ckpt = torch.load(path, map_location=device)
    except Exception as e:
        raise SystemExit(f"체크포인트 로드 실패: {path}\n  ({e})") from e

    if not isinstance(ckpt, dict) or ckpt.get("version") != _CKPT_VERSION:
        raise SystemExit(
            f"지원하지 않는 체크포인트 형식 또는 version 불일치: {path} "
            f"(기대 version={_CKPT_VERSION!r})"
        )

    cols = ckpt.get("feature_columns") or FEATURE_NAMES_EXTENDED
    if list(cols) != FEATURE_NAMES_EXTENDED:
        raise SystemExit(
            f"체크포인트 feature_columns 가 문제지와 다릅니다.\n  ckpt: {cols}\n  기대: {FEATURE_NAMES_EXTENDED}"
        )

    n_feat = int(ckpt["n_features"])
    hidden = int(ckpt["hidden"])
    dropout = float(ckpt["dropout"])
    model = TabularMLP(n_feat, hidden, dropout).to(device)
    model.load_state_dict(ckpt["state_dict"], strict=True)
    model.eval()

    mu = np.asarray(ckpt["mu"], dtype=np.float64)
    sigma = np.asarray(ckpt["sigma"], dtype=np.float64)
    return model, mu, sigma, list(cols)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="dladapter(에포크 MLP) 단일 모델 — 문제지 vs 정답지 정확도",
    )
    parser.add_argument(
        "--problem",
        type=Path,
        default=_default_problem_csv(),
        help="문제지 CSV",
    )
    parser.add_argument(
        "--gold",
        type=Path,
        default=_default_gold_csv(),
        help="정답지 CSV",
    )
    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=_default_ckpt(),
        help="tabular_mlp.pt 경로 (기본: artifacts/dladapter/tabular_mlp.pt)",
    )
    parser.add_argument("--device", default="cpu", help="cpu 또는 cuda")
    parser.add_argument("-v", "--verbose", action="store_true", help="행별 예측 출력")
    args = parser.parse_args(argv)

    if not args.problem.is_file():
        print(f"문제지 없음: {args.problem}", file=sys.stderr)
        return 1
    if not args.gold.is_file():
        print(f"정답지 없음: {args.gold}", file=sys.stderr)
        return 1
    if not args.checkpoint.is_file():
        print(f"체크포인트 없음: {args.checkpoint}", file=sys.stderr)
        print("  먼저 실행: python aifixr/apps/anomaly/data/train/epoch_train.py", file=sys.stderr)
        return 1

    device = torch.device(args.device)
    model, mu, sigma, _ = _load_model_ckpt(args.checkpoint, device)

    problem_rows = _load_problem_rows(args.problem)
    gold_rows = _load_gold_rows(args.gold)
    y_true = _align_gold_labels(problem_rows, gold_rows)
    X = _X_matrix(problem_rows)
    Xs = _scale(X, mu, sigma)

    with torch.no_grad():
        logits = model(torch.from_numpy(Xs).float().to(device))
        pred_idx = logits.argmax(dim=-1).cpu().numpy()

    y_pred = ["normal" if int(p) == 0 else "anomaly" for p in pred_idx]

    n = len(y_true)
    correct = sum(1 for a, b in zip(y_true, y_pred) if a == b)
    acc = correct / n if n else 0.0

    tp = fp = tn = fn = 0
    for t, p in zip(y_true, y_pred):
        ta = t == "anomaly"
        pa = p == "anomaly"
        if ta and pa:
            tp += 1
        elif ta and not pa:
            fn += 1
        elif not ta and pa:
            fp += 1
        else:
            tn += 1

    print("=== accuracy (epoch MLP / dladapter) ===")
    print(f"체크포인트: {args.checkpoint}")
    print(f"문제지: {args.problem}")
    print(f"정답지: {args.gold}")
    print(f"표본 수: {n}")
    print(f"정확도: {correct}/{n} = {acc:.4f}")
    print(f"혼동행렬 (실제→예측, anomaly=양성): TN={tn} FP={fp} FN={fn} TP={tp}")
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    print(f"anomaly 기준 precision={prec:.4f} recall={rec:.4f} f1={f1:.4f}")

    if args.verbose:
        for i, (pr, t, p) in enumerate(zip(problem_rows, y_true, y_pred), start=2):
            mk = _month_key(pr)
            mark = "OK" if t == p else "XX"
            print(f"  CSV행 {i} {mk[0]}-{mk[1]:02d} [{mark}] true={t} pred={p}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
