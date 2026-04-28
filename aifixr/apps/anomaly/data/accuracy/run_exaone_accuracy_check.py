"""
문제지 CSV로 EXAONE(선택: PEFT 어댑터) 이상치 탐지 후, 정답지와 맞춰 정확도를 계산한다.

- 문제지: 라벨 없음 — 기본 `accuracy_eval_gold_2yr_2024_2025_test.csv`
- 정답지: 라벨 포함 — 기본 `accuracy_eval_gold_2yr_2024_2025_solve.csv`
- 베이스: `artifacts/exaone-4.0-1.2b`
- (선택) QLoRA 학습 어댑터: `artifacts/exaone_adapter`

  cd kj
  pip install "transformers>=4.54.0" accelerate
  # 어댑터 쓸 때: pip install peft
  python aifixr/apps/anomaly/data/accuracy/run_exaone_accuracy_check.py
  # 기본: CUDA GPU 필수. CPU만 쓸 때: --device cpu

  python .../run_exaone_accuracy_check.py --gpu-id 0
  python .../run_exaone_accuracy_check.py --adapter aifixr/apps/anomaly/artifacts/exaone_adapter
"""

from __future__ import annotations

import argparse
import csv
import inspect
import json
import re
import sys
from pathlib import Path

_ANOMALY_ROOT = Path(__file__).resolve().parent.parent.parent
_ARTIFACTS = _ANOMALY_ROOT / "artifacts"
_DEFAULT_BASE = _ARTIFACTS / "exaone-4.0-1.2b"
_DEFAULT_ADAPTER = _ARTIFACTS / "exaone_adapter"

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


def _user_content(row: dict[str, str]) -> str:
    """`run_train_exaone_qlora_training_csv.py` 와 동일 프롬프트."""
    lines = [
        "다음 공장 에너지·폐기물·생산·기온 지표만 보고 이상 여부를 판단하세요.",
        "답은 반드시 한 단어로만: normal 또는 anomaly",
        "",
    ]
    for c in PROBLEM_FEATURE_COLS:
        lines.append(f"{c}: {row[c]}")
    return "\n".join(lines)


def _parse_pred(generated: str) -> str | None:
    """생성 텍스트에서 normal / anomaly 추출."""
    t = (generated or "").strip().lower()
    if not t:
        return None
    first = re.split(r"[\s\n,.;:!?]+", t, maxsplit=1)[0]
    if first in ("normal", "anomaly"):
        return first
    if "anomaly" in t and "normal" not in t.split()[:3]:
        return "anomaly"
    if re.search(r"\banomaly\b", t):
        return "anomaly"
    if re.search(r"\bnormal\b", t):
        return "normal"
    return None


def _from_pretrained_dtype_kw(
    model_cls, dtype, *, transformers_version: str
) -> dict:
    """Transformers 5+ 는 dtype 권장; 시그니처에 dtype이 없을 수 있어 버전으로 판별."""
    major = transformers_version.strip().split(".", maxsplit=1)[0]
    if major.isdigit() and int(major) >= 5:
        return {"dtype": dtype, "low_cpu_mem_usage": True}
    try:
        sig = inspect.signature(model_cls.from_pretrained)
        if "dtype" in sig.parameters:
            return {"dtype": dtype, "low_cpu_mem_usage": True}
    except Exception:
        pass
    return {"torch_dtype": dtype, "low_cpu_mem_usage": True}


