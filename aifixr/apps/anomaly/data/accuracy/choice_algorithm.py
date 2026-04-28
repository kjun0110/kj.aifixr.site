"""
학습된 4종 탭ular 어댑터(joblib)로 문제지를 풀고 정답지와 정확도를 비교한다.

  cd kj
  python aifixr/apps/anomaly/data/accuracy/choice_algorithm.py

- 문제지: accuracy_eval_gold_2yr_2024_2025_test.csv (라벨 없음, 6특성)
- 정답지: accuracy_eval_gold_2yr_2024_2025_solve.csv (년·월로 문제지 행과 순서 매칭)
- 가중치: artifacts/adapter/*.joblib (run_train_four_tabular_adapters.py 산출)

의존성: scikit-learn, joblib, pandas (+ 학습 시와 동일하게 xgboost, lightgbm)
"""

from __future__ import annotations

import argparse
import csv
import sys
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

PROBLEM_REQUIRED = set(FEATURE_COLS)
GOLD_REQUIRED = {"label", "reporting_year", "reporting_month"}

ADAPTER_ORDER: list[tuple[str, str]] = [
    ("lightgbm", "LightGBM"),
    ("xgboost", "XGBoost"),
    ("random_forest", "Random Forest"),
    ("logistic_regression", "Logistic Regression"),
]


def _accuracy_dir() -> Path:
    return Path(__file__).resolve().parent


def _artifacts_adapter_dir() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "artifacts" / "adapter"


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


def _X_dataframe(problem_rows: list[dict[str, str]]) -> pd.DataFrame:
    return pd.DataFrame(
        [[float(r[c]) for c in FEATURE_COLS] for r in problem_rows],
        columns=FEATURE_COLS,
        dtype=np.float64,
    )


def _pred_to_label(p: Any) -> str:
    v = int(p)
    if v == 0:
        return "normal"
    if v == 1:
        return "anomaly"
    return "anomaly" if v else "normal"


def _eval_one_algorithm(
    name: str,
    estimator: Any,
    X: pd.DataFrame,
    y_true: list[str],
    *,
    verbose: bool,
    problem_rows: list[dict[str, str]],
) -> tuple[float, dict[str, int]]:
    y_pred = [_pred_to_label(x) for x in estimator.predict(X)]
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

    print(f"\n=== {name} ===")
    print(f"문제지 행 수: {n}  정확도: {correct}/{n} = {acc:.4f}")
    print(f"혼동행렬 (실제→예측, anomaly=양성): TN={tn} FP={fp} FN={fn} TP={tp}")
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    print(f"anomaly 기준 precision={prec:.4f} recall={rec:.4f} f1={f1:.4f}")

    if verbose:
        for i, (pr, t, p) in enumerate(zip(problem_rows, y_true, y_pred), start=2):
            mk = _month_key(pr)
            mark = "OK" if t == p else "XX"
            print(f"  행 {i} {mk[0]}-{mk[1]:02d} [{mark}] true={t} pred={p}")

    return acc, {"tp": tp, "fp": fp, "tn": tn, "fn": fn}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="4종 tabular joblib로 문제지 정확도 평가 (정답지와 비교)",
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
        "--adapter-dir",
        type=Path,
        default=_artifacts_adapter_dir(),
        help="joblib 폴더 (기본: artifacts/adapter)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="행별 예측 출력",
    )
    args = parser.parse_args(argv)

    try:
        import joblib
    except ImportError as e:
        raise SystemExit(f"joblib 필요: pip install joblib\n  ({e})") from e

    if not args.problem.is_file():
        print(f"문제지 없음: {args.problem}", file=sys.stderr)
        return 1
    if not args.gold.is_file():
        print(f"정답지 없음: {args.gold}", file=sys.stderr)
        return 1
    if not args.adapter_dir.is_dir():
        print(f"어댑터 폴더 없음: {args.adapter_dir}", file=sys.stderr)
        return 1

    problem_rows = _load_problem_rows(args.problem)
    gold_rows = _load_gold_rows(args.gold)
    y_true = _align_gold_labels(problem_rows, gold_rows)
    X = _X_dataframe(problem_rows)

    print("=== tabular adapters vs gold (4 algorithms) ===")
    print(f"문제지: {args.problem}")
    print(f"정답지: {args.gold}")
    print(f"어댑터: {args.adapter_dir}")

    results: list[tuple[str, float]] = []
    for key, display in ADAPTER_ORDER:
        path = args.adapter_dir / f"{key}.joblib"
        if not path.is_file():
            print(f"\n경고: 건너뜀 — 파일 없음: {path}", file=sys.stderr)
            continue
        try:
            est = joblib.load(path)
        except Exception as e:
            print(f"\n경고: 로드 실패 {path}: {e}", file=sys.stderr)
            continue
        acc, _ = _eval_one_algorithm(
            display,
            est,
            X,
            y_true,
            verbose=args.verbose,
            problem_rows=problem_rows,
        )
        results.append((display, acc))

    if not results:
        print("로드된 모델이 없습니다. run_train_four_tabular_adapters.py 로 먼저 학습하세요.", file=sys.stderr)
        return 1

    best = max(results, key=lambda x: x[1])
    print("\n=== 요약 (정확도 기준 최고) ===")
    for name, acc in sorted(results, key=lambda x: -x[1]):
        star = " *" if name == best[0] else ""
        print(f"  {name:<22}  {acc:.4f}{star}")
    print(f"  → {best[0]} ({best[1]:.4f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
