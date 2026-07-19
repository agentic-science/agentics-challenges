from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from enum import Enum
from pathlib import Path
from typing import Any


ENV_PROJECT_DIR = "evaluator-env"
PYTHON_INSTALL_DIR = "uv-python"
PYTHON_REQUEST = "3.12"
SUPPORTED_TARGET = "linux-arm64-cpu"


class EvaluationMode(str, Enum):
    VALIDATION = "validation"
    OFFICIAL = "official"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Set up qcode-discovery evaluation")
    parser.add_argument("--challenge-dir", required=True)
    parser.add_argument("--setup-dir", required=True)
    parser.add_argument("--mode", choices=[mode.value for mode in EvaluationMode], required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--runs-file", required=True)
    return parser.parse_args()


def load_config(challenge_dir: Path) -> dict[str, Any]:
    path = challenge_dir / "public" / "lattices.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise RuntimeError("public/lattices.json must be a schema-version-1 object")
    return payload


def lattice_pairs(raw: Any, field: str) -> list[tuple[int, int]]:
    if not isinstance(raw, list) or not raw:
        raise RuntimeError(f"{field} must be a non-empty array")
    lattices: list[tuple[int, int]] = []
    for value in raw:
        if (
            not isinstance(value, list)
            or len(value) != 2
            or any(isinstance(item, bool) or not isinstance(item, int) or item <= 0 for item in value)
        ):
            raise RuntimeError(f"{field} entries must be positive [ell, m] integer pairs")
        lattices.append((value[0], value[1]))
    if len(set(lattices)) != len(lattices):
        raise RuntimeError(f"{field} must not contain duplicate lattices")
    return lattices


def find_managed_python(setup_dir: Path, env: dict[str, str]) -> Path:
    install_dir = setup_dir / PYTHON_INSTALL_DIR
    subprocess.run(
        ["uv", "python", "install", PYTHON_REQUEST, "--install-dir", str(install_dir)],
        check=True,
        env=env,
        timeout=900,
    )
    candidates = sorted(install_dir.glob("*/bin/python"))
    if not candidates:
        raise RuntimeError(f"uv did not install managed Python under {install_dir}")
    return candidates[0]


def copy_and_sync_environment(challenge_dir: Path, setup_dir: Path) -> None:
    source = challenge_dir / "resources" / ENV_PROJECT_DIR
    project_dir = setup_dir / ENV_PROJECT_DIR
    shutil.copytree(source, project_dir)
    env = os.environ.copy()
    env["UV_CACHE_DIR"] = str(setup_dir / "uv-cache")
    env["UV_LINK_MODE"] = "copy"
    env["UV_PROJECT_ENVIRONMENT"] = str(project_dir / ".venv")
    python = find_managed_python(setup_dir, env)
    subprocess.run(
        [
            "uv",
            "sync",
            "--frozen",
            "--project",
            str(project_dir),
            "--python",
            str(python),
            "--no-dev",
            "--no-install-project",
        ],
        check=True,
        env=env,
        timeout=1200,
    )
    shutil.rmtree(setup_dir / "uv-cache", ignore_errors=True)


def build_runs(lattices: list[tuple[int, int]], max_candidates: int) -> dict[str, Any]:
    runs = []
    for ell, m in lattices:
        runs.append(
            {
                "run_name": f"lattice-{ell}x{m}",
                "interface": "file_system",
                "stdin_json": None,
                "stdin_text": None,
                "input_files": [
                    {
                        "path": "instance.json",
                        "content_json": {
                            "schema_version": 1,
                            "ell": ell,
                            "m": m,
                            "max_candidates": max_candidates,
                        },
                    }
                ],
                "output_files": ["candidates.json"],
                "metadata": {"ell": ell, "m": m},
            }
        )
    return {"runs": runs}


def checked_runs_path(setup_dir: Path, raw_path: str) -> Path:
    path = Path(raw_path).resolve()
    try:
        path.relative_to(setup_dir.resolve())
    except ValueError as error:
        raise RuntimeError("--runs-file must be located under --setup-dir") from error
    return path


def main() -> int:
    args = parse_args()
    mode = EvaluationMode(args.mode)
    if args.target != SUPPORTED_TARGET:
        raise RuntimeError(f"unsupported target {args.target!r}")
    challenge_dir = Path(args.challenge_dir).resolve()
    setup_dir = Path(args.setup_dir).resolve()
    setup_dir.mkdir(parents=True, exist_ok=True)
    config = load_config(challenge_dir)
    max_candidates = config.get("max_candidates")
    if isinstance(max_candidates, bool) or not isinstance(max_candidates, int) or max_candidates <= 0:
        raise RuntimeError("max_candidates must be a positive integer")
    field = "validation_lattices" if mode is EvaluationMode.VALIDATION else "official_lattices"
    lattices = lattice_pairs(config.get(field), field)
    copy_and_sync_environment(challenge_dir, setup_dir)
    runs_path = checked_runs_path(setup_dir, args.runs_file)
    runs_path.parent.mkdir(parents=True, exist_ok=True)
    runs_path.write_text(json.dumps(build_runs(lattices, max_candidates), indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
