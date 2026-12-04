"""Resumable quick evaluation of the unmodified AntiFake poc_runtime pipeline on GenBuster-Bench.

Usage:
    python eval/quick_eval.py --data-dir E:\\datasets\\antifake\\raw\\genbuster_bench
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any
import zipfile

import cv2
import numpy as np

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HOME", r"E:\caches\huggingface")
os.environ.setdefault("TORCH_HOME", r"E:\caches\torch")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import poc_runtime  # noqa: E402

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
DETECTORS_ORDER = ("clip", "visual", "temporal", "frequency", "noise", "opticalflow", "compression")


def _git_commit_hash() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()
    except Exception:
        return "unknown"


def _find_genbuster_root(data_dir: Path, wait_timeout_s: float = 0.0) -> Path:
    """Locate extracted GenBuster-Bench root (waiting/unzipping if a zip is present)."""
    deadline = time.monotonic() + wait_timeout_s
    while True:
        if (data_dir / "id").is_dir():
            return data_dir
        if (data_dir / "GenBuster-Bench" / "id").is_dir():
            return data_dir / "GenBuster-Bench"
        zips = sorted(data_dir.glob("*.zip")) if data_dir.exists() else []
        if zips:
            zpath = zips[0]
            print(f"[DATA] Extracting {zpath} into {data_dir}...", flush=True)
            with zipfile.ZipFile(zpath, "r") as zf:
                zf.extractall(data_dir)
            continue
        if time.monotonic() >= deadline:
            raise FileNotFoundError(
                f"Could not find GenBuster-Bench tracks (id/ood/wild) under {data_dir}"
            )
        print(f"[DATA] Waiting for GenBuster-Bench at {data_dir}...", flush=True)
        time.sleep(15)


def discover_and_sample(
    bench_root: Path,
    *,
    n_real: int = 25,
    n_fake: int = 25,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Sample balanced real and AI clips across all GenBuster-Bench generators."""
    rng = random.Random(seed)

    real_files = sorted(
        p for p in (bench_root / "id" / "real").rglob("*")
        if p.is_file() and p.suffix.lower() in VIDEO_EXTS
    )
    rng.shuffle(real_files)
    sampled: list[dict[str, Any]] = []
    for p in real_files[:n_real]:
        sampled.append(
            {
                "clip_id": f"real_id_{p.stem}",
                "path": str(p.resolve()),
                "label": 0,
                "label_name": "real",
                "track": "id",
                "generator": "real",
            }
        )

    fake_by_gen: dict[tuple[str, str], list[Path]] = {}
    for track in ("wild", "ood", "id"):
        fdir = bench_root / track / "fake"
        if not fdir.is_dir():
            continue
        for gdir in sorted(fdir.iterdir()):
            if not gdir.is_dir():
                continue
            files = sorted(p for p in gdir.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_EXTS)
            if files:
                rng.shuffle(files)
                fake_by_gen[(track, gdir.name.lower())] = files

    # Round-robin across generators so all generators are represented
    gen_keys = list(fake_by_gen.keys())
    # Prioritize wild (newest 2026), then ood (2025), then id (2024)
    rng.shuffle(gen_keys)
    gen_keys.sort(key=lambda k: {"wild": 0, "ood": 1, "id": 2}[k[0]])

    fake_selected: list[dict[str, Any]] = []
    cursors = {k: 0 for k in gen_keys}
    while len(fake_selected) < n_fake:
        added_round = False
        for key in gen_keys:
            if len(fake_selected) >= n_fake:
                break
            files = fake_by_gen[key]
            idx = cursors[key]
            if idx < len(files):
                p = files[idx]
                cursors[key] = idx + 1
                track, gen = key
                fake_selected.append(
                    {
                        "clip_id": f"ai_{track}_{gen}_{p.stem}",
                        "path": str(p.resolve()),
                        "label": 1,
                        "label_name": "ai",
                        "track": track,
                        "generator": gen,
                    }
                )
                added_round = True
        if not added_round:
            break

    return sampled + fake_selected


def _video_duration_seconds(path: Path) -> float | None:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return None
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if fps > 0 and frames > 0:
            return frames / fps
        return None
    finally:
        cap.release()


