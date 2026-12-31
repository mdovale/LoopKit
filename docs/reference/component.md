# Component

A `Component` is one block: a name, a sample rate, a discrete transfer function, and an optional `Dimension`. Build one, then put it in a `LOOP`, or read its response directly.

```python
from loopkit.component import Component
```

## Goal

Hold a rational discrete transfer function and evaluate it at frequencies in hertz.

## Scope

In: `Component` and the module-level `transfer_function` in `loopkit/component.py`.

Out: the concrete controllers and filters in `loopkit.components`. Those subclass `Component` and replace the coefficients.

## Behavior and conventions

`sps` is the sample rate in hertz and must be positive. A non-positive rate raises `ValueError`.

`tf` selects how the coefficients are built.

- `tf=None` (the default) uses `nume` and `deno`. Defaults are `[1.0]` and `[1.0]`, a gain of 1. Coefficients are highest power of `z` first. The sample time stored on the python-control object is `1/sps`.
- A string is parsed with SymPy after `normalize_tf_string`. `domain="z"` (the default) treats the expression as a polynomial in `z`. `domain="s"` treats it as a polynomial in `s` and discretizes it with `scipy.signal.cont2discrete(..., method="bilinear")` at `dt=1/sps`. The expression must use the symbol that matches `domain`. Any other `domain` raises `ValueError`. A parse failure raises `ValueError`.
- A real number becomes a constant gain.
- A `control.TransferFunction` is copied. Coefficients are rounded to 16 decimal places.
- A tuple or list `(nume, deno)` is stored as discrete coefficients at `dt=1/sps`. `domain` is not consulted for this form.
- Any other type raises `ValueError`.

After construction:

- `TE` is the `control.TransferFunction`.
- `TF(f)` returns a complex array, one sample per frequency in hertz. It evaluates `nume` and `deno` on `z = exp(1j * 2π f / sps)`.
- `mag(f)`, `mag_dB(f)`, `phase(f)`, and `phase_deg(f)` are magnitude (linear or dB) and phase (radians or degrees). `phase_unwrapped` and `phase_deg_unwrapped` unwrap those.
- `unit` is a `Dimension`. The default is dimensionless.

`a + b` is a parallel sum. `a * b` is a series product. The product's unit is `a.unit * b.unit`. The sum keeps `a.unit`. Passing anything other than a `Component` raises `TypeError`. The new block's `TF` adds or multiplies the two callables, so an extrapolated `TF` is preserved. The new `TE` is `control.parallel` or `control.series` of the polynomials. If either operand has `TE is None`, the result is a frequency-domain `Component` with `TE is None`.

`modify(new_nume, new_deno=None)` replaces the numerator and, if given, the denominator, then calls `update()`. `update()` rebuilds `TE` and `TF` from `nume` and `deno`. If the component was added to a loop, `update()` also refreshes that loop and runs its callbacks.

`extrapolate_tf(f_trans, power=-2, size=2, solver=True)` replaces `TF` with a response that follows a power law `a * (1j * 2π f)**power` for frequencies at or below `f_trans`, and keeps the polynomial response above `f_trans`. `solver=True` anchors the law on the sample nearest `f_trans`. `solver=False` fits `size` samples at and above `f_trans`. This does not change `nume`, `deno`, or `TE`.

`group_delay(omega)` calls `scipy.signal.group_delay((nume, deno), omega, fs=2*np.pi*sps)` and divides the result by `sps`. `omega` is the frequency grid passed through to SciPy. The docstring on the method describes the return as seconds.

`bode(frfr, dB=False, deg=True, wrap=True)` returns `(mag, phase)`, each shaped like `frfr` (hertz). Magnitude within `mag_rtol`/`mag_atol` of 1 (defaults `1e-14`) is snapped to 1 before the optional dB conversion. Wrapped phase uses `[-180, 180]` degrees or `[-π, π]` radians, and a sample within `phase_rtol`/`phase_atol` of ±180° (defaults `1e-12` and `1e-12`) is snapped to −180° when `deg=True`.

`bode_plot(frfr, ...)` draws that response and returns `(ax_mag, ax_phase)`. An empty `frfr` raises `ValueError`. Magnitude is `loglog` unless `dB=True`, in which case it is `semilogx`. Phase is always `semilogx`. The method applies `loopkit.plots.default_rc` for the duration of the call.

`transfer_function(f, com, extrapolate=False, f_trans=0.1, power=-2, size=2, solver=True)` is the function behind `TF`. `Component.TF` is `functools.partial(transfer_function, com=self)`.

## Example

```python
import numpy as np
from loopkit.component import Component

sps = 10_000.0
plant = Component(
    "Plant",
    sps=sps,
    tf="1 / (s**2 + 2*s + 1)",
    domain="s",
)
f = np.logspace(-1, 3, 5)
response = plant.TF(f=f)
mag, phase_deg = plant.bode(f, dB=True, deg=True)
print(response.shape, mag.shape, phase_deg.shape)
print(plant.nume, plant.deno)
```

`response` is complex and has shape `(5,)`. `mag` is in dB. `phase_deg` is in degrees, wrapped. `nume` and `deno` are the bilinear discretization of `1 / (s**2 + 2s + 1)` at 10 kHz, highest power first.

## Key files

- `loopkit/component.py`
- `tests/test_component.py`
