# Preliminary Quick Evaluation (Unmodified V1 Pipeline)

- **Date (UTC):** 2026-12-04T20:19:37.417256Z
- **Commit:** `4f3494d7e2678be3f3968e95d3cf5f67c52c0b93` | **Seed:** `42`
- **Dataset sample:** `GenBuster-Bench` (`n_real=25`, `n_fake=25`, errors=0)
- **Runtime:** 363.0s (COMPLETED)

> **Caveat:** Small sample (`n=50` max); all GenBuster-Bench clips are uniformly post-processed to 1024x1024 HEVC 24fps (~5s, no audio). Do not treat this as a full benchmark.

## Headline Metrics (Unmodified `poc_runtime.py`)

- **Real-Video False Positive Rate (`score >= 0.65`):** **76.0%** (19/25 real clips falsely flagged as AI)
- **Real-Video Non-Authentic Rate (`score > 0.40`, incl. Inconclusive):** **88.0%** (3 inconclusive + 19 flagged)
- **AI Recall / TPR (`score >= 0.65`):** **88.0%** (22/25)
- **ROC-AUC (95% bootstrap CI):** **0.5392** `[0.3727, 0.7056]`
- **Accuracy at shipped threshold (`>= 0.65`):** **56.0%** (TP=22, FP=19, TN=6, FN=3)
- **Oracle threshold (`optimistic, tuned on test`):** thr=0.7067, acc=60.0%

## Per-Detector ROC-AUC (95% Bootstrap CI)

| Detector | ROC-AUC | 95% CI |
|---|---:|---|
| `clip` | 0.6048 | [0.448, 0.7632] |
| `visual` | 0.56 | [0.3792, 0.7216] |
| `temporal` | 0.54 | [0.46, 0.62] |
| `frequency` | 0.5 | [0.5, 0.5] |
| `noise` | 0.54 | [0.5, 0.6] |
| `opticalflow` | 0.5864 | [0.44, 0.736] |
| `compression` | 0.4 | [0.3, 0.5] |

## AI Track Breakdown (`score >= 0.65`)

| Track | n_fake | AI TPR @ 0.65 | Mean Score |
|---|---:|---:|---:|
| `id` | 4 | 100.0% | 0.7811 |
| `ood` | 8 | 100.0% | 0.7470 |
| `wild` | 13 | 76.9% | 0.6634 |
