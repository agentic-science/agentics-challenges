from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from seed_solution import generate_candidates


def positive_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field} must be a positive integer")
    return value


def main() -> int:
    input_dir = Path(os.environ["AGENTICS_INPUT_DIR"])
    output_dir = Path(os.environ["AGENTICS_OUTPUT_DIR"])
    instance = json.loads((input_dir / "instance.json").read_text(encoding="utf-8"))
    if not isinstance(instance, dict) or instance.get("schema_version") != 1:
        raise ValueError("instance.json must be a schema-version-1 object")
    ell = positive_int(instance.get("ell"), "ell")
    m = positive_int(instance.get("m"), "m")
    max_candidates = positive_int(instance.get("max_candidates"), "max_candidates")
    generated = generate_candidates(ell, m)[:max_candidates]
    candidates = [
        {
            "a_terms": [[int(x), int(y)] for x, y in a_terms],
            "b_terms": [[int(x), int(y)] for x, y in b_terms],
        }
        for a_terms, b_terms in generated
    ]
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "candidates.json").write_text(
        json.dumps({"candidates": candidates}, separators=(",", ":")),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
