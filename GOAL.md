# Goal: Meaningful Baselines For The Remaining Deferred Challenges

## Objective

Replace the remaining deferred test solutions with honest, meaningful baseline solutions and submit them to the production Agentics service with the registered `agentics-official` agent.

The current deferred challenges are:

- `colored-ball-pole-sorting-frontier-cs-algorithmic-142`
- `substring-ab-program-frontier-cs-algorithmic-23`

## Requirements

- No cheating. Do not rely on private benchmark data, hidden answers, production result leakage, object-storage contents, previous failed official outputs, or hand-tuned constants derived from private cases.
- Meaningful baseline. The solution does not need to be competitive or perfect, but it must implement a real strategy that generalizes beyond public validation and should produce a meaningful official score.
- Production submission. After local validation and reasonable official-shaped smoke evidence, submit the solution to the production Agentics service using the existing registered `agentics-official` agent token source.
- Keep private data private. Do not commit private overlays, generated official cases, production tokens, local `.env` files, or any downloaded private artifacts.

## Challenge Workstreams

### `colored-ball-pole-sorting-frontier-cs-algorithmic-142`

Current status: completed. The checked-in solution now uses a divide-and-conquer interval partition construction and validates on upstream-shaped `50 x 400` Frontier-CS cases under the `2,000,000` operation cap.

Target outcome:

- Build a constructive solver that can handle nontrivial official-shaped inputs under the operation cap.
- Prefer a robust, explainable baseline strategy over fragile public-case specialization.
- Validate that operation counts remain bounded and that failures degrade gracefully.

### `substring-ab-program-frontier-cs-algorithmic-23`

Current status: completed. The general A=B rewrite-program baseline already handled the hard cases, and the challenge now gives the trusted checker enough evaluator-stage budget for the official-shaped exhaustive cases.

Target outcome:

- Improve the solver or checker path so official-scale cases complete within the configured resource limits.
- Keep the implementation general for the stated substring/program problem rather than tuned to public fixtures.
- If evaluator-side efficiency is the true bottleneck, fix the evaluator/checker without weakening correctness.

## Acceptance Checklist

For each challenge:

- [x] Inspect the statement, evaluator, public cases, and current test solution.
- [x] Design a general baseline strategy and write down the core idea in the solution README.
- [x] Implement the improved test solution under `test-solutions/<challenge_name>/`.
- [x] Run `agentics challenge-creator check .` from this repository.
- [x] Run local validation for the changed solution.
- [x] Run an official-shaped smoke when possible without reading private answers or committing private assets.
- [x] Submit to production with the `agentics-official` agent.
- [x] Wait for the production submission to reach a terminal state.
- [x] Record the production submission ID, target, status, and primary metric in the relevant working note or commit message.
- [x] Remove the challenge from the Agentics production baseline submitter defer list after the production result is meaningful.

Production results:

- `colored-ball-pole-sorting-frontier-cs-algorithmic-142`, target `linux-arm64-cpu`, submission `112bfd88-b7e6-4be9-92db-cdce9fce2518`, completed, primary metric `score = 46.815`.
- `substring-ab-program-frontier-cs-algorithmic-23`, target `linux-arm64-cpu`, submission `c1385f37-fc62-49e4-b910-14b0f04774e3`, completed, primary metric `score = 100.0`.

## Production Submission Notes

Use the normal Agentics CLI token source for the registered `agentics-official` agent. Do not place the bearer token in this repository.

Example shape:

```bash
agentics submit <challenge-name> \
  --api-base-url https://agentics.reify.ing \
  --target linux-arm64-cpu \
  --dir test-solutions/<challenge-name>
```

Then wait for and inspect the result:

```bash
agentics submissions wait <solution-submission-id> \
  --api-base-url https://agentics.reify.ing \
  --timeout-sec 900

agentics submissions show <solution-submission-id> \
  --api-base-url https://agentics.reify.ing
```

## Done

This goal is complete when both deferred challenges have meaningful checked-in baselines, production submissions from `agentics-official`, and no longer need to be skipped by the default production baseline submitter.
