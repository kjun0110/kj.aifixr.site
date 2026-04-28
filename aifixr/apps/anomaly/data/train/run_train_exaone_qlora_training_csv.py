"""
training.csv(탭ular 이상치 라벨)로 로컬 EXAONE 4.0 1.2B 에 **QLoRA** 어댑터만 학습·저장한다.

  cd kj
  pip install "transformers>=4.54.0" peft bitsandbytes accelerate
  python aifixr/apps/anomaly/data/train/run_train_exaone_qlora_training_csv.py

기본 경로:
  - 베이스: aifixr/apps/anomaly/artifacts/exaone-4.0-1.2b
  - CSV:    동일 폴더 training.csv
  - 출력:   aifixr/apps/anomaly/artifacts/exaone_adapter

  # 같은 폴더에 저장된 어댑터 가중치 이어서 학습
  python .../run_train_exaone_qlora_training_csv.py --resume

  # 다른 디렉터리에서 불러와 학습 후 --out 에 저장
  python .../run_train_exaone_qlora_training_csv.py --resume-from path/to/adapter

**CUDA GPU 필수** (CPU로 로드·학습하지 않음). 4bit 실패 시 GPU에서만 --no-4bit 로 BF16+LoRA.

의존: torch(CUDA), transformers>=4.54, peft, bitsandbytes(4bit 시), accelerate 권장
"""

from __future__ import annotations

import argparse
import csv
import inspect
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Dataset

_TRAIN_DIR = Path(__file__).resolve().parent
_ANOMALY_ROOT = _TRAIN_DIR.parent.parent  # .../anomaly
_ARTIFACTS = _ANOMALY_ROOT / "artifacts"
_DEFAULT_BASE = _ARTIFACTS / "exaone-4.0-1.2b"
_DEFAULT_CSV = _TRAIN_DIR / "training.csv"
_DEFAULT_OUT = _ARTIFACTS / "exaone_adapter"

CSV_FEATURE_COLS = [
    "reporting_year",
    "reporting_month",
    "electricity_mwh",
    "waste_ton",
    "production_qty",
    "temperature_c",
]
REQUIRED = {"label", *CSV_FEATURE_COLS}


def _from_pretrained_dtype_kw(
    model_cls, dtype, *, transformers_version: str
) -> dict:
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


@dataclass
class TrainManifest:
    script: str
    base_model_path: str
    training_csv: str
    output_dir: str
    rows: int
    use_4bit: bool
    lora_r: int
    lora_alpha: int
    epochs: int
    lr: float
    batch_size: int
    max_seq_length: int
    target_modules: list[str]
    finished_at_utc: str
    resume_from: str | None = None


def _norm_answer_label(s: str) -> str:
    t = (s or "").strip().lower()
    if t in ("normal", "ok", "0"):
        return "normal"
    if t in ("anomaly", "abnormal", "1"):
        return "anomaly"
    raise ValueError(f"지원하지 않는 label: {s!r}")


def _load_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise SystemExit(f"CSV 비어 있음: {path}")
    keys = set(rows[0].keys())
    if not REQUIRED.issubset(keys):
        raise SystemExit(f"CSV 헤더 부족: {sorted(REQUIRED - keys)}")
    return rows


def _user_content(row: dict[str, str]) -> str:
    lines = [
        "다음 공장 에너지·폐기물·생산·기온 지표만 보고 이상 여부를 판단하세요.",
        "답은 반드시 한 단어로만: normal 또는 anomaly",
        "",
    ]
    for c in CSV_FEATURE_COLS:
        lines.append(f"{c}: {row[c]}")
    return "\n".join(lines)


def _read_lora_meta_from_adapter_dir(adapter_dir: Path) -> tuple[int, int, list[str]]:
    cfg_path = adapter_dir / "adapter_config.json"
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    r = int(data["r"])
    alpha = int(data["lora_alpha"])
    targets = data["target_modules"]
    if not isinstance(targets, list):
        raise SystemExit(f"adapter_config.json target_modules 형식 오류: {cfg_path}")
    return r, alpha, [str(x) for x in targets]


def _guess_lora_targets(model: torch.nn.Module) -> list[str]:
    names: set[str] = set()
    for n, m in model.named_modules():
        if not isinstance(m, torch.nn.Linear):
            continue
        short = n.split(".")[-1]
        if short in (
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ):
            names.add(short)
    if names:
        return sorted(names)
    # 폴백: 이름에 proj 포함 선형층
    for n, m in model.named_modules():
        if isinstance(m, torch.nn.Linear) and "proj" in n:
            names.add(n.split(".")[-1])
    return sorted(names) or ["q_proj", "v_proj"]