def _print_report(
    y_true: list[str],
    y_pred: list[str],
    *,
    model_title: str,
    problem_path: Path,
    gold_path: Path,
    raw_snippets: list[str | None],
) -> None:
    n = len(y_true)
    correct = sum(1 for a, b in zip(y_true, y_pred) if a == b)
    print(f"\n=== EXAONE accuracy ({model_title}) ===")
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

    for i, (t, p, raw) in enumerate(zip(y_true, y_pred, raw_snippets), start=2):
        mark = "OK" if t == p else "XX"
        snippet = (raw or "").replace("\n", " ")[:80]
        print(f"  CSV행 {i} [{mark}] true={t} pred={p}  (생성: {snippet!r})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="EXAONE(±PEFT) 문제지·정답지 이상치 분류 정확도",
    )
    parser.add_argument("--problem", type=Path, default=_default_problem_csv())
    parser.add_argument("--gold", type=Path, default=_default_gold_csv())
    parser.add_argument("--base-model", type=Path, default=_DEFAULT_BASE, help="로컬 EXAONE 스냅샷")
    parser.add_argument(
        "--adapter",
        type=Path,
        default=None,
        help="PEFT 어댑터 디렉터리 (없으면 베이스만)",
    )
    parser.add_argument("--max-new-tokens", type=int, default=24)
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="결과 요약 JSON 저장 경로",
    )
    parser.add_argument(
        "--device",
        choices=("cuda", "auto", "cpu"),
        default="cuda",
        help="cuda(기본): GPU 필수 | auto: CUDA 있으면 GPU 없으면 CPU | cpu: 강제 CPU",
    )
    parser.add_argument(
        "--gpu-id",
        type=int,
        default=0,
        help="CUDA 사용 시 GPU 인덱스 (기본 0)",
    )
    args = parser.parse_args(argv)

    try:
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as e:
        print("필요: pip install torch transformers>=4.54 accelerate", file=sys.stderr)
        print(e, file=sys.stderr)
        return 1

    base = args.base_model.resolve()
    if not (base / "config.json").is_file():
        print(f"베이스 모델 없음: {base}", file=sys.stderr)
        return 1

    problem_path = args.problem.resolve()
    gold_path = args.gold.resolve()
    if not problem_path.is_file():
        print(f"문제지 없음: {problem_path}", file=sys.stderr)
        return 1
    if not gold_path.is_file():
        print(f"정답지 없음: {gold_path}", file=sys.stderr)
        return 1

    problem_rows = _load_problem_rows(problem_path)
    gold_rows = _load_gold_rows(gold_path)
    y_true = _align_gold_labels(problem_rows, gold_rows)

    tokenizer = AutoTokenizer.from_pretrained(str(base), trust_remote_code=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    cuda_ok = torch.cuda.is_available()
    if args.device == "cuda":
        if not cuda_ok:
            print(
                "오류: --device cuda 인데 CUDA를 쓸 수 없습니다. "
                "PyTorch CUDA 빌드인지 확인하세요 (python -c \"import torch; print(torch.cuda.is_available())\").",
                file=sys.stderr,
            )
            return 1
        use_cuda = True
    elif args.device == "cpu":
        use_cuda = False
    else:
        use_cuda = cuda_ok

    if use_cuda and args.gpu_id >= torch.cuda.device_count():
        print(
            f"오류: --gpu-id={args.gpu_id} 인데 사용 가능 GPU는 {torch.cuda.device_count()}개입니다.",
            file=sys.stderr,
        )
        return 1

    if use_cuda:
        dtype = (
            torch.bfloat16
            if torch.cuda.is_bf16_supported()
            else torch.float16
        )
        dt_kw = _from_pretrained_dtype_kw(
            AutoModelForCausalLM,
            dtype,
            transformers_version=transformers.__version__,
        )
        load_kw: dict = {
            "trust_remote_code": True,
            "device_map": {"": args.gpu_id},
            **dt_kw,
        }
        device_label = f"cuda:{args.gpu_id}"
    else:
        dtype = torch.float32
        dt_kw = _from_pretrained_dtype_kw(
            AutoModelForCausalLM,
            dtype,
            transformers_version=transformers.__version__,
        )
        load_kw = {
            "trust_remote_code": True,
            "device_map": None,
            **dt_kw,
        }
        device_label = "cpu"

    print(f"[run_exaone_accuracy_check] device={device_label} dtype={dtype}")

    try:
        model = AutoModelForCausalLM.from_pretrained(str(base), **load_kw)
    except RuntimeError as e:
        if "out of memory" in str(e).lower():
            print(
                "GPU 메모리 부족(OOM). --device cpu 로 시도하거나 다른 프로그램을 종료하세요.",
                file=sys.stderr,
            )
        raise
    if not use_cuda:
        model = model.to(dtype)

    adapter_title = "base"
    if args.adapter is not None:
        ad = args.adapter.resolve()
        if (ad / "adapter_config.json").is_file():
            try:
                from peft import PeftModel
            except ImportError:
                print("어댑터 사용 시: pip install peft", file=sys.stderr)
                return 1
            model = PeftModel.from_pretrained(model, str(ad))
            adapter_title = f"base+{ad.name}"
        elif ad.exists():
            print(f"adapter_config.json 없음: {ad}", file=sys.stderr)
            return 1

    model.eval()
    device = next(model.parameters()).device

    y_pred: list[str] = []
    raw_snippets: list[str | None] = []
    with torch.inference_mode():
        for row in problem_rows:
            user = _user_content(row)
            messages = [{"role": "user", "content": user}]
            if getattr(tokenizer, "chat_template", None) is None:
                print("토크나이저 chat_template 없음", file=sys.stderr)
                return 1
            prompt = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
            )
            inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False)
            inputs = {k: v.to(device) for k, v in inputs.items()}
            out = model.generate(
                **inputs,
                max_new_tokens=args.max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id,
            )
            gen_ids = out[0, inputs["input_ids"].shape[1] :]
            text = tokenizer.decode(gen_ids, skip_special_tokens=True)
            raw_snippets.append(text.strip() or None)
            parsed = _parse_pred(text)
            # 파싱 실패 시 임의로 normal 넣지 않음 (항상 오답 처리)
            y_pred.append(parsed if parsed is not None else "unparsed")

    title = f"EXAONE-4.0-1.2B ({adapter_title})"
    _print_report(y_true, y_pred, model_title=title, problem_path=problem_path, gold_path=gold_path, raw_snippets=raw_snippets)

    if args.json_out:
        n = len(y_true)
        correct = sum(1 for a, b in zip(y_true, y_pred) if a == b)
        payload = {
            "model": title,
            "problem_csv": str(problem_path),
            "gold_csv": str(gold_path),
            "n": n,
            "accuracy": correct / n if n else 0.0,
            "correct": correct,
            "rows": [
                {
                    "line": i + 2,
                    "year": int(problem_rows[i]["reporting_year"]),
                    "month": int(problem_rows[i]["reporting_month"]),
                    "true": y_true[i],
                    "pred": y_pred[i],
                    "raw": raw_snippets[i],
                }
                for i in range(n)
            ],
        }
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON 저장: {args.json_out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
