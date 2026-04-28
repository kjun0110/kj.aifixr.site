"""
training.csv 로 4종 탭ular 분류기를 학습해 `artifacts/adapter/` 에 저장한다.

알고리즘 (추천 순):
  1. LightGBM
  2. XGBoost
  3. Random Forest
  4. Logistic Regression (StandardScaler 포함 파이프라인)

  cd kj
  python aifixr/apps/anomaly/data/train/run_train_four_tabular_adapters.py
  (동일: 기본이 학습 모드. 끄려면 --no-train)

에포크: 트리·로지스틱에는 딥러닝식 에포크가 없어, `--epochs`(기본 1) 로 학습 예산을 한 번에 맞춘다.
  - LightGBM/XGBoost/RF: n_estimators = 기본값 × epochs (최소 1)
  - LogisticRegression: max_iter = 기본값 × epochs (최소 100)
비교 지표: 기본은 단일 stratified 홀드아웃(한 번 분할·각 모델 1회 학습). 다중 fold 는 `--kfold`

산출물 (기본: aifixr/apps/anomaly/artifacts/adapter/):
  - lightgbm.joblib, xgboost.joblib, random_forest.joblib, logistic_regression.joblib
  - benchmark_results.json, adapter_train_manifest.json

FT-Transformer + LoRA 는 PyTorch 쪽 별도 파이프라인이며, 본 스크립트는 sklearn joblib 어댑터만
다룬다. 딥러닝 체크포인트는 `artifacts/FT-transformer/` 등에 두는 식으로 분리하면 된다.

의존성: pip install xgboost lightgbm scikit-learn joblib pandas
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

FEATURE_COLS = [
    "reporting_year",
    "reporting_month",
    "electricity_mwh",
    "waste_ton",
    "production_qty",
    "temperature_c",
]

REQUIRED = {"label", *FEATURE_COLS}


def _artifacts_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "artifacts"


def _default_adapter_dir() -> Path:
    return _artifacts_root() / "adapter"


def _default_train_csv() -> Path:
    return Path(__file__).resolve().parent / "training.csv"


def _norm_label(s: str) -> int:
    t = (s or "").strip().lower()
    if t in ("normal", "ok", "0"):
        return 0
    if t in ("anomaly", "abnormal", "1"):
        return 1
    raise ValueError(f"지원하지 않는 label: {s!r}")


def _load_xy(path: Path) -> tuple[pd.DataFrame, np.ndarray]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise SystemExit(f"CSV 비어 있음: {path}")
    keys = set(rows[0].keys())
    if not REQUIRED.issubset(keys):
        raise SystemExit(f"CSV 헤더 부족: {sorted(REQUIRED - keys)} — 파일: {path}")
    X = pd.DataFrame(
        [[float(r[c]) for c in FEATURE_COLS] for r in rows],
        columns=FEATURE_COLS,
        dtype=np.float64,
    )
    y = np.array([_norm_label(r["label"]) for r in rows], dtype=np.int64)
    return X, y


@dataclass
class ModelSpec:
    key: str
    display_name: str
    builder: Any


def _build_models(epochs: int) -> list[ModelSpec]:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    try:
        import xgboost as xgb
    except ImportError as e:
        raise SystemExit(f"XGBoost 필요: pip install xgboost\n  ({e})") from e
    try:
        import lightgbm as lgb
    except ImportError as e:
        raise SystemExit(f"LightGBM 필요: pip install lightgbm\n  ({e})") from e

    e = max(1, int(epochs))
    n_lgbm = max(1, round(150 * e))
    n_xgb = max(1, round(120 * e))
    n_rf = max(1, round(300 * e))
    max_iter_lr = max(100, round(3000 * e))

    return [
        ModelSpec(
            "lightgbm",
            "LightGBM",
            lambda: lgb.LGBMClassifier(
                n_estimators=n_lgbm,
                max_depth=5,
                learning_rate=0.06,
                subsample=0.85,
                colsample_bytree=0.85,
                reg_lambda=1.0,
                random_state=42,
                n_jobs=-1,
                verbosity=-1,
            ),
        ),
        ModelSpec(
            "xgboost",
            "XGBoost",
            lambda: xgb.XGBClassifier(
                n_estimators=n_xgb,
                max_depth=4,
                learning_rate=0.08,
                subsample=0.85,
                colsample_bytree=0.85,
                reg_lambda=1.5,
                random_state=42,
                n_jobs=-1,
                eval_metric="logloss",
            ),
        ),
        ModelSpec(
            "random_forest",
            "RandomForest",
            lambda: RandomForestClassifier(
                n_estimators=n_rf,
                max_depth=12,
                min_samples_leaf=2,
                random_state=42,
                n_jobs=-1,
                class_weight="balanced_subsample",
            ),
        ),
        ModelSpec(
            "logistic_regression",
            "LogisticRegression",
            lambda: Pipeline(
                [
                    ("scaler", StandardScaler()),
                    (
                        "clf",
                        LogisticRegression(
                            max_iter=max_iter_lr,
                            class_weight="balanced",
                            random_state=42,
                            solver="lbfgs",
                        ),
                    ),
                ]
            ),
        ),
    ]


def _cv_folds(y: np.ndarray) -> int:
    _, counts = np.unique(y, return_counts=True)
    m = int(counts.min())
    return max(2, min(5, m))


def _run_benchmark_kfold(
    X: pd.DataFrame,
    y: np.ndarray,
    specs: list[ModelSpec],
) -> list[dict[str, Any]]:
    from sklearn.model_selection import StratifiedKFold, cross_val_score

    n_splits = _cv_folds(y)
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
    out: list[dict[str, Any]] = []
    for spec in specs:
        est = spec.builder()
        scores = cross_val_score(est, X, y, cv=cv, scoring="accuracy", n_jobs=-1)
        out.append(
            {
                "key": spec.key,
                "display_name": spec.display_name,
                "benchmark_mode": "kfold",
                "cv_folds": n_splits,
                "accuracy_mean": float(np.mean(scores)),
                "accuracy_std": float(np.std(scores)),
            }
        )
    return out


def _run_benchmark_holdout(
    X: pd.DataFrame,
    y: np.ndarray,
    specs: list[ModelSpec],
    *,
    test_size: float,
    seed: int,
) -> list[dict[str, Any]]:
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        stratify=y,
        random_state=seed,
    )
    out: list[dict[str, Any]] = []
    for spec in specs:
        est = spec.builder()
        est.fit(X_train, y_train)
        y_pred = est.predict(X_test)
        acc = float(accuracy_score(y_test, y_pred))
        out.append(
            {
                "key": spec.key,
                "display_name": spec.display_name,
                "benchmark_mode": "holdout",
                "cv_folds": 1,
                "test_size": test_size,
                "accuracy_mean": acc,
                "accuracy_std": 0.0,
                "n_train": int(X_train.shape[0]),
                "n_test": int(X_test.shape[0]),
            }
        )
    return out


def _save_models(
    X: pd.DataFrame,
    y: np.ndarray,
    specs: list[ModelSpec],
    adapter_dir: Path,
) -> dict[str, Path]:
    import joblib

    paths: dict[str, Path] = {}
    for spec in specs:
        est = spec.builder()
        est.fit(X, y)
        p = adapter_dir / f"{spec.key}.joblib"
        joblib.dump(est, p)
        paths[spec.key] = p
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="LightGBM / XGBoost / RF / LogReg — 4종 탭ular 어댑터 학습 → artifacts/adapter",
    )
    parser.add_argument(
        "--train",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="학습 실행 (기본: 켜짐). 이 스크립트와 같은 폴더의 training.csv(또는 --train-csv) 사용",
    )
    parser.add_argument(
        "--train-csv",
        type=Path,
        default=None,
        help="학습 CSV (기본: data/train/training.csv)",
    )
    parser.add_argument(
        "--adapter-dir",
        type=Path,
        default=None,
        help="산출 폴더 (기본: artifacts/adapter)",
    )
    parser.add_argument(
        "--epochs",
        type=int,
        default=1,
        help="학습 예산 배수 (기본 1 = 기존과 동일 규모). 트리 n_estimators·로지스틱 max_iter에 곱함",
    )
    parser.add_argument(
        "--kfold",
        action="store_true",
        help="비교 지표를 StratifiedKFold CV 로 계산 (기본은 단일 홀드아웃 1회)",
    )
    parser.add_argument(
        "--holdout-test-size",
        type=float,
        default=0.2,
        help="홀드아웃 검증 비율 (기본 0.2, --kfold 일 때 무시)",
    )
    args = parser.parse_args(argv)

    if not args.train:
        parser.print_help()
        return 0

    train_path = args.train_csv or _default_train_csv()
    if not train_path.is_file():
        print(f"학습 CSV 없음: {train_path}", file=sys.stderr)
        return 1

    try:
        import sklearn  # noqa: F401
    except ImportError as e:
        raise SystemExit(f"scikit-learn 필요: pip install scikit-learn joblib pandas\n  ({e})") from e

    adapter = args.adapter_dir if args.adapter_dir is not None else _default_adapter_dir()
    adapter.mkdir(parents=True, exist_ok=True)

    if args.epochs < 1:
        print("--epochs 는 1 이상이어야 합니다.", file=sys.stderr)
        return 1
    if not args.kfold and not (0.0 < args.holdout_test_size < 1.0):
        print("--holdout-test-size 는 0~1 사이여야 합니다.", file=sys.stderr)
        return 1

    X, y = _load_xy(train_path)
    specs = _build_models(args.epochs)
    if args.kfold:
        bench = _run_benchmark_kfold(X, y, specs)
        bench_mode = "kfold"
    else:
        bench = _run_benchmark_holdout(
            X,
            y,
            specs,
            test_size=args.holdout_test_size,
            seed=42,
        )
        bench_mode = "holdout"
    best = max(bench, key=lambda r: r["accuracy_mean"])
    paths = _save_models(X, y, specs, adapter)

    bench_path = adapter / "benchmark_results.json"
    bench_payload = {
        "schema_version": 2,
        "script": "run_train_four_tabular_adapters.py",
        "metric": "accuracy",
        "epochs": int(args.epochs),
        "benchmark_mode": bench_mode,
        "holdout_test_size": None if args.kfold else float(args.holdout_test_size),
        "train_csv": str(train_path.resolve()),
        "n_samples": int(X.shape[0]),
        "feature_columns": FEATURE_COLS,
        "positive_class": "anomaly",
        "algorithms_order": ["lightgbm", "xgboost", "random_forest", "logistic_regression"],
        "results": bench,
        "best_key": best["key"],
        "best_display_name": best["display_name"],
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "saved_models": {k: str(v.resolve()) for k, v in paths.items()},
        "note_ft_transformer": "FT-Transformer+LoRA는 본 스크립트와 별도. sklearn 어댑터만 adapter/에 저장.",
        "note_epochs": "tabular 모델은 n_estimators/max_iter에 epochs를 곱해 예산을 맞춤. 딥러닝 에포크와는 다름.",
    }
    bench_path.write_text(json.dumps(bench_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest_path = adapter / "adapter_train_manifest.json"
    manifest = {
        "schema_version": 3,
        "status": "trained_tabular_four",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "artifacts_root": str(_artifacts_root().resolve()),
        "adapter_output_dir": str(adapter.resolve()),
        "train_script": "run_train_four_tabular_adapters.py",
        "algorithms": ["lightgbm", "xgboost", "random_forest", "logistic_regression"],
        "last_train_csv": str(train_path.resolve()),
        "best_adapter_key": best["key"],
        "benchmark_results": str(bench_path.resolve()),
        "epochs": int(args.epochs),
        "benchmark_mode": bench_mode,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.kfold:
        title = "=== 4-algorithm CV accuracy (StratifiedKFold) ==="
    else:
        title = (
            f"=== 4-algorithm holdout accuracy (single split, test_size={args.holdout_test_size}, epochs={args.epochs}) ==="
        )
    print(f"\n{title}")
    for r in sorted(bench, key=lambda x: -x["accuracy_mean"]):
        print(
            f"  {r['display_name']:<22}  mean={r['accuracy_mean']:.4f}  "
            f"std={r['accuracy_std']:.4f}  (folds={r['cv_folds']})"
        )
    print(f"\nBest (by mean accuracy): {best['display_name']} ({best['key']})")
    print(f"Saved joblibs: {adapter.resolve()}")
    print(f"Benchmark: {bench_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