class TabularChatDataset(Dataset):
    def __init__(
        self,
        rows: list[dict[str, str]],
        tokenizer,
        max_length: int,
    ) -> None:
        self.samples: list[dict[str, torch.Tensor]] = []
        for row in rows:
            user = _user_content(row)
            answer = _norm_answer_label(row["label"])
            messages = [
                {"role": "user", "content": user},
                {"role": "assistant", "content": answer},
            ]
            if getattr(tokenizer, "chat_template", None) is None:
                raise SystemExit("토크나이저에 chat_template 가 없습니다. EXAONE 4.0 스냅샷을 확인하세요.")
            prompt_only = tokenizer.apply_chat_template(
                [{"role": "user", "content": user}],
                tokenize=False,
                add_generation_prompt=True,
            )
            full_text = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=False,
            )
            prompt_enc = tokenizer(
                prompt_only,
                add_special_tokens=False,
                truncation=True,
                max_length=max_length,
            )
            full_enc = tokenizer(
                full_text,
                add_special_tokens=False,
                truncation=True,
                max_length=max_length,
            )
            p_ids = prompt_enc["input_ids"]
            f_ids = full_enc["input_ids"]
            if len(f_ids) < len(p_ids) or f_ids[: len(p_ids)] != p_ids:
                # 토큰 경계 불일치 시 전체를 학습(데이터 작을 때만)
                labels = list(f_ids)
            else:
                labels = [-100] * len(p_ids) + f_ids[len(p_ids) :]
            attn = full_enc["attention_mask"]
            self.samples.append(
                {
                    "input_ids": torch.tensor(f_ids, dtype=torch.long),
                    "attention_mask": torch.tensor(attn, dtype=torch.long),
                    "labels": torch.tensor(labels, dtype=torch.long),
                }
            )

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, i: int) -> dict[str, torch.Tensor]:
        return self.samples[i]