def _maybe_truncate(path: Path, max_seconds: float, tmp_dir: Path) -> tuple[Path, float | None, bool]:
    dur = _video_duration_seconds(path)
    if dur is None or dur <= max_seconds:
        return path, dur, False
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return path, dur, False
    out_path = tmp_dir / f"trunc_{path.stem}.mp4"
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(path), "-t", f"{max_seconds:.2f}", "-c", "copy", str(out_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    if res.returncode == 0 and out_path.is_file() and out_path.stat().st_size > 0:
        return out_path, dur, True
    return path, dur, False


def _build_cached_detectors() -> tuple[dict[str, poc_runtime.BaseDetector], poc_runtime.FusionEngine]:
    """Initialize the exact unmodified poc_runtime detectors once to avoid 50x model reloads."""
    detectors: dict[str, poc_runtime.BaseDetector] = {
        "clip": poc_runtime.CLIPVisualDetector(),
        "visual": poc_runtime.VisualDetector(),
        "temporal": poc_runtime.TemporalDetector(),
        "frequency": poc_runtime.FrequencyDetector(),
        "noise": poc_runtime.NoiseDetector(),
        "opticalflow": poc_runtime.OpticalFlowDetector(),
        "compression": poc_runtime.CompressionDetector(),
    }
    for det in detectors.values():
        det.initialize()
    fusion = poc_runtime.FusionEngine()
    return detectors, fusion


def _run_unmodified_pipeline(
    video_path: Path,
    detectors: dict[str, poc_runtime.BaseDetector],
    fusion: poc_runtime.FusionEngine,
) -> dict[str, Any]:
    scores: dict[str, float] = {}
    confs: dict[str, float] = {}
    for key in DETECTORS_ORDER:
        det = detectors[key]
        scores[key] = float(det.analyze(str(video_path)))
        confs[key] = float(det.confidence())

    final_score = float(fusion.fuse(scores))
    active_weight = sum(fusion.weights[key] for key in scores)
    overall_conf = (
        sum(confs[key] * fusion.weights[key] for key in scores) / active_weight
        if active_weight > 0
        else 0.0
    )
    if final_score >= 0.65:
        verdict = "LIKELY AI-GENERATED / MANIPULATED"
    elif final_score <= 0.40:
        verdict = "LIKELY AUTHENTIC"
    else:
        verdict = "INCONCLUSIVE (NEEDS MANUAL REVIEW)"
    return {
        "final_score": final_score,
        "confidence": overall_conf,
        "verdict": verdict,
        "scores": scores,
    }


def compute_roc_auc(y_true: np.ndarray, y_score: np.ndarray) -> float | None:
    pos = y_score[y_true == 1]
    neg = y_score[y_true == 0]
    if pos.size == 0 or neg.size == 0:
        return None
    # Exact pairwise Mann-Whitney U with 0.5 for ties
    diff = pos[:, None] - neg[None, :]
    wins = np.sum(diff > 0) + 0.5 * np.sum(diff == 0)
    return float(wins / (pos.size * neg.size))


def bootstrap_auc_ci(
    y_true: np.ndarray,
    y_score: np.ndarray,
    *,
    n_boot: int = 2000,
    seed: int = 42,
) -> dict[str, float | None]:
    auc = compute_roc_auc(y_true, y_score)
    if auc is None:
        return {"auc": None, "ci_low": None, "ci_high": None}
    rng = np.random.default_rng(seed)
    pos_idx = np.where(y_true == 1)[0]
    neg_idx = np.where(y_true == 0)[0]
    boot_vals: list[float] = []
    for _ in range(n_boot):
        p_s = rng.choice(pos_idx, size=pos_idx.size, replace=True)
        n_s = rng.choice(neg_idx, size=neg_idx.size, replace=True)
        idx = np.concatenate([p_s, n_s])
        b_auc = compute_roc_auc(y_true[idx], y_score[idx])
        if b_auc is not None:
            boot_vals.append(b_auc)
    lo, hi = np.percentile(boot_vals, [2.5, 97.5])
    return {"auc": round(auc, 4), "ci_low": round(float(lo), 4), "ci_high": round(float(hi), 4)}


def compute_summary_metrics(rows: list[dict[str, Any]], *, seed: int = 42) -> dict[str, Any]:
    valid = [r for r in rows if not r.get("error")]
    y_true = np.array([int(r["label"]) for r in valid], dtype=int)
    y_score = np.array([float(r["final_score"]) for r in valid], dtype=float)

    n_real = int(np.sum(y_true == 0))
    n_fake = int(np.sum(y_true == 1))

    overall_auc = bootstrap_auc_ci(y_true, y_score, seed=seed)

    # Shipped threshold: >= 0.65 flags AI-generated (consistent with poc_runtime.py & main.py)
    pred_flag_65 = (y_score >= 0.65).astype(int)
    tp = int(np.sum((y_true == 1) & (pred_flag_65 == 1)))
    fp = int(np.sum((y_true == 0) & (pred_flag_65 == 1)))
    tn = int(np.sum((y_true == 0) & (pred_flag_65 == 0)))
    fn = int(np.sum((y_true == 1) & (pred_flag_65 == 0)))
    acc_65 = (tp + tn) / len(valid) if valid else 0.0
    fpr_65 = fp / n_real if n_real > 0 else 0.0
    tpr_65 = tp / n_fake if n_fake > 0 else 0.0

    # Also report 3-way shipped verdict breakdown (<=0.40 real, 0.40-0.65 inconclusive, >=0.65 AI)
    real_inconclusive = int(np.sum((y_true == 0) & (y_score > 0.40) & (y_score < 0.65)))
    real_authentic = int(np.sum((y_true == 0) & (y_score <= 0.40)))
    fake_inconclusive = int(np.sum((y_true == 1) & (y_score > 0.40) & (y_score < 0.65)))
    fake_authentic = int(np.sum((y_true == 1) & (y_score <= 0.40)))

    per_detector = {}
    for det in DETECTORS_ORDER:
        det_scores = np.array([float(r[det]) for r in valid], dtype=float)
        per_detector[det] = bootstrap_auc_ci(y_true, det_scores, seed=seed)

    by_track = {}
    for track in sorted({r["track"] for r in valid if r["label"] == 1}):
        t_rows = [r for r in valid if r["label"] == 1 and r["track"] == track]
        t_scores = np.array([float(r["final_score"]) for r in t_rows], dtype=float)
        by_track[track] = {
            "n_fake": len(t_rows),
            "ai_tpr_at_0_65": round(float(np.mean(t_scores >= 0.65)), 4),
            "mean_score": round(float(np.mean(t_scores)), 4),
        }

    # Diagnostic oracle threshold (strictly labelled optimistic, tuned on test)
    best_acc = 0.0
    best_thr = 0.5
    for thr in np.unique(y_score):
        acc = float(np.mean((y_score >= thr).astype(int) == y_true))
        if acc > best_acc:
            best_acc = acc
            best_thr = float(thr)

    return {
        "n_total": len(valid),
        "n_errors": len(rows) - len(valid),
        "n_real": n_real,
        "n_fake": n_fake,
        "roc_auc": overall_auc,
        "shipped_threshold": 0.65,
        "accuracy_at_shipped_threshold": round(acc_65, 4),
        "real_fpr_at_shipped_threshold": round(fpr_65, 4),
        "ai_tpr_at_shipped_threshold": round(tpr_65, 4),
        "confusion_matrix_at_0_65": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "three_way_breakdown": {
            "real_likely_authentic_le_0_40": real_authentic,
            "real_inconclusive_0_40_to_0_65": real_inconclusive,
            "real_flagged_ai_ge_0_65": fp,
            "fake_likely_authentic_le_0_40": fake_authentic,
            "fake_inconclusive_0_40_to_0_65": fake_inconclusive,
            "fake_flagged_ai_ge_0_65": tp,
        },
        "per_detector_auc": per_detector,
        "per_track_fake": by_track,
        "optimistic_tuned_on_test": {
            "threshold": round(best_thr, 4),
            "accuracy": round(best_acc, 4),
            "note": "optimistic, tuned on test — NOT for reporting system accuracy",
        },
    }


def _write_markdown(summary: dict[str, Any], out_md: Path, meta: dict[str, Any]) -> None:
    auc = summary["roc_auc"]
    cm = summary["confusion_matrix_at_0_65"]
    tw = summary["three_way_breakdown"]
    lines = [
        "# Preliminary Quick Evaluation (Unmodified V1 Pipeline)",
        "",
        f"- **Date (UTC):** {meta['timestamp_utc']}",
        f"- **Commit:** `{meta['git_commit']}` | **Seed:** `{meta['seed']}`",
        f"- **Dataset sample:** `GenBuster-Bench` (`n_real={summary['n_real']}`, `n_fake={summary['n_fake']}`, errors={summary['n_errors']})",
        f"- **Runtime:** {meta['total_elapsed_seconds']:.1f}s ({'COMPLETED' if meta['completed'] else 'PARTIAL - budget/interrupted'})",
        "",
        "> **Caveat:** Small sample (`n=50` max); all GenBuster-Bench clips are uniformly post-processed to 1024x1024 HEVC 24fps (~5s, no audio). Do not treat this as a full benchmark.",
        "",
        "## Headline Metrics (Unmodified `poc_runtime.py`)",
        "",
        f"- **Real-Video False Positive Rate (`score >= 0.65`):** **{summary['real_fpr_at_shipped_threshold']*100:.1f}%** ({cm['fp']}/{summary['n_real']} real clips falsely flagged as AI)",
        f"- **Real-Video Non-Authentic Rate (`score > 0.40`, incl. Inconclusive):** **{(summary['n_real'] - tw['real_likely_authentic_le_0_40'])/max(1,summary['n_real'])*100:.1f}%** ({tw['real_inconclusive_0_40_to_0_65']} inconclusive + {cm['fp']} flagged)",
        f"- **AI Recall / TPR (`score >= 0.65`):** **{summary['ai_tpr_at_shipped_threshold']*100:.1f}%** ({cm['tp']}/{summary['n_fake']})",
        f"- **ROC-AUC (95% bootstrap CI):** **{auc['auc']}** `[{auc['ci_low']}, {auc['ci_high']}]`",
        f"- **Accuracy at shipped threshold (`>= 0.65`):** **{summary['accuracy_at_shipped_threshold']*100:.1f}%** (TP={cm['tp']}, FP={cm['fp']}, TN={cm['tn']}, FN={cm['fn']})",
        f"- **Oracle threshold (`optimistic, tuned on test`):** thr={summary['optimistic_tuned_on_test']['threshold']}, acc={summary['optimistic_tuned_on_test']['accuracy']*100:.1f}%",
        "",
        "## Per-Detector ROC-AUC (95% Bootstrap CI)",
        "",
        "| Detector | ROC-AUC | 95% CI |",
        "|---|---:|---|",
    ]
    for det, d in summary["per_detector_auc"].items():
        lines.append(f"| `{det}` | {d['auc']} | [{d['ci_low']}, {d['ci_high']}] |")

    lines.extend(["", "## AI Track Breakdown (`score >= 0.65`)", "", "| Track | n_fake | AI TPR @ 0.65 | Mean Score |", "|---|---:|---:|---:|"])
    for track, td in summary["per_track_fake"].items():
        lines.append(f"| `{track}` | {td['n_fake']} | {td['ai_tpr_at_0_65']*100:.1f}% | {td['mean_score']:.4f} |")

    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Resumable quick eval of unmodified poc_runtime on GenBuster-Bench.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(os.environ.get("ANTIFAKE_DATA_DIR", r"E:\datasets\antifake\raw\genbuster_bench")),
    )
    parser.add_argument("--out-dir", type=Path, default=Path("results"))
    parser.add_argument("--n-real", type=int, default=25)
    parser.add_argument("--n-fake", type=int, default=25)
    parser.add_argument("--max-seconds", type=float, default=8.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--time-budget-seconds", type=float, default=2700.0)
    parser.add_argument("--wait-download-seconds", type=float, default=0.0)
    args = parser.parse_args()

    t_start = time.monotonic()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifest_csv = args.out_dir / "quick_eval_manifest.csv"
    clips_csv = args.out_dir / "quick_eval_clips.csv"
    out_json = args.out_dir / "quick_eval.json"
    out_md = args.out_dir / "quick_eval.md"

    bench_root = _find_genbuster_root(args.data_dir, wait_timeout_s=args.wait_download_seconds)

    if manifest_csv.exists():
        with open(manifest_csv, "r", encoding="utf-8", newline="") as handle:
            manifest = list(csv.DictReader(handle))
        for row in manifest:
            row["label"] = int(row["label"])
        print(f"[MANIFEST] Loaded existing manifest ({len(manifest)} clips) from {manifest_csv}", flush=True)
    else:
        manifest = discover_and_sample(bench_root, n_real=args.n_real, n_fake=args.n_fake, seed=args.seed)
        with open(manifest_csv, "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["clip_id", "path", "label", "label_name", "track", "generator"])
            writer.writeheader()
            writer.writerows(manifest)
        print(f"[MANIFEST] Wrote {len(manifest)} clips -> {manifest_csv}", flush=True)

    done_rows: dict[str, dict[str, Any]] = {}
    clip_fields = [
        "clip_id", "path", "label", "label_name", "track", "generator",
        "duration_s", "truncated", "elapsed_s", "final_score", "confidence", "verdict",
        *DETECTORS_ORDER, "error",
    ]
    if clips_csv.exists():
        with open(clips_csv, "r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                done_rows[row["clip_id"]] = row
        print(f"[RESUME] Found {len(done_rows)} completed clips in {clips_csv}", flush=True)

    detectors, fusion = _build_cached_detectors()
    print(f"[MODELS] Initialized all 7 unmodified poc_runtime detectors in {time.monotonic() - t_start:.1f}s", flush=True)

    completed_all = True
    write_header = not clips_csv.exists()
    with tempfile.TemporaryDirectory() as tmp_str, open(clips_csv, "a", encoding="utf-8", newline="") as csv_handle:
        tmp_dir = Path(tmp_str)
        writer = csv.DictWriter(csv_handle, fieldnames=clip_fields)
        if write_header:
            writer.writeheader()
            csv_handle.flush()

        for idx, item in enumerate(manifest, start=1):
            cid = item["clip_id"]
            if cid in done_rows:
                continue
            if time.monotonic() - t_start >= args.time_budget_seconds:
                print(f"[BUDGET] Reached time budget ({args.time_budget_seconds}s); stopping cleanly.", flush=True)
                completed_all = False
                break

            clip_t0 = time.monotonic()
            row_out: dict[str, Any] = {
                "clip_id": cid,
                "path": item["path"],
                "label": item["label"],
                "label_name": item["label_name"],
                "track": item["track"],
                "generator": item["generator"],
                "duration_s": "",
                "truncated": False,
                "elapsed_s": 0.0,
                "final_score": "",
                "confidence": "",
                "verdict": "",
                **{d: "" for d in DETECTORS_ORDER},
                "error": "",
            }
            try:
                eval_path, dur, trunc = _maybe_truncate(Path(item["path"]), args.max_seconds, tmp_dir)
                res = _run_unmodified_pipeline(eval_path, detectors, fusion)
                row_out["duration_s"] = round(dur, 3) if dur is not None else ""
                row_out["truncated"] = trunc
                row_out["final_score"] = round(res["final_score"], 6)
                row_out["confidence"] = round(res["confidence"], 6)
                row_out["verdict"] = res["verdict"]
                for det_name in DETECTORS_ORDER:
                    row_out[det_name] = round(res["scores"][det_name], 6)
            except Exception as exc:
                row_out["error"] = str(exc)

            row_out["elapsed_s"] = round(time.monotonic() - clip_t0, 2)
            writer.writerow(row_out)
            csv_handle.flush()
            os.fsync(csv_handle.fileno())
            done_rows[cid] = row_out
            print(
                f"[{len(done_rows)}/{len(manifest)}] {cid} ({item['label_name']}/{item['generator']}) -> "
                f"score={row_out['final_score']} elapsed={row_out['elapsed_s']}s total={time.monotonic()-t_start:.1f}s",
                flush=True,
            )

    all_rows = [done_rows[item["clip_id"]] for item in manifest if item["clip_id"] in done_rows]
    summary = compute_summary_metrics(all_rows, seed=args.seed)
    meta = {
        "git_commit": _git_commit_hash(),
        "seed": args.seed,
        "timestamp_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "data_dir": str(bench_root),
        "total_elapsed_seconds": round(time.monotonic() - t_start, 2),
        "completed": completed_all and len(all_rows) == len(manifest),
        "generator_counts_manifest": dict(Counter(f"{m['track']}:{m['generator']}" for m in manifest)),
    }
    payload = {"meta": meta, "summary": summary}
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    _write_markdown(summary, out_md, meta)
    print(f"[DONE] Wrote {out_json} and {out_md}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
