from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "separated-evaluator"))

from scoring import (  # noqa: E402
    MAX_CANDIDATES,
    aggregate_official_passes,
    credible_fom,
    load_candidate_collection,
    parse_candidate_document,
    require_complete_upstream_pass,
    score_stage1_metrics,
    score_stage2_metrics,
)


class CandidateParsingTests(unittest.TestCase):
    def test_preserves_order_and_replaces_invalid_candidates(self) -> None:
        payload = {
            "candidates": [
                {"a_terms": [[1, 0], [0, 1]], "b_terms": [[0, 0], [2, 0]]},
                {"a_terms": [[1, 0]], "b_terms": [[0, 0], [2, 0]]},
                {"a_terms": [[3, 0], [0, 2]], "b_terms": [[0, 3], [1, 0]]},
            ]
        }
        parsed, submitted, warnings = parse_candidate_document(payload, (6, 6))
        self.assertEqual(submitted, 3)
        self.assertEqual(parsed[0][0], [(1, 0), (0, 1)])
        self.assertEqual(parsed[1], ([], []))
        self.assertEqual(parsed[2][0], [(3, 0), (0, 2)])
        self.assertEqual(len(warnings), 1)

    def test_rejects_terms_outside_the_lattice_without_reordering(self) -> None:
        payload = {
            "candidates": [
                {"a_terms": [[1, 0], [0, 1]], "b_terms": [[0, 0], [2, 0]]},
                {"a_terms": [[6, 0], [0, 1]], "b_terms": [[0, 0], [2, 0]]},
                {"a_terms": [[1, 0], [0, 1]], "b_terms": [[0, -1], [2, 0]]},
            ]
        }
        parsed, submitted, warnings = parse_candidate_document(payload, (6, 6))
        self.assertEqual(submitted, 3)
        self.assertNotEqual(parsed[0], ([], []))
        self.assertEqual(parsed[1:], [([], []), ([], [])])
        self.assertEqual(len(warnings), 2)

    def test_truncates_after_source_cap(self) -> None:
        candidate = {"a_terms": [[1, 0], [0, 1]], "b_terms": [[0, 0], [2, 0]]}
        parsed, submitted, warnings = parse_candidate_document(
            {"candidates": [candidate] * (MAX_CANDIDATES + 2)},
            (6, 6),
        )
        self.assertEqual(submitted, MAX_CANDIDATES + 2)
        self.assertEqual(len(parsed), MAX_CANDIDATES)
        self.assertIn("truncated", warnings[-1])

    def test_failed_solution_run_contributes_no_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run_dir = root / "lattice-6x6"
            run_dir.mkdir()
            (run_dir / "agentics-run.json").write_text(
                json.dumps({"exit_code": 1, "timed_out": False}), encoding="utf-8"
            )
            runs = {"runs": [{"run_name": "lattice-6x6", "metadata": {"ell": 6, "m": 6}}]}
            collection = load_candidate_collection(runs, root)
        self.assertEqual(collection.candidates[(6, 6)], [])
        self.assertEqual(collection.submitted_counts[(6, 6)], 0)
        self.assertIn("exited with code", collection.warnings[0])


class FitnessTests(unittest.TestCase):
    def test_trust_filter_boundaries_and_interpolation(self) -> None:
        n = 100
        k = 10
        self.assertEqual(credible_fom(n, k, 13), 16.9)
        self.assertEqual(credible_fom(n, k, 20), 0.1)
        middle = credible_fom(n, k, 16)
        alpha = (2.0 - 1.6) / (2.0 - 1.3)
        self.assertAlmostEqual(middle, alpha * 25.6 + (1.0 - alpha) * 0.1)

    def test_stage1_requires_complete_lattice_coverage(self) -> None:
        metrics = {
            "all_results": [
                {"ell": 6, "m": 6, "k": 12, "encoding_rate": 1 / 6},
            ],
            "num_high_k": 1,
            "lattices_with_high_k": 1,
            "total_candidates": 1,
        }
        partial = score_stage1_metrics(metrics, 2)
        self.assertEqual(partial["stage1_score"], 0.001)
        metrics["all_results"].append({"ell": 12, "m": 6, "k": 12, "encoding_rate": 1 / 12})
        metrics["num_high_k"] = 2
        complete = score_stage1_metrics(metrics, 2)
        self.assertAlmostEqual(complete["stage1_score"], 0.1 + 1 / 6 + math.log1p(2) / 10)

    def test_stage2_takes_best_credible_fom_per_lattice(self) -> None:
        metrics = {
            "all_results": [
                {"ell": 6, "m": 6, "n": 72, "k": 12, "d": 6},
                {"ell": 6, "m": 6, "n": 72, "k": 8, "d": 4},
                {"ell": 12, "m": 6, "n": 144, "k": 12, "d": 12},
            ],
            "best_fom": 12.0,
            "num_valid": 3,
            "num_high_k": 3,
            "lattices_with_high_k": 2,
            "total_candidates": 3,
        }
        result = score_stage2_metrics(metrics, [(6, 6), (12, 6)])
        self.assertEqual(result["per_lattice"][(6, 6)], 6.0)
        self.assertEqual(result["per_lattice"][(12, 6)], 12.0)
        self.assertEqual(result["combined_score"], 18.0)

    def test_three_pass_aggregate_uses_population_spread(self) -> None:
        lattices = [(6, 6)]
        passes = [
            {
                "combined_score": score,
                "best_fom": score + 1,
                "valid_codes": 10,
                "high_k_codes": 5,
                "lattices_with_high_k": 1,
                "total_candidates": 20,
                "per_lattice": {(6, 6): score},
            }
            for score in (2.0, 4.0, 6.0)
        ]
        result = aggregate_official_passes(passes, lattices)
        self.assertEqual(result["score"], 4.0)
        self.assertAlmostEqual(result["score_stddev"], math.sqrt(8 / 3))
        self.assertEqual(result["score_min"], 2.0)
        self.assertEqual(result["score_max"], 6.0)
        self.assertEqual(result["per_lattice"][(6, 6)], 4.0)

    def test_three_pass_aggregate_rejects_partial_completion(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "expected 3 complete passes"):
            aggregate_official_passes([], [(6, 6)])

    def test_official_pass_rejects_upstream_lattice_errors(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "did not complete every lattice"):
            require_complete_upstream_pass({"errors": ["(12,6): dependency failure"]})


if __name__ == "__main__":
    unittest.main()
