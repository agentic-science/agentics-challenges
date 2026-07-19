from __future__ import annotations

import json
import math
import multiprocessing
import os
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


MAX_CANDIDATE_FILE_BYTES = 8 * 1024 * 1024
MAX_CANDIDATES = 5000
OFFICIAL_REPETITIONS = 3
TRUST_FULL = 1.3
TRUST_NONE = 2.0

Lattice = tuple[int, int]
Terms = list[tuple[int, int]]
Candidate = tuple[Terms, Terms]


@dataclass(frozen=True)
class CandidateCollection:
    candidates: dict[Lattice, list[Candidate]]
    submitted_counts: dict[Lattice, int]
    warnings: tuple[str, ...]


def _bounded_json(path: Path) -> Any:
    size = path.stat().st_size
    if size > MAX_CANDIDATE_FILE_BYTES:
        raise ValueError(f"candidates.json exceeds {MAX_CANDIDATE_FILE_BYTES} bytes")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError as error:
        raise ValueError("candidates.json must be UTF-8") from error
    except json.JSONDecodeError as error:
        raise ValueError(f"candidates.json is not valid JSON: {error.msg}") from error


def _term_list(raw: Any) -> Terms | None:
    if not isinstance(raw, list) or not 2 <= len(raw) <= 6:
        return None
    terms: Terms = []
    for pair in raw:
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or any(isinstance(value, bool) or not isinstance(value, int) for value in pair)
        ):
            return None
        terms.append((pair[0], pair[1]))
    if len(set(terms)) != len(terms):
        return None
    return terms


def _terms_in_lattice(terms: Terms, lattice: Lattice) -> bool:
    ell, m = lattice
    return all(0 <= x < ell and 0 <= y < m for x, y in terms)


def parse_candidate_document(payload: Any, lattice: Lattice) -> tuple[list[Candidate], int, list[str]]:
    if not isinstance(payload, dict) or set(payload) != {"candidates"}:
        raise ValueError("output must be an object containing only candidates")
    raw_candidates = payload["candidates"]
    if not isinstance(raw_candidates, list):
        raise ValueError("candidates must be an array")
    submitted_count = len(raw_candidates)
    warnings: list[str] = []
    parsed: list[Candidate] = []
    for index, raw in enumerate(raw_candidates[:MAX_CANDIDATES]):
        if not isinstance(raw, dict) or set(raw) != {"a_terms", "b_terms"}:
            parsed.append(([], []))
            warnings.append(f"candidate {index} has an invalid object shape")
            continue
        a_terms = _term_list(raw["a_terms"])
        b_terms = _term_list(raw["b_terms"])
        if (
            a_terms is None
            or b_terms is None
            or not _terms_in_lattice(a_terms, lattice)
            or not _terms_in_lattice(b_terms, lattice)
        ):
            parsed.append(([], []))
            warnings.append(f"candidate {index} has invalid or out-of-range polynomial terms")
            continue
        parsed.append((a_terms, b_terms))
    if submitted_count > MAX_CANDIDATES:
        warnings.append(f"candidate list was truncated from {submitted_count} to {MAX_CANDIDATES}")
    return parsed, submitted_count, warnings


def _positive_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field} must be a positive integer")
    return value


def _run_lattice(run: dict[str, Any]) -> Lattice:
    metadata = run.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError("run metadata must be an object")
    return _positive_int(metadata.get("ell"), "ell"), _positive_int(metadata.get("m"), "m")


def _run_completed(run_dir: Path) -> tuple[bool, str | None]:
    metadata_path = run_dir / "agentics-run.json"
    if not metadata_path.is_file():
        return False, "missing agentics-run.json"
    try:
        metadata = _bounded_json(metadata_path)
    except (OSError, ValueError) as error:
        return False, str(error)
    if not isinstance(metadata, dict):
        return False, "agentics-run.json must be an object"
    if metadata.get("timed_out") is True:
        return False, "solution timed out"
    exit_code = metadata.get("exit_code")
    if isinstance(exit_code, bool) or not isinstance(exit_code, int) or exit_code != 0:
        return False, f"solution exited with code {exit_code!r}"
    return True, None


