"""Generate per-detector diagnosis tables, top false-positive list, and exploratory CV."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

import cv2
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.quick_eval import DETECTORS_ORDER, bootstrap_auc_ci, compute_roc_auc  # noqa: E402

FIELDS = (*DETECTORS_ORDER, "final_score")


def load_clip_rows(csv_path: Path) -> list[dict[str, Any]]:
    with open(csv_path, "r", encoding="utf-8", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if not (r.get("error") or "").strip()]
    for r in rows:
        r["label"] = int(r["label"])
        for f in FIELDS:
            r[f] = float(r[f])
    return rows


def probe_media_info(path_str: str) -> dict[str, Any]:
    path = Path(path_str)
    info: dict[str, Any] = {
        "resolution": "unknown",
        "fps": None,
        "bitrate_kbps": None,
    }
    if not path.is_file():
        return info

    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        cmd = [
            ffprobe, "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate,bit_rate:format=bit_rate",
            "-of", "json",
            str(path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
        if res.returncode == 0:
            data = json.loads(res.stdout)
            streams = data.get("streams") or []
            fmt = data.get("format") or {}
            st = streams[0] if streams else {}
            w = st.get("width")
            h = st.get("height")
            if w and h:
                info["resolution"] = f"{w}x{h}"
            rate = st.get("r_frame_rate", "")
            if "/" in rate:
                num, den = rate.split("/", 1)
                if float(den) > 0:
                    info["fps"] = round(float(num) / float(den), 3)
            br = st.get("bit_rate") or fmt.get("bit_rate")
            if br and str(br).isdigit():
                info["bitrate_kbps"] = round(int(br) / 1000.0, 1)
            return info

    cap = cv2.VideoCapture(str(path))
    if cap.isOpened():
        try:
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = float(cap.get(cv2.CAP_PROP_FPS))
            if w > 0 and h > 0:
                info["resolution"] = f"{w}x{h}"
            if fps > 0:
                info["fps"] = round(fps, 3)
        finally:
            cap.release()
    return info


def compute_diagnosis(rows: list[dict[str, Any]], *, seed: int = 42) -> dict[str, Any]:
    y_true = np.array([r["label"] for r in rows], dtype=int)
    real_mask = y_true == 0
    ai_mask = y_true == 1

    det_stats: dict[str, Any] = {}
    for field in FIELDS:
        vals = np.array([r[field] for r in rows], dtype=float)
        r_vals = vals[real_mask]
        a_vals = vals[ai_mask]
        auc_info = bootstrap_auc_ci(y_true, vals, seed=seed)
        det_stats[field] = {
            "real_mean": round(float(np.mean(r_vals)), 4),
            "real_median": round(float(np.median(r_vals)), 4),
            "real_frac_gt_0_65": round(float(np.mean(r_vals > 0.65)), 4),
            "ai_mean": round(float(np.mean(a_vals)), 4),
            "ai_median": round(float(np.median(a_vals)), 4),
            "ai_frac_gt_0_65": round(float(np.mean(a_vals > 0.65)), 4),
            "auc": auc_info["auc"],
            "ci_low": auc_info["ci_low"],
            "ci_high": auc_info["ci_high"],
        }

    real_rows = sorted(
        [r for r in rows if r["label"] == 0],
        key=lambda r: (-r["final_score"], r["clip_id"]),
    )
    top_fps: list[dict[str, Any]] = []
    for r in real_rows[:5]:
        media = probe_media_info(r["path"])
        top_fps.append(
            {
                "clip_id": r["clip_id"],
                "filename": Path(r["path"]).name,
                "path": r["path"],
                "final_score": round(r["final_score"], 4),
                "clip": round(r["clip"], 4),
                "visual": round(r["visual"], 4),
                "opticalflow": round(r["opticalflow"], 4),
                "temporal": round(r["temporal"], 4),
                "frequency": round(r["frequency"], 4),
                "noise": round(r["noise"], 4),
                "compression": round(r["compression"], 4),
                **media,
            }
        )

    return {
        "n_total": len(rows),
        "n_real": int(np.sum(real_mask)),
        "n_ai": int(np.sum(ai_mask)),
        "detectors": det_stats,
        "top_5_real_false_positives": top_fps,
    }


def _fit_logistic_l2(X: np.ndarray, y: np.ndarray, *, l2_reg: float = 1.0, max_iter: int = 50) -> tuple[np.ndarray, float]:
    """Fit L2-regularized logistic regression on standardized features via Newton-IRLS."""
    n, d = X.shape
    Xb = np.hstack([X, np.ones((n, 1), dtype=float)])
    w = np.zeros(d + 1, dtype=float)
    reg_mat = np.eye(d + 1, dtype=float) * l2_reg
    reg_mat[-1, -1] = 0.0  # do not penalize bias

    for _ in range(max_iter):
        z = np.clip(Xb @ w, -30.0, 30.0)
        p = 1.0 / (1.0 + np.exp(-z))
        grad = Xb.T @ (p - y) + reg_mat @ w
        weights = np.clip(p * (1.0 - p), 1e-8, None)
        hess = (Xb.T * weights) @ Xb + reg_mat + 1e-6 * np.eye(d + 1)
        step = np.linalg.solve(hess, grad)
        w -= step
        if float(np.linalg.norm(step)) < 1e-6:
            break

    return w[:-1], float(w[-1])


def _stratified_kfold_indices(y: np.ndarray, n_splits: int, rng: np.random.Generator) -> list[np.ndarray]:
    pos_idx = np.where(y == 1)[0]
    neg_idx = np.where(y == 0)[0]
    rng.shuffle(pos_idx)
    rng.shuffle(neg_idx)
    pos_folds = np.array_split(pos_idx, n_splits)
    neg_folds = np.array_split(neg_idx, n_splits)
    return [np.concatenate([pos_folds[i], neg_folds[i]]) for i in range(n_splits)]


def exploratory_logreg_cv(
    rows: list[dict[str, Any]],
    *,
    n_splits: int = 5,
    n_repeats: int = 20,
    l2_reg: float = 1.0,
) -> dict[str, Any]:
    """Pre-specified 20x5-fold stratified CV logistic regression (exploratory, not a result)."""
    X = np.array([[r[d] for d in DETECTORS_ORDER] for r in rows], dtype=float)
    y = np.array([r["label"] for r in rows], dtype=int)

    repeat_oof_aucs: list[float] = []
    fold_aucs: list[float] = []

    for rep in range(n_repeats):
        rng = np.random.default_rng(1000 + rep)
        folds = _stratified_kfold_indices(y, n_splits, rng)
        oof_probs = np.zeros(len(y), dtype=float)
        all_idx = np.arange(len(y))

        for val_idx in folds:
            tr_mask = np.ones(len(y), dtype=bool)
            tr_mask[val_idx] = False
            tr_idx = all_idx[tr_mask]

            mu = X[tr_idx].mean(axis=0)
            sd = X[tr_idx].std(axis=0)
            sd = np.where(sd < 1e-8, 1.0, sd)

            X_tr = (X[tr_idx] - mu) / sd
            X_va = (X[val_idx] - mu) / sd
            w, b = _fit_logistic_l2(X_tr, y[tr_idx], l2_reg=l2_reg)
            logits = np.clip(X_va @ w + b, -30.0, 30.0)
            probs = 1.0 / (1.0 + np.exp(-logits))
            oof_probs[val_idx] = probs

            f_auc = compute_roc_auc(y[val_idx], probs)
            if f_auc is not None:
                fold_aucs.append(f_auc)

        oof_auc = compute_roc_auc(y, oof_probs)
        if oof_auc is not None:
            repeat_oof_aucs.append(oof_auc)

    r_arr = np.array(repeat_oof_aucs, dtype=float)
    f_arr = np.array(fold_aucs, dtype=float)
    return {
        "label": "exploratory, not a result",
        "model": f"L2 logistic regression (l2_reg={l2_reg}, per-fold standardization, no hyperparameter search)",
        "features": list(DETECTORS_ORDER),
        "n_samples": len(y),
        "cv_scheme": f"{n_repeats}x{n_splits}-fold stratified CV",
        "oof_auc_mean": round(float(r_arr.mean()), 4),
        "oof_auc_std": round(float(r_arr.std(ddof=1)), 4),
        "oof_auc_min": round(float(r_arr.min()), 4),
        "oof_auc_max": round(float(r_arr.max()), 4),
        "oof_auc_iqr": [round(float(np.percentile(r_arr, 25)), 4), round(float(np.percentile(r_arr, 75)), 4)],
        "per_fold_auc_mean": round(float(f_arr.mean()), 4),
        "per_fold_auc_std": round(float(f_arr.std(ddof=1)), 4),
    }


def _render_diag_table(title: str, diag: dict[str, Any]) -> list[str]:
    lines = [
        f"## {title} (n_real={diag['n_real']}, n_ai={diag['n_ai']})",
        "",
        "| Signal | Real Mean | Real Median | Real >0.65 | AI Mean | AI Median | AI >0.65 | ROC-AUC (95% CI) |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for field in FIELDS:
        d = diag["detectors"][field]
        lines.append(
            f"| `{field}` | {d['real_mean']:.4f} | {d['real_median']:.4f} | {d['real_frac_gt_0_65']*100:.1f}% | "
            f"{d['ai_mean']:.4f} | {d['ai_median']:.4f} | {d['ai_frac_gt_0_65']*100:.1f}% | "
            f"{d['auc']} [{d['ci_low']}, {d['ci_high']}] |"
        )
    lines.extend(["", f"### Top 5 Highest-Scoring Real Clips (False Positives) — {title}", "", "| Clip ID / Filename | Final Score | CLIP | VideoMAE | Flow | Resolution | FPS | Bitrate (kbps) |", "|---|---:|---:|---:|---:|---|---:|---:|"])
    for fp in diag["top_5_real_false_positives"]:
        lines.append(
            f"| `{fp['filename']}` | {fp['final_score']:.4f} | {fp['clip']:.4f} | {fp['visual']:.4f} | {fp['opticalflow']:.4f} | "
            f"{fp['resolution']} | {fp['fps']} | {fp['bitrate_kbps']} |"
        )
    lines.append("")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Diagnose n=50 and n=200 quick_eval results.")
    parser.add_argument("--n50-csv", type=Path, default=Path("results/quick_eval_clips.csv"))
    parser.add_argument("--n200-csv", type=Path, default=Path("results/eval_n200/quick_eval_clips.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("results/eval_n200"))
    args = parser.parse_args()

    rows_50 = load_clip_rows(args.n50_csv)
    rows_200 = load_clip_rows(args.n200_csv)

    diag_50 = compute_diagnosis(rows_50, seed=42)
    diag_200 = compute_diagnosis(rows_200, seed=7)
    exploratory = exploratory_logreg_cv(rows_200)

    payload = {
        "pilot_n50": diag_50,
        "eval_n200": diag_200,
        "exploratory_cv_n200": exploratory,
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_json = args.out_dir / "diagnosis.json"
    out_md = args.out_dir / "diagnosis.md"
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    md_lines = [
        "# AntiFake Detector Diagnosis (n=50 Pilot vs n=200 Follow-up)",
        "",
        "Run on unmodified `poc_runtime.py` weights and thresholds (no tuning between `n=50` pilot and `n=200`).",
        "",
    ]
    md_lines.extend(_render_diag_table("n=200 Evaluation (seed=7)", diag_200))
    md_lines.extend(_render_diag_table("n=50 Pilot (seed=42)", diag_50))
    md_lines.extend(
        [
            "## Exploratory Analysis (NOT a Result)",
            "",
            f"> **Status:** `{exploratory['label']}` — {exploratory['model']}, {exploratory['cv_scheme']} on `n={exploratory['n_samples']}` (`GenBuster-Bench` only).",
            "",
            f"- **Mean out-of-fold ROC-AUC:** **{exploratory['oof_auc_mean']}** (std across 20 repeats: `{exploratory['oof_auc_std']}`, range `[{exploratory['oof_auc_min']}, {exploratory['oof_auc_max']}]`, IQR `[{exploratory['oof_auc_iqr'][0]}, {exploratory['oof_auc_iqr'][1]}]`).",
            f"- **Per-fold ROC-AUC across 100 folds:** mean `{exploratory['per_fold_auc_mean']}` (std `{exploratory['per_fold_auc_std']}`).",
        ]
    )
    out_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_json} and {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
