---
title: AntiFake
emoji: 🕵️
colorFrom: blue
colorTo: purple
sdk: gradio
sdk_version: 5.20.0
python_version: 3.12
app_file: app.py
pinned: false
---


# AntiFake: Experimental AI Video Forensics Screening Tool

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=flat&logo=react&logoColor=black)](https://react.dev)
[![Vite](https://img.shields.io/badge/Vite-5-646CFF?style=flat&logo=vite&logoColor=white)](https://vitejs.dev)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.0+-EE4C2C?style=flat&logo=pytorch&logoColor=white)](https://pytorch.org)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

AntiFake is an experimental, open-source video authenticity screening prototype combining a React/Vite frontend, a FastAPI gateway, a gRPC/Gradio inference wrapper, and a 7-detector heuristic + pretrained baseline (`poc_runtime.py`).

> **Status:** Early heuristic baseline — **not reliable**. On the primary `n=200` `GenBuster-Bench` sample (`100` real, `100` AI), the unmodified V1 pipeline achieved **0.5608 ROC-AUC** (`[0.4784, 0.6421]`) with a **91.0% false-positive rate on real videos** at the shipped `>= 0.65` threshold. Do **not** treat its output as proof of authenticity or synthetic origin.

---

## Current Detectors (`poc_runtime.py`)

Seven active detectors run in `poc_runtime.py` (`MockAudioDetector` and `MockMetadataDetector` are disabled stubs skipped in inference):

- **CLIP ViT-B/32 Zero-Shot (`clip`, weight `0.35`)**: Scores up to 8 sampled frames against 4 handcrafted real-vs-AI text prompt pairs.
- **Dense Optical Flow (`opticalflow`, weight `0.30`)**: Farneback flow magnitude/angle heuristics across up to 30 frames.
- **VideoMAE (`visual`, weight `0.20`)**: Local `VideoMAE` checkpoint fine-tuned on FaceForensics++ C23 face deepfakes (`backend/models/videomae-deepfake`).
- **Temporal Frame Consistency (`temporal`, weight `0.05`)**: Consecutive-frame grayscale MSE variance heuristic (near-constant `0.4500` on most clips; `AUC=0.54`).
- **2D FFT Spectral Energy (`frequency`, weight `0.05`)**: High-frequency magnitude threshold heuristic across 5 frames (**dead/constant `0.4000` across all evaluated clips; `AUC=0.50`**).
- **Residual Noise Variance (`noise`, weight `0.05`)**: 5x5 Gaussian-blur residual variance heuristic (labeled PRNU in V1; near-constant `0.4500`, `AUC=0.5563`).
- **DCT Block Boundary Ratio (`compression`, weight `0.00`)**: Scored and returned in output, **disabled (`weight=0.0`)** in `FusionEngine` (`0.0%` > `0.65`, `AUC=0.4858`).
- **Non-Linear Boost (`FusionEngine`)**: Weighted average plus an agreement boost whenever `clip`, `visual`, or `opticalflow` is `>= 0.65`.

---

## Preliminary Evaluation

Measured on the unmodified V1 pipeline (`poc_runtime.py`) across two runs on `GenBuster-Bench` (where all clips are uniformly post-processed to `1024x1024` HEVC 24 fps, ~5s, no audio):

- **Primary V1 evaluation (`n=200`, `seed=7`, commit `ccef047`):** `n_real=100`, `n_fake=100` ([eval_n200/quick_eval.md](results/eval_n200/quick_eval.md), [eval_n200/quick_eval.json](results/eval_n200/quick_eval.json)).
- **Pilot (`n=50`, `seed=42`, commit `4f3494d`):** `n_real=25`, `n_fake=25` ([quick_eval.md](results/quick_eval.md), [quick_eval.json](results/quick_eval.json)).
- **Protocol note:** The `n=200` evaluation was run **after the `n=50` pilot, with no tuning of weights or thresholds in between**. Both are diagnostic samples, not a full compression-ladder benchmark.

### Headline Metrics (Unmodified V1, Shipped Threshold `>= 0.65`)

| Metric | Primary `n=200` (`seed=7`) | Pilot `n=50` (`seed=42`) | Source |
|---|---:|---:|---|
| **Real-Video False Positive Rate** (`FP / n_real`) | **91.0%** (`91/100`) | **76.0%** (`19/25`) | [eval_n200](results/eval_n200/quick_eval.md) / [pilot](results/quick_eval.md) |
| **Real-Video Non-Authentic Rate** (`score > 0.40`, incl. Inconclusive) | **96.0%** (`5` inconcl. + `91` flagged) | **88.0%** (`3` inconcl. + `19` flagged) | [eval_n200](results/eval_n200/quick_eval.md) / [pilot](results/quick_eval.md) |
| **AI Recall / TPR** (`TP / n_fake`) | **85.0%** (`85/100`) | **88.0%** (`22/25`) | [eval_n200](results/eval_n200/quick_eval.md) / [pilot](results/quick_eval.md) |
| **ROC-AUC (95% Bootstrap CI)** | **0.5608** `[0.4784, 0.6421]` | **0.5392** `[0.3727, 0.7056]` | [eval_n200](results/eval_n200/quick_eval.md) / [pilot](results/quick_eval.md) |
| **Accuracy at Shipped Threshold (`>= 0.65`)** | **47.0%** (`TP=85, FP=91, TN=9, FN=15`) | **56.0%** (`TP=22, FP=19, TN=6, FN=3`) | [eval_n200](results/eval_n200/quick_eval.md) / [pilot](results/quick_eval.md) |

**AI Track Breakdown (`score >= 0.65`) on `n=200` (`n_fake=100`):**

| Track | `n_fake` | AI TPR @ `0.65` | Mean Score |
|---|---:|---:|---:|
| `id` (`cogvideox`, `easyanimate`, `hunyuanvideo`, `ltxvideo`) | 16 | `93.8%` | `0.7321` |
| `ood` (`gen3`, `jimeng`, `kling`, `luma`, `pika`, `sora`, `vidu`, `wanx`) | 32 | `93.8%` | `0.7260` |
| `wild` (`gen4.5`, `hailuo2.3`, `kling2.5_turbo`, `kling2.6`, `pixverse_v5`, `seedance1.5_pro`, `seedance2.0`, `sora2`, `veo3.1`, `wan2.5`, `wan2.6`) | 52 | `76.9%` | `0.6724` |

### Detector Diagnosis (`n=200`, `seed=7`; full `n=50` + `n=200` tables in [diagnosis.md](results/eval_n200/diagnosis.md))

| Signal | Real Mean | Real Median | Real `>0.65` | AI Mean | AI Median | AI `>0.65` | ROC-AUC (95% CI) | Status |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `clip` | `0.3762` | `0.3592` | `14.0%` | `0.4029` | `0.3538` | `21.0%` | `0.5234 [0.441, 0.6026]` | Near chance |
| `visual` | `0.4675` | `0.4941` | `15.0%` | `0.5920` | `0.5734` | `33.0%` | `0.6878 [0.6115, 0.7587]` | Strongest raw signal (FF++-trained) |
| `temporal` | `0.4540` | `0.4500` | `1.0%` | `0.4860` | `0.4500` | `9.0%` | `0.54 [0.51, 0.57]` | Near-constant (`0.45` default) |
| `frequency` | `0.4000` | `0.4000` | `0.0%` | `0.4000` | `0.4000` | `0.0%` | `0.5 [0.5, 0.5]` | **Dead / constant (`0.4000`)** |
| `noise` | `0.4580` | `0.4500` | `2.0%` | `0.5150` | `0.4500` | `13.0%` | `0.5563 [0.521, 0.5931]` | Near-constant (`0.45` default) |
| `opticalflow` | `0.7685` | `0.8200` | `88.0%` | `0.7240` | `0.8200` | `78.0%` | `0.5299 [0.4534, 0.6042]` | **Main FP driver (`88%` real >0.65)** |
| `compression` | `0.4650` | `0.4500` | `0.0%` | `0.4625` | `0.4500` | `0.0%` | `0.4858 [0.44, 0.535]` | Disabled (`weight=0.0`) |
| `final_score` | `0.7063` | `0.7262` | `91.0%` | `0.6991` | `0.7386` | `85.0%` | `0.5608 [0.4784, 0.6421]` | Over-flags real clips |

**Top 5 Highest-Scoring Real Clips (False Positives, `n=200`):**

| Filename | Final Score | CLIP | VideoMAE | Flow | Resolution | FPS | Bitrate (kbps) |
|---|---:|---:|---:|---:|---|---:|---:|
| `329cbb9f4736494b5b6d82007d7c203f9d5b66289ce1c0922b0f47b80f9c7a3f.mp4` | `0.8544` | `0.9669` | `0.4691` | `0.8200` | `1024x1024` | `24.0` | `1317.9` |
| `8565d6634245d136f97437f72692df2786fd390b1700ed53831732cb29d461fc.mp4` | `0.8495` | `0.8986` | `0.5653` | `0.8800` | `1024x1024` | `24.0` | `1111.8` |
| `3bb905527b86684e36071621ada3678549858d485669bc91ff82de202ee08a10.mp4` | `0.8157` | `0.8881` | `0.5225` | `0.8200` | `1024x1024` | `24.0` | `1242.0` |
| `dcc40a9d6ac2bde4215a5e7c2a692cbddb1dc98ee23504a7311601dfa6ed3376.mp4` | `0.7972` | `0.1560` | `0.9125` | `0.8800` | `1024x1024` | `24.0` | `1235.1` |
| `0d6e1e085cc3cbad813f38011d8a2a42ac2b138a6a40da8255e34fc0b1d7ef57.mp4` | `0.7942` | `0.7801` | `0.5432` | `0.8800` | `1024x1024` | `24.0` | `1993.0` |

**Exploratory CV (`exploratory, not a result`):** A single pre-specified 20×5-fold stratified CV L2 logistic regression on the 7 detector scores (`n=200`, per-fold standardization, no hyperparameter search) yields mean out-of-fold ROC-AUC **`0.6961`** (std `0.0169`, range `[0.6468, 0.7213]`, IQR `[0.6901, 0.7072]`; per-fold mean `0.7006`, std `0.0744`). See [diagnosis.md](results/eval_n200/diagnosis.md).

To reproduce the evaluation:

```bash
# n=50 pilot
python eval/quick_eval.py --data-dir E:\datasets\antifake\raw\genbuster_bench --n-real 25 --n-fake 25 --seed 42
# n=200 primary v1 check (no tuning in between)
python eval/quick_eval.py --data-dir E:\datasets\antifake\raw\genbuster_bench --out-dir results/eval_n200 --n-real 100 --n-fake 100 --seed 7
# Diagnosis tables & exploratory CV
python eval/diagnose_quick_eval.py
```

---

## Model Weights

Model weights are excluded from git (`.gitignore`):

- **`CLIP ViT-B/32`**: Loaded automatically via `transformers` from [`openai/clip-vit-base-patch32`](https://huggingface.co/openai/clip-vit-base-patch32).
- **`VideoMAE` (`backend/models/videomae-deepfake/`)**: Local checkpoint (`model.safetensors`, MIT license card, base model [`MCG-NJU/videomae-base-finetuned-kinetics`](https://huggingface.co/MCG-NJU/videomae-base-finetuned-kinetics)). Place `config.json`, `preprocessor_config.json`, and `model.safetensors` under `backend/models/videomae-deepfake/` or set `VIDEOMAE_CHECKPOINT` to a local/HF checkpoint path.
  - **Contamination caveat:** Per `backend/models/videomae-deepfake/README.md`, this checkpoint was fine-tuned on **FaceForensics++ (C23 compression, Original + Deepfakes)**. Any evaluation on FaceForensics++ is in-distribution/contaminated, and its facial-deepfake training domain differs from general text-to-video synthesis.

---

## Dataset Credit

- Preliminary benchmark clips were sampled from **GenBuster-Bench** ([`l8cv/GenBuster-Bench`](https://huggingface.co/datasets/l8cv/GenBuster-Bench), MIT License, [arXiv:2505.12620](https://arxiv.org/abs/2505.12620)).

---

## Limitations

- **Screening tool, not proof:** Outputs are uncalibrated heuristic scores from V1 detectors and must not be used as legal, journalistic, or moderation proof.
- **High false-positive rate on compressed / smooth real video:** In the `n=200` evaluation, `91.0%` (`91/100`) of real videos were flagged at `>= 0.65` (`76.0%` in the `n=50` pilot). Smooth flow and re-encoding trigger `opticalflow` (`88.0%` real false positive rate) and `FusionEngine`'s primary agreement boost.
- **Not reliably tested across the newest generators or real-world capture conditions:** The `n=200` sample contains only 4–5 clips per `wild` generator and does not include phone-captured hard-real clips, varied resolutions/bitrates, audio tracks, or social-platform re-encodes.
- **Dashboard chart placeholder:** `frontend/src/pages/Dashboard.tsx` displays a static 7-day `mockChartData` series for the activity chart while KPI cards read from SQLite.

---

## Roadmap

1. **Learned fusion, calibration, and a true `Inconclusive` band:** Replace hardcoded weights and the primary-detector agreement boost with a calibrated classifier trained via grouped CV, setting an explicit `Inconclusive` abstain band to cap real-video FPR.
2. **Held-out-generator & compression-ladder evaluation:** Benchmark on full frozen test sets (`GenBuster-Bench`, `GenBuster-Bench++`, phone hard-real clips, and closed-model samples) across an H.264 CRF/resolution/fps transcode ladder with shortcut audits.
3. **Frozen foundation-model backbones:** Replace brittle pixel/flow heuristics with cached frozen visual/temporal embeddings (e.g., DINOv2 trajectory features / CLIP-L / VideoMAE-v2) and lightweight temporal heads trained with realistic re-encode augmentations.

---

## Getting Started & Running Tests

### Prerequisites
- **Python 3.10+**
- **Node.js 18+** & `npm`
- **FFmpeg** (on system `PATH`)

### Setup

```bash
python -m venv venv
.\venv\Scripts\Activate.ps1   # Windows PowerShell (or: source venv/bin/activate)
pip install -r requirements.txt

cd frontend
npm install
cd ..
```

### Run Locally (3 Terminals)

1. **Terminal 1 — ML gRPC server:**
```bash
python -m model.server
```
2. **Terminal 2 — FastAPI gateway:**
```bash
python -m uvicorn backend.app.main:app --port 8000 --reload
```
3. **Terminal 3 — Vite frontend:**
```bash
cd frontend
npm run dev
```

Or run the standalone CLI directly:
```bash
python poc_runtime.py "path/to/video.mp4"
```

### Run Tests

Backend unit tests must be run from `backend/` (so root `app.py` does not shadow `backend/app`):

```bash
cd backend
..\venv\Scripts\python.exe -m unittest discover -s tests -v   # Windows
# python -m unittest discover -s tests -v                     # Linux/macOS
```

Diagnosis & CV smoke test (from repo root):
```bash
.\venv\Scripts\python.exe -m unittest tests/test_quick_eval_diag.py -v
```

Frontend lint & build:
```bash
cd frontend
npm run lint
npm run build
```

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
