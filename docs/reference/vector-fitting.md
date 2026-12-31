# Vector fitting

`loopkit.vectfit3` fits a rational model to samples of `F(s)` by relaxed vector fitting. `vectfit` relocates a starting pole set once and, unless skipped, solves for the residues.

```python
from loopkit.vectfit3 import opts, vectfit
```

The implementation follows B. Gustavsen and A. Semlyen, "Rational approximation of frequency domain responses by Vector Fitting", IEEE Trans. Power Delivery, vol. 14, no. 3, 1999, with the relaxed non-triviality condition of B. Gustavsen, "Improving the pole relocating properties of vector fitting", IEEE Trans. Power Delivery, vol. 21, no. 3, 2006.

## Goal

Turn samples of a frequency response into poles, a state-space model, and the fitted samples.

## Scope

In: `vectfit` and the module-level `opts` dict.

The other public names in the same file are steps of that fit, not a second user interface: `opts_errorCheck`, `dim_errorCheck`, `identifyPoles`, `sortPoles`, `buildSER`, `flat2full`, `buildRES`, and `vectfitPlot`. Their roles are at the end of this page. Skip them unless you are calling a step by hand.

Out: using the fit as a `Component`. The return is NumPy arrays and a dict. Nothing here calls `Component`. An `FRDComponent` can turn its samples into a rational `Component` with `to_rational`; see [frd.md](frd.md).

## Behavior and conventions

```python
vectfit(F, s, poles, weights, opts=opts, graphsTitle="Vector Fitting Results")
```

`s` is complex frequency in rad/s, shape `(N,)`, typically `1j * 2π f` with `f` in hertz. `poles` is the starting pole vector, shape `(n,)`, complex. `weights` is either shape `(N,)` or, for an element-wise weight, `(Nc, N)`.

`F` is shape `(N,)` for one response or `(Nc, N)` for several. The code documents these as `np.complex128`.

`opts` is a dict. The module global `opts` is the default object, so copy it before changing a flag. The keys the checker actually reads are:

| Key | Default | Role |
|-----|---------|------|
| `relax` | `True` | Relaxed non-triviality |
| `stable` | `True` | Flip unstable poles into the left half-plane |
| `asymp` | `2` | `1` forces `D = 0` and `E = 0`. `2` fits `D` and keeps `E = 0`. `3` fits both `D` and `sE` |
| `skip_pole` | `False` | Skip pole relocation |
| `skip_res` | `False` | Skip the residue solve |
| `cmplx_ss` | `True` | Complex state space. `False` builds a real block-diagonal `A` |
| `symm_mat` | `False` | Treat `F` as a lower triangle of a symmetric matrix |
| `RMO_data` | `True` | Matrix elements are row-major |
| `spy1` | `False` | Plot the first pole-identification stage |
| `spy2` | `True` | Plot the fit when residues are solved |
| `logx`, `logy` | `True` | Log axes on those plots |
| `errplot` | `True` | Add a log10 relative-error panel |
| `phaseplot` | `False` | Add a phase panel |
| `legend` | `True` | Legend on those plots |

`opts_errorCheck` returns `True` when `asymp` is not 1, 2, or 3, or when any other value is not a bool. It prints a message and does not raise. `dim_errorCheck` returns `True` when `s` or `poles` is not 1-D, or when `F` or `weights` does not line up with `s`. If either check returns `True`, `vectfit` prints a line and returns `False`.

A successful call returns `(SER, poles, rmserr, fit)`.

- `poles` is the relocated pole vector.
- `fit` has the same shape the function used internally for `F` (`(Nc, N)` even for a scalar input, which is reshaped).
- `rmserr` is `sqrt(sum(|fit - F|**2)) / sqrt(Nc * N)`.
- `SER` is a dict with `A`, `B`, `C`, `D`, `E`, plus `cmplx_ss`, `symm_mat`, and `RMO_data`. The model is `C (sI - A)^{-1} B + D + sE`.

`spy2=True` calls `vectfitPlot`, which opens a Matplotlib figure. For a headless run, pass a copy of `opts` with `spy1`, `spy2`, and `errplot` set to `False`.

If `s[0] == 0`, a starting pole of 0 is replaced so the first sample is not a division by zero. Input arrays are copied before the fit.

The fit is meant to be called again with the returned poles as the next start. One call is one relocation.

## Example

```python
import numpy as np
from loopkit.vectfit3 import opts, vectfit

f = np.logspace(1, 5, 200)
s = 1j * 2 * np.pi * f
w0 = 2 * np.pi * 1e3
F = 1 / (1 + s / w0)  # analog low-pass, cutoff 1 kHz
poles0 = np.array([-2 * np.pi * 1e2, -2 * np.pi * 1e4], dtype=complex)
weights = np.ones(f.size)
local = dict(opts)
local["spy1"] = False
local["spy2"] = False
local["errplot"] = False

SER, poles, rmserr, fit = vectfit(F, s, poles0, weights, opts=local)
print(poles.shape, fit.shape, float(rmserr))
print(sorted(SER))
```

`poles` has shape `(2,)`. `fit` has shape `(1, 200)`. `rmserr` is a small float for this two-pole start on a one-pole target. `SER` contains `A`, `B`, `C`, `D`, and `E`.

## Other names in the module

`identifyPoles` labels diagonal entries of a pole matrix as real or as one half of a conjugate pair. `sortPoles` orders real poles first, by magnitude, then conjugate pairs with the positive imaginary part first. `buildSER` packs `A`, `B`, `C`, `D`, `E` and, when asked, converts a complex `A` into 2×2 real blocks. `buildRES` regroups a residue matrix. `flat2full` expands a packed triangular matrix. `vectfitPlot(F, fit, s, opts, initialState=False, titleLabel=...)` draws magnitude, and error or phase when those flags are set. Frequency on the x axis is `real(s / (2π 1j))`, so `s` must be `1j * 2π f`.

## Key files

- `loopkit/vectfit3.py`
- `tests/test_vectfit.py`
