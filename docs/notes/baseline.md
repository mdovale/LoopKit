# Baseline test run

Recorded on current `main` at commit `7fc130c` (`chore: ignore the local MkDocs build`) before the CI matrix and lint changes.

## Local run

- Date: 2026-12-31
- Command: `pip install -e '.[dev]'` then `MPLBACKEND=Agg pytest`
- Python: 3.12.16
- Packages: numpy 2.6.0, scipy 1.18.1, matplotlib 3.11.2, control 0.10.2, sympy 1.14.0, joblib 1.6.0, tqdm 4.70.2, pytest 9.2.0

Result:

```
======================= 295 passed, 3 warnings in 2.48s ========================
```

The three warnings come from `control.statesp` assigning to `ndarray.shape`, which NumPy 2.5 deprecated. They are in the dependency, not in LoopKit.

## GitHub Actions on the same commit

Workflow [tests](https://github.com/mdovale/LoopKit/actions/runs/49160062146) on `7fc130c`:

| Job | Result |
| --- | --- |
| pytest (3.10) | 295 passed in 2.96s |
| pytest (3.12) | 295 passed, 3 warnings in 4.49s |

The docs build on that commit succeeded. The Pages deploy job failed after the artifact was uploaded; that is tracked separately from this test baseline.