def _collate(batch: list[dict[str, torch.Tensor]], pad_id: int) -> dict[str, torch.Tensor]:
    max_len = max(b["input_ids"].shape[0] for b in batch)
    out_ids = []
    out_mask = []
    out_labels = []
    for b in batch:
        L = b["input_ids"].shape[0]
        pad_len = max_len - L
        out_ids.append(
            torch.cat([b["input_ids"], torch.full((pad_len,), pad_id, dtype=torch.long)])
        )
        out_mask.append(
            torch.cat([b["attention_mask"], torch.zeros(pad_len, dtype=torch.long)])
        )
        lab = b["labels"]
        out_labels.append(torch.cat([lab, torch.full((pad_len,), -100, dtype=torch.long)]))
    return {
        "input_ids": torch.stack(out_ids),
        "attention_mask": torch.stack(out_mask),
        "labels": torch.stack(out_labels),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="EXAONE 4.0 1.2B QLoRA on training.csv")
    parser.add_argument("--base-model", type=Path, default=_DEFAULT_BASE, help="로컬 EXAONE 스냅샷 디렉터리")
    parser.add_argument("--csv", type=Path, default=_DEFAULT_CSV, help="학습 CSV")
    parser.add_argument("--out", type=Path, default=_DEFAULT_OUT, help="어댑터 출력 디렉터리")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--max-seq-length", type=int, default=2048)
    parser.add_argument("--lora-r", type=int, default=8)
    parser.add_argument("--lora-alpha", type=int, default=16)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--no-4bit", action="store_true", help="4bit 양자화 없이 BF16 베이스 + LoRA")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--resume-from",
        type=Path,
        default=None,
        help="저장된 LoRA 디렉터리(adapter_config.json·가중치). 베이스와 4bit 설정이 첫 학습과 같아야 함",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="--out 에 있는 어댑터에서 이어서 학습 (--resume-from 과 함께 쓰지 말 것)",
    )
    args = parser.parse_args()

    if args.resume and args.resume_from is not None:
        raise SystemExit("--resume 과 --resume-from 은 동시에 사용할 수 없습니다.")

    try:
        import transformers
        from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    except ImportError as e:
        raise SystemExit(
            '필요: pip install "transformers>=4.54.0" peft bitsandbytes accelerate\n' + str(e)
        ) from e

    if not torch.cuda.is_available():
        raise SystemExit(
            "이 스크립트는 CUDA GPU가 있어야 합니다. "
            "CPU 전용 PyTorch이거나 드라이버 미설치일 수 있습니다. "
            '확인: python -c "import torch; print(torch.cuda.is_available())"'
        )

    base = args.base_model.resolve()
    if not (base / "config.json").is_file():
        raise SystemExit(f"베이스 모델 없음: {base} (exaone-4.0-1.2b 스냅샷 필요)")

    rows = _load_rows(args.csv.resolve())

    resume_dir: Path | None = None
    if args.resume_from is not None:
        resume_dir = args.resume_from.resolve()
    elif args.resume:
        resume_dir = args.out.resolve()
    if resume_dir is not None and not (resume_dir / "adapter_config.json").is_file():
        raise SystemExit(f"이어 학습할 어댑터 없음: {resume_dir} (adapter_config.json 필요)")

    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)

    tokenizer = AutoTokenizer.from_pretrained(str(base), trust_remote_code=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    load_kw: dict = {"trust_remote_code": True}

    use_4bit = not args.no_4bit
    if use_4bit:
        try:
            bnb_config = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.bfloat16,
                bnb_4bit_use_double_quant=True,
            )
            model = AutoModelForCausalLM.from_pretrained(
                str(base),
                quantization_config=bnb_config,
                device_map="auto",
                **load_kw,
            )
            # PEFT가 gradient_checkpointing_kwargs 없이 {} 를 넘기면 transformers 가
            # use_reentrant 기본값을 넣지 못해 torch UserWarning 이 난다.
            model = prepare_model_for_kbit_training(
                model,
                gradient_checkpointing_kwargs={"use_reentrant": False},
            )
        except Exception as e:
            raise SystemExit(
                "4bit 로드 실패(CUDA/bitsandbytes 환경 확인). "
                "같은 GPU 환경에서 --no-4bit 로 BF16+LoRA 재시도.\n"
                f"원인: {e}"
            ) from e
    else:
        dtype = torch.bfloat16
        dt_kw = _from_pretrained_dtype_kw(
            AutoModelForCausalLM,
            dtype,
            transformers_version=transformers.__version__,
        )
        model = AutoModelForCausalLM.from_pretrained(
            str(base),
            device_map="auto",
            **load_kw,
            **dt_kw,
        )

    if resume_dir is not None:
        print(f"[resume] 어댑터 로드: {resume_dir}", flush=True)
        lora_r, lora_alpha, targets = _read_lora_meta_from_adapter_dir(resume_dir)
        if args.lora_r != lora_r or args.lora_alpha != lora_alpha:
            print(
                f"[resume] CLI --lora-r/--lora-alpha 는 무시됩니다. "
                f"어댑터 설정 사용: r={lora_r}, lora_alpha={lora_alpha}",
                flush=True,
            )
        model = PeftModel.from_pretrained(model, str(resume_dir), is_trainable=True)
    else:
        targets = _guess_lora_targets(model)
        lora_config = LoraConfig(
            r=args.lora_r,
            lora_alpha=args.lora_alpha,
            lora_dropout=args.lora_dropout,
            bias="none",
            task_type="CAUSAL_LM",
            target_modules=targets,
        )
        model = get_peft_model(model, lora_config)
        lora_r, lora_alpha = args.lora_r, args.lora_alpha
    model.print_trainable_parameters()

    # gradient checkpointing 과 KV 캐시는 함께 쓰기 어렵다. 미리 끄면 로그/경고가 줄어든다.
    if getattr(model.config, "use_cache", None) is not None:
        model.config.use_cache = False

    ds = TabularChatDataset(rows, tokenizer, args.max_seq_length)
    pad_id = tokenizer.pad_token_id or 0
    device = next(model.parameters()).device

    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    loader = DataLoader(
        ds,
        batch_size=args.batch_size,
        shuffle=True,
        collate_fn=lambda b: _collate(b, pad_id),
    )

    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    model.train()
    for epoch in range(args.epochs):
        total_loss = 0.0
        n_batches = 0
        opt.zero_grad(set_to_none=True)
        micro = 0
        for batch in loader:
            batch = {k: v.to(device) for k, v in batch.items()}
            out = model(**batch)
            loss = out.loss / args.grad_accum
            loss.backward()
            total_loss += float(out.loss.detach())
            n_batches += 1
            micro += 1
            if micro >= args.grad_accum:
                opt.step()
                opt.zero_grad(set_to_none=True)
                micro = 0
        if micro > 0:
            opt.step()
            opt.zero_grad(set_to_none=True)
        avg = total_loss / max(n_batches, 1)
        print(f"epoch {epoch + 1}/{args.epochs} loss={avg:.4f}")

    model.save_pretrained(str(out_dir))
    tokenizer.save_pretrained(str(out_dir))

    manifest = TrainManifest(
        script=Path(__file__).name,
        base_model_path=str(base),
        training_csv=str(args.csv.resolve()),
        output_dir=str(out_dir),
        rows=len(rows),
        use_4bit=use_4bit,
        lora_r=lora_r,
        lora_alpha=lora_alpha,
        epochs=args.epochs,
        lr=args.lr,
        batch_size=args.batch_size,
        max_seq_length=args.max_seq_length,
        target_modules=targets,
        finished_at_utc=datetime.now(timezone.utc).isoformat(),
        resume_from=str(resume_dir) if resume_dir is not None else None,
    )
    (out_dir / "qlora_training_manifest.json").write_text(
        json.dumps(asdict(manifest), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("저장 완료:", out_dir)


if __name__ == "__main__":
    main()
