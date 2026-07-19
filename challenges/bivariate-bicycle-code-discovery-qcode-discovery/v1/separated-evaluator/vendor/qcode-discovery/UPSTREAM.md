# Vendored qcode-discovery Sources

- Repository: https://github.com/qiskit-community/qcode-discovery
- Commit: `4e828d0bc74066df9484e80f751a52674af7251f`
- Commit date: 2026-06-02
- License: Apache License 2.0
- Citation: https://arxiv.org/abs/2606.02418

The `evaluation` package and `evolve/openevolve_evaluator.py` are copied without behavioral edits from the pinned source. The Agentics adapter calls the upstream in-memory evaluation cascade, disables its result-persistence side effects, and supplies candidate values parsed from participant JSON instead of dynamically importing participant Python.

The upstream default CSS evaluator imports its later MILP helpers at module load time, so the corresponding evaluator source is included even though this challenge invokes only the original BP-OSD path. OpenEvolve, LiteLLM, tracking integrations, result datasets, and campaign scripts are not vendored or installed.
