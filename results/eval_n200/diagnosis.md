# AntiFake Detector Diagnosis (n=50 Pilot vs n=200 Follow-up)

Run on unmodified `poc_runtime.py` weights and thresholds (no tuning between `n=50` pilot and `n=200`).

## n=200 Evaluation (seed=7) (n_real=100, n_ai=100)

| Signal | Real Mean | Real Median | Real >0.65 | AI Mean | AI Median | AI >0.65 | ROC-AUC (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---|
| `clip` | 0.3762 | 0.3592 | 14.0% | 0.4029 | 0.3538 | 21.0% | 0.5234 [0.441, 0.6026] |
| `visual` | 0.4675 | 0.4941 | 15.0% | 0.5920 | 0.5734 | 33.0% | 0.6878 [0.6115, 0.7587] |
| `temporal` | 0.4540 | 0.4500 | 1.0% | 0.4860 | 0.4500 | 9.0% | 0.54 [0.51, 0.57] |
| `frequency` | 0.4000 | 0.4000 | 0.0% | 0.4000 | 0.4000 | 0.0% | 0.5 [0.5, 0.5] |
| `noise` | 0.4580 | 0.4500 | 2.0% | 0.5150 | 0.4500 | 13.0% | 0.5563 [0.521, 0.5931] |
| `opticalflow` | 0.7685 | 0.8200 | 88.0% | 0.7240 | 0.8200 | 78.0% | 0.5299 [0.4534, 0.6042] |
| `compression` | 0.4650 | 0.4500 | 0.0% | 0.4625 | 0.4500 | 0.0% | 0.4858 [0.44, 0.535] |
| `final_score` | 0.7063 | 0.7262 | 91.0% | 0.6991 | 0.7386 | 85.0% | 0.5608 [0.4784, 0.6421] |

### Top 5 Highest-Scoring Real Clips (False Positives) — n=200 Evaluation (seed=7)

| Clip ID / Filename | Final Score | CLIP | VideoMAE | Flow | Resolution | FPS | Bitrate (kbps) |
|---|---:|---:|---:|---:|---|---:|---:|
| `329cbb9f4736494b5b6d82007d7c203f9d5b66289ce1c0922b0f47b80f9c7a3f.mp4` | 0.8544 | 0.9669 | 0.4691 | 0.8200 | 1024x1024 | 24.0 | 1317.9 |
| `8565d6634245d136f97437f72692df2786fd390b1700ed53831732cb29d461fc.mp4` | 0.8495 | 0.8986 | 0.5653 | 0.8800 | 1024x1024 | 24.0 | 1111.8 |
| `3bb905527b86684e36071621ada3678549858d485669bc91ff82de202ee08a10.mp4` | 0.8157 | 0.8881 | 0.5225 | 0.8200 | 1024x1024 | 24.0 | 1242.0 |
| `dcc40a9d6ac2bde4215a5e7c2a692cbddb1dc98ee23504a7311601dfa6ed3376.mp4` | 0.7972 | 0.1560 | 0.9125 | 0.8800 | 1024x1024 | 24.0 | 1235.1 |
| `0d6e1e085cc3cbad813f38011d8a2a42ac2b138a6a40da8255e34fc0b1d7ef57.mp4` | 0.7942 | 0.7801 | 0.5432 | 0.8800 | 1024x1024 | 24.0 | 1993.0 |

## n=50 Pilot (seed=42) (n_real=25, n_ai=25)

| Signal | Real Mean | Real Median | Real >0.65 | AI Mean | AI Median | AI >0.65 | ROC-AUC (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---|
| `clip` | 0.3116 | 0.2050 | 12.0% | 0.3905 | 0.3542 | 20.0% | 0.6048 [0.448, 0.7632] |
| `visual` | 0.5244 | 0.5375 | 20.0% | 0.5695 | 0.5857 | 36.0% | 0.56 [0.3792, 0.7216] |
| `temporal` | 0.4660 | 0.4500 | 4.0% | 0.4980 | 0.4500 | 12.0% | 0.54 [0.46, 0.62] |
| `frequency` | 0.4000 | 0.4000 | 0.0% | 0.4000 | 0.4000 | 0.0% | 0.5 [0.5, 0.5] |
| `noise` | 0.4500 | 0.4500 | 0.0% | 0.4900 | 0.4500 | 8.0% | 0.54 [0.5, 0.6] |
| `opticalflow` | 0.6908 | 0.8200 | 72.0% | 0.7592 | 0.8200 | 84.0% | 0.5864 [0.44, 0.736] |
| `compression` | 0.4780 | 0.4500 | 0.0% | 0.4580 | 0.4500 | 0.0% | 0.4 [0.3, 0.5] |
| `final_score` | 0.6862 | 0.7428 | 76.0% | 0.7090 | 0.7290 | 88.0% | 0.5392 [0.3727, 0.7056] |

### Top 5 Highest-Scoring Real Clips (False Positives) — n=50 Pilot (seed=42)

| Clip ID / Filename | Final Score | CLIP | VideoMAE | Flow | Resolution | FPS | Bitrate (kbps) |
|---|---:|---:|---:|---:|---|---:|---:|
| `8565d6634245d136f97437f72692df2786fd390b1700ed53831732cb29d461fc.mp4` | 0.8495 | 0.8986 | 0.5653 | 0.8800 | 1024x1024 | 24.0 | 1111.8 |
| `a29b4e337fb2cd7bab5dc7ec7445a888410a033013bc5dab5d708d18aa899b9b.mp4` | 0.8243 | 0.9293 | 0.4957 | 0.3000 | 1024x1024 | 24.0 | 1130.4 |
| `6e94008fa4a1e38a908178feb9a4717a229ef5f6cec66419d20ad07a70459882.mp4` | 0.7893 | 0.4029 | 0.5375 | 0.8800 | 1024x1024 | 24.0 | 1902.8 |
| `74b35e9265b593483b484b1af8b8a0503f0cc6af4ca8b41f606214ea784475d4.mp4` | 0.7892 | 0.3451 | 0.5383 | 0.8800 | 1024x1024 | 24.0 | 1185.0 |
| `0ce9a0e0018515c528dd7cc3993d8cde89aca042045bb212f5927e0a5e06d064.mp4` | 0.7683 | 0.1938 | 0.5549 | 0.8800 | 1024x1024 | 24.0 | 1581.0 |

## Exploratory Analysis (NOT a Result)

> **Status:** `exploratory, not a result` — L2 logistic regression (l2_reg=1.0, per-fold standardization, no hyperparameter search), 20x5-fold stratified CV on `n=200` (`GenBuster-Bench` only).

- **Mean out-of-fold ROC-AUC:** **0.6961** (std across 20 repeats: `0.0169`, range `[0.6468, 0.7213]`, IQR `[0.6901, 0.7072]`).
- **Per-fold ROC-AUC across 100 folds:** mean `0.7006` (std `0.0744`).
