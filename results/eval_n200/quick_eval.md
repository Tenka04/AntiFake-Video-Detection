# Preliminary Quick Evaluation (Unmodified V1 Pipeline)

- **Date (UTC):** 2026-12-05T04:01:55.474666Z
- **Commit:** `ccef047467cac01efd02363172524b2790e4f866` | **Seed:** `7`
- **Dataset sample:** `GenBuster-Bench` (`n_real=100`, `n_fake=100`, errors=0)
- **Runtime:** 2082.9s (COMPLETED)

> **Caveat:** Small sample (`n=50` max); all GenBuster-Bench clips are uniformly post-processed to 1024x1024 HEVC 24fps (~5s, no audio). Do not treat this as a full benchmark.

## Headline Metrics (Unmodified `poc_runtime.py`)

- **Real-Video False Positive Rate (`score >= 0.65`):** **91.0%** (91/100 real clips falsely flagged as AI)
- **Real-Video Non-Authentic Rate (`score > 0.40`, incl. Inconclusive):** **96.0%** (5 inconclusive + 91 flagged)
- **AI Recall / TPR (`score >= 0.65`):** **85.0%** (85/100)
- **ROC-AUC (95% bootstrap CI):** **0.5608** `[0.4784, 0.6421]`
- **Accuracy at shipped threshold (`>= 0.65`):** **47.0%** (TP=85, FP=91, TN=9, FN=15)
- **Oracle threshold (`optimistic, tuned on test`):** thr=0.7578, acc=63.0%

## Per-Detector ROC-AUC (95% Bootstrap CI)

| Detector | ROC-AUC | 95% CI |
|---|---:|---|
| `clip` | 0.5234 | [0.441, 0.6026] |
| `visual` | 0.6878 | [0.6115, 0.7587] |
| `temporal` | 0.54 | [0.51, 0.57] |
| `frequency` | 0.5 | [0.5, 0.5] |
| `noise` | 0.5563 | [0.521, 0.5931] |
| `opticalflow` | 0.5299 | [0.4534, 0.6042] |
| `compression` | 0.4858 | [0.44, 0.535] |

## AI Track Breakdown (`score >= 0.65`)

| Track | n_fake | AI TPR @ 0.65 | Mean Score |
|---|---:|---:|---:|
| `id` | 16 | 93.8% | 0.7321 |
| `ood` | 32 | 93.8% | 0.7260 |
| `wild` | 52 | 76.9% | 0.6724 |
