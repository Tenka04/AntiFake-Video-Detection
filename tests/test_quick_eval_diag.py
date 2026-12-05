from __future__ import annotations

import unittest

from eval.diagnose_quick_eval import compute_diagnosis, exploratory_logreg_cv


class DiagnoseQuickEvalTests(unittest.TestCase):
    def test_diagnosis_and_exploratory_cv_smoke(self) -> None:
        rows = []
        for i in range(40):
            label = 1 if i >= 20 else 0
            base = 0.72 if label == 1 else 0.32
            rows.append(
                {
                    "clip_id": f"c_{i}",
                    "path": f"nonexistent_{i}.mp4",
                    "label": label,
                    "final_score": base + (i % 5) * 0.02,
                    "clip": base + (i % 3) * 0.03,
                    "visual": base,
                    "temporal": 0.45,
                    "frequency": 0.40,
                    "noise": 0.45,
                    "opticalflow": 0.80 if label == 1 else 0.30,
                    "compression": 0.45,
                }
            )
        diag = compute_diagnosis(rows, seed=7)
        self.assertEqual(diag["n_real"], 20)
        self.assertEqual(diag["n_ai"], 20)
        self.assertEqual(len(diag["top_5_real_false_positives"]), 5)
        self.assertGreater(diag["detectors"]["clip"]["auc"], 0.9)

        cv = exploratory_logreg_cv(rows, n_splits=5, n_repeats=4)
        self.assertEqual(cv["label"], "exploratory, not a result")
        self.assertGreater(cv["oof_auc_mean"], 0.9)


if __name__ == "__main__":
    unittest.main()
