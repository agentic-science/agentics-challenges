# Bivariate Bicycle Quantum Code Discovery

Design a program that generates candidate CSS bivariate-bicycle quantum LDPC codes. Your program is evaluated with the original trust-filtered fitness used by IBM's `qcode-discovery` evolutionary campaign.

## Submission Interface

Submit a `zip_project` containing `agentics.solution.json`. Agentics invokes the declared run command once per lattice with these environment variables:

- `AGENTICS_INPUT_DIR`: read-only input directory.
- `AGENTICS_OUTPUT_DIR`: writable output directory.

Read `AGENTICS_INPUT_DIR/instance.json`:

```json
{"schema_version": 1, "ell": 12, "m": 6, "max_candidates": 5000}
```

Write `AGENTICS_OUTPUT_DIR/candidates.json`:

```json
{
  "candidates": [
    {
      "a_terms": [[3, 0], [0, 1], [0, 2]],
      "b_terms": [[0, 3], [1, 0], [2, 0]]
    }
  ]
}
```

Each exponent pair represents the monomial `x^a y^b`. Every polynomial must contain 2–6 distinct pairs with `0 <= a < ell` and `0 <= b < m`. Candidate order is significant. The evaluator reads at most 8 MiB and evaluates only the first 5,000 candidates for each lattice.

Your run command has no network access. It may use any language and does not need `qldpc`; the trusted evaluator constructs and scores the codes independently.

## Public Validation

Validation uses lattices `(6,6)` and `(12,6)` and computes only the logical dimension `k`. Both lattices must have at least one candidate with `k > 0`.

When both lattices are covered, the validation score is:

$$
S_1 = 0.1 + \max(k/n) + \frac{\log(1 + N_{k\ge8})}{10}.
$$

Partial coverage receives `0.001` per covered lattice and remains below the original cascade threshold.

## Official Evaluation

Official scoring uses these published lattices:

```text
(12,6), (6,12), (12,12), (24,6),
(15,12), (30,6), (16,9), (18,8)
```

For each lattice, the evaluator computes `n` and `k` for every candidate, keeps candidates with `k >= 8`, and selects at most ten for distance estimation. Selection first preserves distinct `k` values, then distinct `A` polynomials, and finally fills remaining slots in stable score and submission order.

Selected candidates receive a 1,000-trial BP-OSD distance estimate. Candidates whose preliminary figure of merit is at least 6 receive three additional 500-trial BP-OSD batches, with the smallest observed upper bound retained. These counts follow the pinned adapter's executable argument wiring; nearby source prose describes different defaults.

For a candidate with parameters `[[n,k,d]]`, the raw figure of merit is:

$$
F = \frac{k d^2}{n}.
$$

The source evaluator applies a credibility filter using `r = d / sqrt(n)`:

- `r <= 1.3`: use the full raw FOM.
- `r >= 2.0`: discard the distance contribution and use the encoding rate `k/n`.
- Between the thresholds: linearly interpolate between raw FOM and `k/n`.

One pass score is the sum of the best credible value on each lattice. Agentics runs three independent passes in parallel and ranks by their arithmetic mean:

$$
\text{score} = \frac{S^{(1)} + S^{(2)} + S^{(3)}}{3}.
$$

Higher `score` is better. `score_stddev`, `score_min`, `score_max`, the per-lattice credible FOM means, and aggregate candidate statistics are reported for diagnosis but do not break ties.

## Interpretation And Limitations

BP-OSD produces stochastic upper bounds on distance. A reported `d` or FOM is not a proof of exact distance. The `d / sqrt(n)` filter is an empirical heuristic intended to prevent obviously inflated upper bounds from dominating evolution.

The pinned source comments mention OSD-CS, but its executable default stage-2 path sets `fom_threshold_exact` to infinity and therefore runs neither OSD-CS nor exact distance. This challenge follows that executable behavior.

The official lattices and published candidates are intentionally public. Reusing known codes is a legitimate baseline, but a high leaderboard score does not establish novelty or inequivalence. Exact scientific claims require independent verification.

A future MILP-backed challenge will use the separate handle `milp-verified-bivariate-bicycle-code-discovery-qcode-discovery`. Its stronger verification must not replace this challenge's published scoring contract.

## Provenance

This challenge adapts [qiskit-community/qcode-discovery](https://github.com/qiskit-community/qcode-discovery) commit `4e828d0bc74066df9484e80f751a52674af7251f`, released under Apache-2.0. See IBM Research's [AI for quantum error correction](https://research.ibm.com/blog/ai-for-qec) and [arXiv:2606.02418](https://arxiv.org/abs/2606.02418).