def load_candidate_collection(runs_payload: Any, solution_runs_dir: Path) -> CandidateCollection:
    if not isinstance(runs_payload, dict) or not isinstance(runs_payload.get("runs"), list):
        raise ValueError("runs manifest must contain a runs array")
    candidates: dict[Lattice, list[Candidate]] = {}
    submitted_counts: dict[Lattice, int] = {}
    warnings: list[str] = []
    for run in runs_payload["runs"]:
        if not isinstance(run, dict) or not isinstance(run.get("run_name"), str):
            raise ValueError("every run must have a string run_name")
        run_name = run["run_name"]
        lattice = _run_lattice(run)
        if lattice in candidates:
            raise ValueError(f"duplicate lattice {lattice}")
        run_dir = solution_runs_dir / run_name
        completed, failure = _run_completed(run_dir)
        if not completed:
            candidates[lattice] = []
            submitted_counts[lattice] = 0
            warnings.append(f"{run_name}: {failure}")
            continue
        output_path = run_dir / "output" / "candidates.json"
        try:
            parsed, submitted_count, parse_warnings = parse_candidate_document(_bounded_json(output_path), lattice)
        except (OSError, ValueError) as error:
            candidates[lattice] = []
            submitted_counts[lattice] = 0
            warnings.append(f"{run_name}: {error}")
            continue
        candidates[lattice] = parsed
        submitted_counts[lattice] = submitted_count
        warnings.extend(f"{run_name}: {warning}" for warning in parse_warnings[:20])
    return CandidateCollection(candidates, submitted_counts, tuple(warnings))


def credible_fom(n: int, k: int, distance: int) -> float:
    if n <= 0 or k <= 0:
        return 0.0
    fallback = k / n
    if distance <= 0:
        return fallback
    ratio = distance / math.sqrt(n)
    raw_fom = k * distance * distance / n
    if ratio <= TRUST_FULL:
        return raw_fom
    if ratio >= TRUST_NONE:
        return fallback
    alpha = (TRUST_NONE - ratio) / (TRUST_NONE - TRUST_FULL)
    return alpha * raw_fom + (1.0 - alpha) * fallback


def score_stage1_metrics(metrics: dict[str, Any], lattice_count: int) -> dict[str, Any]:
    valid = [result for result in metrics.get("all_results", []) if result.get("k", 0) > 0]
    covered = {(result["ell"], result["m"]) for result in valid}
    if len(covered) < lattice_count:
        score = len(covered) * 0.001
    else:
        best_rate = max((float(result.get("encoding_rate", 0.0)) for result in valid), default=0.0)
        score = 0.1 + best_rate + math.log1p(float(metrics.get("num_high_k", 0))) / 10.0
    per_lattice: dict[Lattice, dict[str, float]] = {}
    for result in valid:
        lattice = (int(result["ell"]), int(result["m"]))
        stats = per_lattice.setdefault(lattice, {"valid_codes": 0.0, "high_k_codes": 0.0, "best_rate": 0.0})
        stats["valid_codes"] += 1.0
        if result.get("k", 0) >= 8:
            stats["high_k_codes"] += 1.0
        stats["best_rate"] = max(stats["best_rate"], float(result.get("encoding_rate", 0.0)))
    return {
        "stage1_score": score,
        "covered_lattices": len(covered),
        "valid_codes": len(valid),
        "high_k_codes": int(metrics.get("num_high_k", 0)),
        "lattices_with_high_k": int(metrics.get("lattices_with_high_k", 0)),
        "total_candidates": int(metrics.get("total_candidates", 0)),
        "per_lattice": per_lattice,
    }


def score_stage2_metrics(metrics: dict[str, Any], lattices: list[Lattice]) -> dict[str, Any]:
    per_lattice = {lattice: 0.0 for lattice in lattices}
    for result in metrics.get("all_results", []):
        lattice = (int(result.get("ell", 0)), int(result.get("m", 0)))
        if lattice not in per_lattice:
            continue
        value = credible_fom(
            int(result.get("n", 0)),
            int(result.get("k", 0)),
            int(result.get("d", 0)),
        )
        per_lattice[lattice] = max(per_lattice[lattice], value)
    return {
        "combined_score": sum(per_lattice.values()),
        "best_fom": float(metrics.get("best_fom", 0.0)),
        "valid_codes": int(metrics.get("num_valid", 0)),
        "high_k_codes": int(metrics.get("num_high_k", 0)),
        "lattices_with_high_k": int(metrics.get("lattices_with_high_k", 0)),
        "total_candidates": int(metrics.get("total_candidates", 0)),
        "per_lattice": per_lattice,
    }


