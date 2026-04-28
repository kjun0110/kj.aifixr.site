# FT-Transformer (Hugging Face에서 받은 파일)

## 받기

레포 루트에서:

```bash
cd kj
pip install huggingface_hub
python aifixr/apps/anomaly/data/run_download_ft_transformer_artifacts.py --example
```

`--example` 은 Hub 의 **`gthai/igh_classification_fttransformer`** 에서 **README.md**와 **`fixed_total_size/transformer_real0/best_model.pt`** 를 받습니다. 저장 위치는 `hub/example_gthai_igh_classification/` 입니다.

다른 레포·파일을 받으려면 스크립트에 `--repo` / `--files` 또는 `--snapshot` 을 쓰면 됩니다 (`run_download_ft_transformer_artifacts.py` 상단 주석 참고).

## 학습만 할 때

학습은 **자기 데이터**로 하면 되고, **반드시 Hub 가중치를 쓸 필요는 없습니다.** 이 스크립트는 “Hub에 있는 모델(파일)을 로컬 `artifacts` 로 받는다”는 용도입니다.

구현 코드(아키텍처)는 보통 `pip install torch-frame` 또는 `yandex-research/rtdl-revisiting-models` 등으로 갖고 오고, 가중치는 학습 후 로컬에 저장하는 흐름이 일반적입니다.

## 메타

`ft_transformer_hf_manifest.json` 에 받은 경로·레포 id 가 기록됩니다.
