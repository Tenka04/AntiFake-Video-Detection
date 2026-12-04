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

> **Status:** Early heuristic baseline. On a preliminary 50-clip sample of `GenBuster-Bench`, the unmodified V1 pipeline achieved **0.5392 ROC-AUC** with a **76.0% false-positive rate on real videos** (see [Preliminary Evaluation](#preliminary-evaluation) and [Limitations](#limitations)). Do **not** treat its output as proof of authenticity or synthetic origin.

---

## Current Detectors (`poc_runtime.py`)

Seven active detectors run in `poc_runtime.py` (`MockAudioDetector` and `MockMetadataDetector` are disabled stubs skipped in inference):

- **CLIP ViT-B/32 Zero-Shot (`clip`, weight `0.35`)**: Scores up to 8 sampled frames against 4 handcrafted real-vs-AI text prompt pairs.
- **Dense Optical Flow (`opticalflow`, weight `0.30`)**: Farneback flow magnitude/angle heuristics across up to 30 frames.
- **VideoMAE (`visual`, weight `0.20`)**: Local `VideoMAE` checkpoint fine-tuned on FaceForensics++ C23 face deepfakes (`backend/models/videomae-deepfake`).
- **Temporal Frame Consistency (`temporal`, weight `0.05`)**: Consecutive-frame grayscale MSE variance heuristic.
- **2D FFT Spectral Energy (`frequency`, weight `0.05`)**: High-frequency magnitude threshold heuristic across 5 frames.
- **Residual Noise Variance (`noise`, weight `0.05`)**: 5x5 Gaussian-blur residual variance heuristic (labeled PRNU in V1).
- **DCT Block Boundary Ratio (`compression`, weight `0.00`)**: Scored and returned in output, disabled (`weight=0.0`) in `FusionEngine`.
- **Non-Linear Boost (`FusionEngine`)**: Weighted average plus an agreement boost whenever `clip`, `visual`, or `opticalflow` is `>= 0.65`.

---

## Preliminary Evaluation

Measured on the unmodified V1 pipeline (`poc_runtime.py`, commit `4f3494d`, `seed=42`, no weight or threshold tuning) on a small sampled subset of `GenBuster-Bench` (`results/quick_eval.json`, `results/quick_eval.md`):

- **Sample size:** `n = 50` (`n_real = 25`, `n_fake = 25`, `0` errors; 23 AI generator folders represented across `id`, `ood`, and `wild`).
- **Caveat:** This is a **small sample (`n = 50`)** where all `GenBuster-Bench` clips are uniformly post-processed to `1024x1024` HEVC 24 fps (~5s, no audio). It is a diagnostic snapshot, not a statistically powered benchmark.

| Metric (Unmodified V1, Shipped Threshold `>= 0.65`) | Measured Value | Source |
|---|---:|---|
| **Real-Video False Positive Rate** (`FP / n_real`) | **76.0%** (`19/25`) | [quick_eval.md](results/quick_eval.md) |
| **Real-Video Non-Authentic Rate** (`score > 0.40`, incl. Inconclusive) | **88.0%** (`3` inconclusive + `19` flagged) | [quick_eval.md](results/quick_eval.md) |
| **AI Recall / TPR** (`TP / n_fake`) | **88.0%** (`22/25`) | [quick_eval.md](results/quick_eval.md) |
| **ROC-AUC (95% Bootstrap CI)** | **0.5392** `[0.3727, 0.7056]` | [quick_eval.md](results/quick_eval.md) |
| **Accuracy at Shipped Threshold (`>= 0.65`)** | **56.0%** (`TP=22, FP=19, TN=6, FN=3`) | [quick_eval.md](results/quick_eval.md) |

**Per-Detector ROC-AUC on the same `n = 50` sample:**

| Detector | ROC-AUC | 95% Bootstrap CI |
|---|---:|---|
| `clip` | `0.6048` | `[0.448, 0.7632]` |
| `opticalflow` | `0.5864` | `[0.44, 0.736]` |
| `visual` | `0.5600` | `[0.3792, 0.7216]` |
| `temporal` | `0.5400` | `[0.46, 0.62]` |
| `noise` | `0.5400` | `[0.5, 0.6]` |
| `frequency` | `0.5000` | `[0.5, 0.5]` |
| `compression` | `0.4000` | `[0.3, 0.5]` |

**AI Track Breakdown (`score >= 0.65`) on the `n = 25` AI clips:**

| Track | `n_fake` | AI TPR @ `0.65` | Mean Score |
|---|---:|---:|---:|
| `id` (`cogvideox`, `easyanimate`, `hunyuanvideo`, `ltxvideo`) | 4 | `100.0%` | `0.7811` |
| `ood` (`gen3`, `jimeng`, `kling`, `luma`, `pika`, `sora`, `vidu`, `wanx`) | 8 | `100.0%` | `0.7470` |
| `wild` (`gen4.5`, `hailuo2.3`, `kling2.5_turbo`, `kling2.6`, `pixverse_v5`, `seedance1.5_pro`, `seedance2.0`, `sora2`, `veo3.1`, `wan2.5`, `wan2.6`) | 13 | `76.9%` | `0.6634` |

To reproduce or resume this quick check:

```bash
python eval/quick_eval.py --data-dir E:\datasets\antifake\raw\genbuster_bench --n-real 25 --n-fake 25 --seed 42
```

---

## Limitations

- **Screening tool, not proof:** Outputs are uncalibrated heuristic scores from V1 detectors and must not be used as legal, journalistic, or moderation proof.
- **High false-positive rate on compressed / smooth real video:** In the `n=50` preliminary check, `76.0%` (`19/25`) of real videos were flagged as AI-generated at the shipped `>= 0.65` threshold. Heavy re-encoding (HEVC/H.264), low-motion/stabilized camera shots, and smooth textures trigger `opticalflow`, `noise`, and the `FusionEngine` agreement boost.
- **Not reliably tested across the newest generators or real-world capture conditions:** The `n=50` check contains only 1–2 clips per `wild` generator (insufficient power for per-generator claims) and does not yet include phone-captured hard-real clips, varied bitrates, audio tracks, or social-platform re-encodes.
- **VideoMAE domain mismatch:** The bundled `VideoMAE` checkpoint was fine-tuned on FaceForensics++ (facial deepfakes, C23) rather than general text-to-video synthesis.

---

## Roadmap

1. **Learned fusion, calibration, and a true `Inconclusive` band:** Replace hardcoded weights and the primary-detector agreement boost with a calibrated classifier trained via grouped CV, setting an explicit `Inconclusive` abstain band to cap real-video FPR.
2. **Held-out-generator & compression-ladder evaluation:** Benchmark on full frozen test sets (`GenBuster-Bench`, `GenBuster-Bench++`, user-supplied closed-model and hard-real phone clips) across an H.264 CRF/resolution/fps transcode ladder with shortcut audits.
3. **Frozen foundation-model backbones:** Replace brittle pixel/flow heuristics with cached frozen visual/temporal embeddings (e.g., DINOv2 trajectory features / CLIP-L / VideoMAE-v2) and lightweight temporal heads trained with realistic re-encode augmentations.

---

## Getting Started Locally

### Prerequisites
- **Python 3.10+**
- **Node.js 18+** & `npm`
- **FFmpeg** (on system `PATH`)

### Option 1: Standalone CLI Analysis

```bash
python poc_runtime.py "video_path/5 Star.mp4"
```

Observed CLI output on `video_path/5 Star.mp4`:

```text
=============================================
                REPORT
=============================================
Verdict:              LIKELY AUTHENTIC
Overall AI Score:     33.38%
Overall Confidence:   66.22%

Evidence Breakdown:
  [CLIP] - Weight: 35%
    AI Score:   34.4% (Conf: 71.6%)
    Reasoning:  CLIP analyzed 8 frames via zero-shot classification. AI-generated probability: 34.4%.
    Model/Tool: CLIP ViT-B/32 (Zero-Shot)

  [VISUAL] - Weight: 20%
    AI Score:   44.2% (Conf: 55.8%)
    Reasoning:  VideoMAE analyzed 16 uniformly sampled frames. AI-generated probability was 44.2%.
    Model/Tool: E:\AI video Detector\backend\models\videomae-deepfake

  [TEMPORAL] - Weight: 5%
    AI Score:   45.0% (Conf: 50.0%)
    Reasoning:  Analyzed 50 sequential frames. Motion variance: 513104.75. Natural motion detected.
    Model/Tool: Inter-frame MSE Variance Heuristic

  [FREQUENCY] - Weight: 5%
    AI Score:   40.0% (Conf: 50.0%)
    Reasoning:  Analyzed 5 frames. High-frequency energy: 142.09. Natural high-frequency detail detected.
    Model/Tool: 2D FFT Spectral Artifacts

  [NOISE] - Weight: 5%
    AI Score:   45.0% (Conf: 50.0%)
    Reasoning:  Analyzed 5 frames. Residual noise variance: 6.44. Natural sensor noise detected.
    Model/Tool: PRNU Residual Variance

  [OPTICALFLOW] - Weight: 30%
    AI Score:   20.0% (Conf: 75.0%)
    Reasoning:  Analyzed 30 frame pairs. Flow variance: 5.0008. Physically natural motion detected.
    Model/Tool: Dense Optical Flow (Farneback)

  [COMPRESSION] - Weight: 0%
    AI Score:   40.0% (Conf: 50.0%)
    Reasoning:  Block boundary ratio: 1.372. Natural codec compression artifacts detected.
    Model/Tool: DCT Block Boundary Analysis
=============================================
```

### Option 2: Native 3-Terminal Run

1. Setup environment:
```bash
python -m venv venv
.\venv\Scripts\Activate.ps1   # Windows PowerShell
pip install -r requirements.txt
```
2. Terminal 1 — Model server (gRPC):
```bash
python -m model.server
```
3. Terminal 2 — FastAPI gateway:
```bash
python -m uvicorn backend.app.main:app --port 8000 --reload
```
4. Terminal 3 — Vite frontend:
```bash
cd frontend
npm install
npm run dev
```

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
