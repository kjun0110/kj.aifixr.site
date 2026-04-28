"""
`artifacts/adapter/lightgbm.joblib` 를 불러와 LightGBM `warm_start` 로 트리를 **추가** 학습한다.

run_train_four_tabular_adapters.py 가 저장한 LGBM 과 동일한 특성·DataFrame 입력을 사용한다.

  cd kj
  python aifixr/apps/anomaly/data/train/run_train_lightgbm_resume.py

  # 추가 트리 80개 (기본 50)
  python .../run_train_lightgbm_resume.py --extra-trees 80

기존 joblib 이 없으면 오류. 처음부터 학습하려면 --init (4종 스크립트와 같은 LGBM 하이퍼파라미터)

의존성: pip install lightgbm scikit-learn joblib pandas
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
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


def _new_lgbm_baseline(epochs: int):
    import lightgbm as lgb

    e = max(1, int(epochs))
    n_lgbm = max(1, round(150 * e))
    return lgb.LGBMClassifier(
        n_estimators=n_lgbm,
        max_depth=5,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        reg_lambda=1.0,
        random_state=42,
        n_jobs=-1,
        verbosity=-1,
    )


def _num_trees(est: object) -> int:
    b = getattr(est, "booster_", None)
    if b is None:
        return 0
    return int(b.num_trees())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="LightGBM joblib 이어서 학습 (warm_start) → artifacts/adapter/lightgbm.joblib",
    )
    parser.add_argument(
        "--train-csv",
        type=Path,
        default=_default_train_csv(),
        help="학습 CSV",
    )
    parser.add_argument(
        "--adapter-dir",
        type=Path,
        default=_default_adapter_dir(),
        help="adapter 폴더 (기본: artifacts/adapter)",
    )
    parser.add_argument(
        "--extra-trees",
        type=int,
        default=50,
        help="기존 부스터에 추가할 트리 개수 (warm_start)",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="lightgbm.joblib 가 없을 때 처음부터 학습 (없으면 오류)",
    )
    parser.add_argument(
        "--init-epochs",
        type=int,
        default=1,
        help="--init 시 n_estimators = round(150×epochs) (run_train_four_tabular_adapters 와 동일 스케일)",
    )
    args = parser.parse_args(argv)

    if args.extra_trees < 1:
        print("--extra-trees 는 1 이상이어야 합니다.", file=sys.stderr)
        return 1

    try:
        import lightgbm as lgb  # noqa: F401
    except ImportError as e:
        raise SystemExit(f"LightGBM 필요: pip install lightgbm\n  ({e})") from e

    if not args.train_csv.is_file():
        print(f"학습 CSV 없음: {args.train_csv}", file=sys.stderr)
        return 1

    args.adapter_dir.mkdir(parents=True, exist_ok=True)
    lgb_path = args.adapter_dir / "lightgbm.joblib"
    X, y = _load_xy(args.train_csv)

    if not lgb_path.is_file():
        if not args.init:
            print(f"어댑터 없음: {lgb_path}", file=sys.stderr)
            print("  먼저 run_train_four_tabular_adapters.py 로 학습하거나, --init 으로 새로 학습하세요.", file=sys.stderr)
            return 1
        est = _new_lgbm_baseline(args.init_epochs)
        est.fit(X, y)
        joblib.dump(est, lgb_path)
        n_after = _num_trees(est)
        print(f"[init] 새 LightGBM 학습 → 저장: {lgb_path}  (트리 수≈{n_after})")
        _write_manifest(args.adapter_dir, args.train_csv, lgb_path, 0, n_after, False, args.extra_trees)
        return 0

    est = joblib.load(lgb_path)
    if type(est).__name__ != "LGBMClassifier":
        raise SystemExit(f"LightGBM joblib 이 아닙니다: {type(est).__name__}")

    n_before = _num_trees(est)
    if n_before < 1:
        raise SystemExit("불러온 모델이 학습되지 않았습니다 (트리 0). --init 으로 다시 학습하세요.")

    n_target = n_before + int(args.extra_trees)
    est.set_params(warm_start=True, n_estimators=n_target)
    est.fit(X, y)
    n_after = _num_trees(est)

    joblib.dump(est, lgb_path)
    print(f"이어서 학습 완료: {lgb_path}")
    print(f"  트리 수: {n_before} → {n_after} (목표 상한 n_estimators={n_target})")
    _write_manifest(args.adapter_dir, args.train_csv, lgb_path, n_before, n_after, True, args.extra_trees)
    return 0


def _write_manifest(
    adapter_dir: Path,
    train_csv: Path,
    lgb_path: Path,
    n_before: int,
    n_after: int,
    resumed: bool,
    extra_trees: int,
) -> None:
    p = adapter_dir / "lightgbm_resume_manifest.json"
    payload = {
        "schema_version": 1,
        "script": "run_train_lightgbm_resume.py",
        "adapter_kind": "lightgbm_warm_start",
        "train_csv": str(train_csv.resolve()),
        "lightgbm_joblib": str(lgb_path.resolve()),
        "trees_before": n_before,
        "trees_after": n_after,
        "extra_trees_requested": extra_trees,
        "resumed": resumed,
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"기록: {p}")


if __name__ == "__main__":
    raise SystemExit(main())
