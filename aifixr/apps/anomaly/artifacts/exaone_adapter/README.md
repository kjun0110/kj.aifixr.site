---
base_model: C:\Users\123\Documents\team project\kj_work\kj\aifixr\apps\anomaly\artifacts\exaone-4.0-1.2b
library_name: peft
pipeline_tag: text-generation
tags:
- base_model:adapter:C:\Users\123\Documents\team project\kj_work\kj\aifixr\apps\anomaly\artifacts\exaone-4.0-1.2b
- lora
- transformers
---
# EXAONE 4.0 1.2B — QLoRA 어댑터 (`training.csv`)

학습 스크립트:

```bash
cd kj
pip install "transformers>=4.54.0" peft bitsandbytes accelerate
python aifixr/apps/anomaly/data/train/run_train_exaone_qlora_training_csv.py
```

산출물: PEFT 어댑터 가중치, 토크나이저 복사, `qlora_training_manifest.json`.

추론 시 베이스는 `../exaone-4.0-1.2b` 에 두고 `PeftModel.from_pretrained(base, adapter_path)` 로 로드하세요.
### Framework versions

- PEFT 0.18.1