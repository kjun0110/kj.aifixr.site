"""
문제지 vs 정답지로 **학습된 MLP·FT** 정확도를 각각 측정한다 (학습 없음).

- 문제지: 라벨 없음 — 기본 `accuracy_eval_gold_2yr_2024_2025_test.csv`
- 정답지: 라벨 포함 — 기본 `accuracy_eval_gold_2yr_2024_2025_solve.csv`
- 가중치: `artifacts/dladapter/tabular_mlp.pt`, `artifacts/FT-transformer/ft_transformer_trained.pt`
  (학습은 `data/train/epoch_train.py`; 문제지는 6열이어도 추론 전에 전력/생산·폐기물/생산 파생 2열을 붙여 8특성 v2와 맞춤)

  cd kj
  python aifixr/apps/anomaly/data/accuracy/run_pretrain_accuracy_check.py
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

_TRAIN_DIR = Path(__file__).resolve().parent.parent / "train"
if str(_TRAIN_DIR) not in sys.path:
    sys.path.insert(0, str(_TRAIN_DIR))
_KJ_ROOT = Path(__file__).resolve().parents[5]
if str(_KJ_ROOT) not in sys.path:
    sys.path.insert(0, str(_KJ_ROOT))
from aifixr.apps.anomaly.tabular_features import augment_features_6_to_8  # noqa: E402
import ft_transformer_train as ftt  # noqa: E402
import tabular_mlp_checkpoint as mlp_ckpt  # noqa: E402

PROBLEM_FEATURE_COLS = [
    "reporting_year",
    "reporting_month",
    "electricity_mwh",
    "waste_ton",
    "production_qty",
    "temperature_c",
]

GOLD_REQUIRED = {
    "label",
    *PROBLEM_FEATURE_COLS,
    "contract_power_mwh",
    "facility_capacity_mwh",
}

PROBLEM_REQUIRED = set(PROBLEM_FEATURE_COLS)


def _default_problem_csv() -> Path:
    return Path(__file__).resolve().parent / "accuracy_eval_gold_2yr_2024_2025_test.csv"


def _default_gold_csv() -> Path:
    return Path(__file__).resolve().parent / "accuracy_eval_gold_2yr_2024_2025_solve.csv"


def _norm_label(s: str) -> str:
    t = (s or "").strip().lower()
    if t in ("normal", "ok", "0", "neg", "negative"):
        return "normal"
    if t in ("anomaly", "abnormal", "1", "pos", "positive"):
        return "anomaly"
    raise ValueError(f"지원하지 않는 label: {s!r} (normal|anomaly)")


def _load_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _load_gold_rows(path: Path) -> list[dict[str, str]]:
    rows = _load_csv_rows(path)
    if not rows or not GOLD_REQUIRED.issubset(set(rows[0].keys())):
        fn = set(rows[0].keys()) if rows else set()
        missing = GOLD_REQUIRED - fn
        raise SystemExit(f"정답지 CSV 헤더 부족: {sorted(missing)} — 필요: {sorted(GOLD_REQUIRED)}")
    return rows


def _load_problem_rows(path: Path) -> list[dict[str, str]]:
    rows = _load_csv_rows(path)
    if not rows or not PROBLEM_REQUIRED.issubset(set(rows[0].keys())):
        fn = set(rows[0].keys()) if rows else set()
        missing = PROBLEM_REQUIRED - fn
        raise SystemExit(f"문제지 CSV 헤더 부족: {sorted(missing)} — 필요: {sorted(PROBLEM_REQUIRED)}")
    return rows


def _month_key(r: dict[str, str]) -> tuple[int, int]:
    return (int(r["reporting_year"]), int(r["reporting_month"]))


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
        y_true.append(_norm_label(gr["label"]))
    return y_true


def _X_from_problem_rows(rows: list[dict[str, str]]) -> np.ndarray:
    x6 = np.asarray([[float(r[c]) for c in PROBLEM_FEATURE_COLS] for r in rows], dtype=np.float64)
    return augment_features_6_to_8(x6)


def _print_report(
    y_true: list[str],
    y_pred: list[str],
    *,
    model_title: str,
    problem_path: Path,
    gold_path: Path,
) -> None:
    n = len(y_true)
    correct = sum(1 for a, b in zip(y_true, y_pred) if a == b)
    print(f"\n=== pretrain accuracy ({model_title}) ===")
    print(f"문제지: {problem_path}")
    print(f"정답지: {gold_path}")
    print(f"표본 수: {n}")
    print(f"정확도: {correct}/{n} = {correct / n:.4f}")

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
    print(f"혼동행렬 (실제→예측, anomaly=양성): TN={tn} FP={fp} FN={fn} TP={tp}")

    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    print(f"anomaly 기준 precision={prec:.4f} recall={rec:.4f} f1={f1:.4f}")

    for i, (t, p) in enumerate(zip(y_true, y_pred), start=2):
        mark = "OK" if t == p else "XX"
        print(f"  CSV행 {i} [{mark}] true={t} pred={p}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="문제지·정답지 정확도 — dladapter MLP + FT-Transformer (체크포인트 로드만)",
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
    parser.add_argument("--device", default="cpu", help="torch device (기본 cpu)")
    parser.add_argument(
        "--mlp-ckpt",
        type=Path,
        default=None,
        help="MLP 체크포인트 (기본: artifacts/dladapter/tabular_mlp.pt)",
    )
    parser.add_argument(
        "--ft-ckpt",
        type=Path,
        default=None,
        help="FT 체크포인트 (기본: artifacts/FT-transformer/ft_transformer_trained.pt)",
    )
    args = parser.parse_args(argv)

    problem_path = args.problem
    gold_path = args.gold
    if not problem_path.is_file():
        print(f"문제지 CSV 없음: {problem_path}", file=sys.stderr)
        return 1
    if not gold_path.is_file():
        print(f"정답지 CSV 없음: {gold_path}", file=sys.stderr)
        return 1

    problem_rows = _load_problem_rows(problem_path)
    gold_rows = _load_gold_rows(gold_path)
    y_true = _align_gold_labels(problem_rows, gold_rows)
    X_test = _X_from_problem_rows(problem_rows)
    n_feat = X_test.shape[1]

    mlp_path = args.mlp_ckpt if args.mlp_ckpt is not None else mlp_ckpt.default_mlp_checkpoint_path()
    ft_path = args.ft_ckpt if args.ft_ckpt is not None else ftt.default_ft_checkpoint_path()

    any_report = False

    if mlp_path.is_file():
        loaded_mlp = mlp_ckpt.load_mlp_checkpoint(mlp_path, args.device)
        if loaded_mlp is None:
            print(
                f"경고: MLP 체크포인트를 읽지 못했습니다 (형식·버전): {mlp_path}",
                file=sys.stderr,
            )
        else:
            m_model, m_mu, m_sigma = loaded_mlp
            if int(m_mu.shape[0]) != n_feat:
                print(
                    f"경고: MLP 특성 수 불일치 — 스킵 ({mlp_path})",
                    file=sys.stderr,
                )
            else:
                raw = mlp_ckpt.predict_labels_binary(
                    m_model,
                    m_mu,
                    m_sigma,
                    X_test,
                    device=args.device,
                )
                y_pred = ["normal" if int(p) == 0 else "anomaly" for p in raw]
                _print_report(
                    y_true,
                    y_pred,
                    model_title="dladapter (tabular_mlp)",
                    problem_path=problem_path,
                    gold_path=gold_path,
                )
                any_report = True
    else:
        print(
            f"경고: MLP 체크포인트 없음: {mlp_path} — epoch_train.py 로 학습하세요.",
            file=sys.stderr,
        )

    if ft_path.is_file():
        loaded_ft = ftt.load_ft_checkpoint(ft_path, args.device)
        if loaded_ft is None:
            print(
                f"경고: FT 체크포인트를 읽지 못했습니다 (형식·버전): {ft_path}",
                file=sys.stderr,
            )
        else:
            f_model, f_mu, f_sigma = loaded_ft
            if f_model.n_features != n_feat:
                print(
                    f"경고: FT 특성 수 불일치 — 스킵 ({ft_path})",
                    file=sys.stderr,
                )
            else:
                raw = ftt.predict_labels_binary(
                    f_model,
                    f_mu,
                    f_sigma,
                    X_test,
                    device=args.device,
                )
                y_pred = ["normal" if int(p) == 0 else "anomaly" for p in raw]
                _print_report(
                    y_true,
                    y_pred,
                    model_title="FT-Transformer",
                    problem_path=problem_path,
                    gold_path=gold_path,
                )
                any_report = True
    else:
        print(
            f"경고: FT 체크포인트 없음: {ft_path} — epoch_train.py 로 학습하세요.",
            file=sys.stderr,
        )

    if not any_report:
        print(
            "\n둘 다 로드할 수 없습니다. 다음으로 학습 후 다시 실행하세요.\n"
            "  cd kj && python aifixr/apps/anomaly/data/train/epoch_train.py",
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