def _load_upstream():
    vendor_root = Path(__file__).resolve().parent / "vendor" / "qcode-discovery"
    if str(vendor_root) not in sys.path:
        sys.path.insert(0, str(vendor_root))
    from evolve import openevolve_evaluator as upstream

    upstream._log_code_jsonl = lambda *_args, **_kwargs: None
    upstream.save_code = lambda *_args, **_kwargs: None
    upstream.update_pareto_front = lambda *_args, **_kwargs: []
    return upstream


def _generator(candidate_map: dict[Lattice, list[Candidate]]) -> Callable[[int, int], list[Candidate]]:
    def generate(ell: int, m: int) -> list[Candidate]:
        return candidate_map.get((ell, m), [])

    return generate


def evaluate_stage1(collection: CandidateCollection, lattices: list[Lattice]) -> dict[str, Any]:
    upstream = _load_upstream()
    metrics = upstream._run_evaluation(_generator(collection.candidates), lattices, quick=True)
    metrics["total_candidates"] = sum(collection.submitted_counts.get(lattice, 0) for lattice in lattices)
    return score_stage1_metrics(metrics, len(lattices))


def require_complete_upstream_pass(metrics: dict[str, Any]) -> None:
    upstream_errors = metrics.get("errors")
    if not isinstance(upstream_errors, list):
        raise RuntimeError("upstream evaluation returned an invalid errors field")
    if upstream_errors:
        details = "; ".join(str(error) for error in upstream_errors[:8])
        raise RuntimeError(f"upstream evaluation did not complete every lattice: {details}")


def evaluate_official_pass(
    candidate_map: dict[Lattice, list[Candidate]],
    submitted_counts: dict[Lattice, int],
    lattices: list[Lattice],
) -> dict[str, Any]:
    upstream = _load_upstream()
    # Preserve the pinned adapter's executable behavior: this value becomes
    # evaluate_candidate.quick_trials, while its refinement default stays 500.
    metrics = upstream._run_evaluation(
        _generator(candidate_map),
        lattices,
        quick=False,
        refine_trials=1000,
    )
    require_complete_upstream_pass(metrics)
    metrics["total_candidates"] = sum(submitted_counts.get(lattice, 0) for lattice in lattices)
    return score_stage2_metrics(metrics, lattices)


def aggregate_official_passes(pass_results: list[dict[str, Any]], lattices: list[Lattice]) -> dict[str, Any]:
    if len(pass_results) != OFFICIAL_REPETITIONS:
        raise RuntimeError(f"expected {OFFICIAL_REPETITIONS} complete passes, found {len(pass_results)}")
    scores = [float(result["combined_score"]) for result in pass_results]
    per_lattice = {
        lattice: statistics.fmean(float(result["per_lattice"][lattice]) for result in pass_results)
        for lattice in lattices
    }
    return {
        "score": statistics.fmean(scores),
        "score_stddev": statistics.pstdev(scores),
        "score_min": min(scores),
        "score_max": max(scores),
        "mean_best_fom": statistics.fmean(float(result["best_fom"]) for result in pass_results),
        "valid_codes": int(pass_results[0]["valid_codes"]),
        "high_k_codes": int(pass_results[0]["high_k_codes"]),
        "lattices_with_high_k": int(pass_results[0]["lattices_with_high_k"]),
        "total_candidates": int(pass_results[0]["total_candidates"]),
        "per_lattice": per_lattice,
        "pass_scores": scores,
    }


def evaluate_official(collection: CandidateCollection, lattices: list[Lattice]) -> dict[str, Any]:
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=OFFICIAL_REPETITIONS, mp_context=context) as executor:
        futures = [
            executor.submit(
                evaluate_official_pass,
                collection.candidates,
                collection.submitted_counts,
                lattices,
            )
            for _ in range(OFFICIAL_REPETITIONS)
        ]
        pass_results = [future.result() for future in futures]
    return aggregate_official_passes(pass_results, lattices)
