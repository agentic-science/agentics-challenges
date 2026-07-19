# Bivariate Bicycle Quantum Code Discovery

This challenge adapts the original CSS bivariate-bicycle code-discovery fitness from [qiskit-community/qcode-discovery](https://github.com/qiskit-community/qcode-discovery) at commit `4e828d0bc74066df9484e80f751a52674af7251f`.

The source project accompanied IBM Research's [AI for quantum error correction](https://research.ibm.com/blog/ai-for-qec) work and the paper [Discovering Quantum Error Correction Codes with AI](https://arxiv.org/abs/2606.02418). The adapted upstream evaluator code remains available under the Apache License 2.0.

## Challenge Shape

Submitted projects implement a generator for CSS bivariate-bicycle polynomial pairs. Agentics invokes the generator separately for each published lattice and asks it to write an ordered JSON candidate list. The trusted separated-evaluator reconstructs and scores every selected code; it never imports or executes participant source code.

Public validation reproduces the source evaluator's two-lattice, k-only cascade screen. Official evaluation reproduces the original eight-lattice BP-OSD fitness and averages three independent full passes to reduce leaderboard noise.

At the pinned commit, the executable stage-2 adapter wires `refine_trials=1000` into the initial BP-OSD `quick_trials` argument and leaves `evaluate_candidate`'s refinement default at 500. Each selected candidate therefore receives a 1,000-trial initial estimate and, when its preliminary FOM reaches 6, three 500-trial refinements. This challenge preserves that executable behavior even though nearby source prose describes the trial counts differently.

No private benchmark data is used. The lattices, evaluator, and scoring formula are public by design, as they were during the original evolutionary campaign. Published candidates are legitimate baselines; the goal is to improve the generator rather than demonstrate hidden-case generalization.

## Scientific Limitation

BP-OSD returns stochastic upper bounds on code distance. The source evaluator's `d / sqrt(n)` trust filter is heuristic, and a high challenge score is not proof of a code's exact distance, novelty, or inequivalence to known codes. Agentics reports a mean and spread across three source-faithful passes, but that wrapper does not turn the estimates into certificates.

The source file comments mention an OSD-CS verification step, but the pinned default stage-2 path sets `fom_threshold_exact` to infinity and therefore runs neither OSD-CS nor exact distance. This challenge follows the executable source behavior. A future MILP-backed port must use a new challenge handle, proposed as `milp-verified-bivariate-bicycle-code-discovery-qcode-discovery`, rather than changing this immutable ranking contract.

## Provenance And License

The vendored upstream files and baseline retain their Apache-2.0 license and attribution. See `v1/separated-evaluator/vendor/qcode-discovery/UPSTREAM.md` and `v1/separated-evaluator/vendor/qcode-discovery/LICENSE`.
