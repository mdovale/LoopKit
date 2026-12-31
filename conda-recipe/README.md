# conda-forge recipe for loopkit

This directory holds a conda-forge recipe for the `loopkit` package. Submit it
yourself: do not expect this repository to open a staged-recipes pull request
or create a feedstock.

The recipe uses the v1 `recipe.yaml` format. conda-forge staged-recipes currently
asks for that format on new packages.

## What the recipe packages

- Package name: `loopkit`
- Build type: `noarch: python`
- Source: the PyPI sdist
- Version in this draft: `2.0.0`
- License: `BSD-3-Clause`, with `license_file: LICENSE`
- Maintainer: `mdovale`

Runtime requirements follow `pyproject.toml`:

| PyPI / import name | conda-forge package |
| --- | --- |
| numpy | numpy |
| scipy | scipy |
| matplotlib | matplotlib-base |
| tqdm | tqdm |
| control | control |
| sympy | sympy |
| joblib | joblib |

`matplotlib-base` is the conda-forge package that provides the Matplotlib
library. The `matplotlib` conda package also pulls in a Qt stack that LoopKit
does not need.

`pyproject.toml` lists `requires-python = ">=3.9"`. conda-forge currently sets
the global `python_min` to `3.11`, which is already higher than 3.9, so the
recipe uses `${{ python_min }}` and does not override it.

`pytikz` is required only for `loop.block_diagram()`. It is not on PyPI or
conda-forge, so it stays an optional extra and is not a run requirement. The
package imports without it. `PyMuPDF` and `IPython` are also diagram extras and
are not run requirements.

The tests import `loopkit` and the main subpackages, then run `pip check`, on
`${{ python_min }}.*` and on the latest Python (`"*"`).

## SHA256 placeholder

`2.0.0` is not on PyPI yet. The latest published sdist is `1.0.1`. The recipe
therefore carries a placeholder hash:

```
sha256: 0000000000000000000000000000000000000000000000000000000000000000
```

After `loopkit 2.0.0` is published, replace that value with the SHA256 of
`loopkit-2.0.0.tar.gz` from https://pypi.org/project/loopkit/#files, and delete
the placeholder comments.

## Build from this checkout

The committed recipe downloads the PyPI sdist. To build the current tree,
copy the recipe, point `source` at this checkout, and set `context.version` to
the version in `pyproject.toml`. rattler-build does not load conda-forge
pinnings, so pass `python_min` on the command line.

From the repository root:

```bash
mkdir -p /tmp/loopkit-recipe /tmp/loopkit-conda-out
python3 - <<'PY'
from pathlib import Path
src = Path("conda-recipe/recipe.yaml").read_text()
old = '''source:
  url: https://files.pythonhosted.org/packages/source/l/loopkit/loopkit-${{ version }}.tar.gz
  # PLACEHOLDER: 2.0.0 is not on PyPI yet (latest published sdist is 1.0.1).
  # Replace this value with the SHA256 of loopkit-2.0.0.tar.gz from
  # https://pypi.org/project/loopkit/#files before submitting to staged-recipes.
  sha256: 0000000000000000000000000000000000000000000000000000000000000000
'''
new = "source:\n  path: " + str(Path(".").resolve()) + "\n"
if old not in src:
    raise SystemExit("source block in conda-recipe/recipe.yaml has changed")
Path("/tmp/loopkit-recipe/recipe.yaml").write_text(src.replace(old, new, 1))
PY
rattler-build build --recipe /tmp/loopkit-recipe/recipe.yaml -c conda-forge --variant python_min=3.11 --output-dir /tmp/loopkit-conda-out
```

If `pyproject.toml` no longer says `2.0.0`, set `context.version` in the
copied recipe to that version.

### Local build result

The command above was run with rattler-build 0.82.0 against this checkout
(`2.0.0.dev0`). The build succeeded.

- Artifact: `loopkit-2.0.0.dev0-pyhf69ad22_0.conda` (`noarch`)
- Host Python: 3.11.18
- Tests: imports of `loopkit`, `loopkit.loop`, `loopkit.loops`, and
  `loopkit.components` passed on Python 3.11 and on Python 3.15 (`"*"`)
- `pip check`: `No broken requirements found.`
- rattler-build: `all tests passed!`

A separate install of the same tree, with NumPy, SciPy, Matplotlib, tqdm,
control, SymPy, and joblib, imported `loopkit` with `pytikz`, PyMuPDF, and
IPython absent.

Lint the recipe on its own, not from the LoopKit repository root:

```bash
mkdir -p /tmp/lint-loopkit/loopkit
cp conda-recipe/recipe.yaml /tmp/lint-loopkit/loopkit/recipe.yaml
conda-smithy recipe-lint --conda-forge /tmp/lint-loopkit/loopkit
```

That copy reported `is in fine form`.

## Submit to staged-recipes

Wait until `loopkit 2.0.0` is on PyPI and the SHA256 in `recipe.yaml` is the
real hash of that sdist.

1. Fork https://github.com/conda-forge/staged-recipes and clone the fork.
2. Create a branch from `main`.
3. Copy this recipe into the fork:

   ```bash
   mkdir -p recipes/loopkit
   cp /path/to/LoopKit/conda-recipe/recipe.yaml recipes/loopkit/recipe.yaml
   ```

4. Confirm `context.version` is `2.0.0` and `sha256` matches the PyPI sdist.
   Remove the placeholder comments once the hash is real.
5. Build locally, using the same `python_min` variant as above, after restoring
   the PyPI `url` and `sha256` in the copy you are about to submit. The
   staged-recipes tree can also be built with `python build-locally.py`.
6. Lint:

   ```bash
   conda-smithy recipe-lint --conda-forge recipes/loopkit
   ```

7. Push the branch to your fork and open a pull request against
   `conda-forge/staged-recipes`. Fill in the staged-recipes checklist. When the
   pull request is ready, ask for review with `@conda-forge/help-python`.

After that pull request is merged, conda-forge creates `loopkit-feedstock` and
builds the package. Later version updates go to the feedstock, not to
staged-recipes.

## Bump for 2.0.0

This draft recipe already targets `2.0.0`. After the first conda-forge
package exists, a later 2.0.0 rebuild on the feedstock uses these steps.
When LoopKit 2.0.0 is on PyPI:

1. In the feedstock recipe, set `context.version` to `2.0.0`.
2. Set `sha256` to the hash of `loopkit-2.0.0.tar.gz` from PyPI.
3. Reset `build.number` to `0`.
4. Compare `requirements.run` with `pyproject.toml` on the 2.0.0 tag. Keep
   `matplotlib-base` for Matplotlib, and keep `pytikz` out of the run
   requirements.
5. Leave `python_min` on the global conda-forge value unless 2.0.0 requires a
   newer Python than that floor.
6. Rebuild from the 2.0.0 sdist or from a local path override of the 2.0.0
   tree, and confirm the import tests and `pip check` still pass.
7. Open a pull request on `conda-forge/loopkit-feedstock`.

If 2.0.0 changes the runtime dependencies, update the run requirements in the
same pull request as the version bump.
