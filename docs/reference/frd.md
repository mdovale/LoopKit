# Frequency-response data

An `FRDComponent` is a loop block defined by measured frequencies and a complex response, not by a rational transfer function.

```python
from loopkit.components import FRDComponent
```

## Goal

Put a measured frequency response into a `LOOP` and evaluate `G`, `H`, and `E` on a frequency grid that may sit between the samples, and optionally outside the measured band.

## Scope

In: `FRDComponent` in `loopkit/components/frd.py`, including log-frequency interpolation, power-law extrapolation, and `to_rational`.

Out: the low-level `vectfit` call. That interface is in [vector-fitting.md](vector-fitting.md). A worked measured-response example is in [measured-response.md](../tutorials/measured-response.md).

## Behavior and conventions

```python
FRDComponent(
    name, sps, f, response, unit=None, interp="log", extrapolate=None, power=-2
)
```

`sps` must be positive. `name` must be a non-empty string. `f` and `response` must be 1-D arrays of the same length, with at least one sample. `f` must be real, finite, strictly positive, and strictly increasing, in hertz. `response` must be finite. A real `response` is stored as complex. Any other input raises `ValueError`, except a `unit` that is not a `Dimension`, which raises `TypeError`. Omitting `unit` stores a dimensionless `Dimension`.

The constructor copies `f` and `response`. Later edits to the caller's arrays do not change the component.

`interp` is `"log"` by default. `None` keeps sample-only lookup. Any other value raises `ValueError`. `extrapolate` is `None` by default. `"power"` continues the response outside the measured band. Any other value raises `ValueError`. `power` is the exponent of that law and must be a finite real number. The default is `-2`.

`TE`, `nume`, and `deno` are `None`. There is no python-control polynomial for a measured response.

`TF(f)` returns a complex value at each requested frequency.

- A query that equals a stored frequency returns that stored sample exactly.
- With `interp="log"`, a query between two samples interpolates. Magnitude is linear in log frequency when every sample has positive magnitude, and linear in magnitude against log frequency if any sample is zero. Phase is unwrapped, then interpolated linearly against log frequency. The interpolant needs at least two samples.
- With `interp=None`, a query that is not a sample and lies inside the measured band raises `ValueError`.
- A query below the first sample or above the last sample raises `ValueError` when `extrapolate` is `None`. The message says that extrapolation is off.
- With `extrapolate="power"`, those out-of-band queries follow `a * (1j * 2π f)**power`. The low-frequency tail is anchored on the first sample and the high-frequency tail on the last sample, using `tf_power_extrapolate`. Query frequencies must be positive.

A subset of the samples is allowed, and the query order does not have to match the stored order.

`bode` and `bode_plot` use `TF`, so they take any grid that `TF` accepts.

`a * b` and `a + b` still work when one operand is an `FRDComponent`. The result is a frequency-domain `Component` with `TE is None`. Its `TF` multiplies or adds the operand callables, so the product can be evaluated wherever both operands can be evaluated.

`LOOP.update()` builds `Gc` from that product. When `Gc.TE` is `None`, `Hc` and `Ec` are frequency-domain blocks whose callables are `Hf` and `Ef`. `Gf`, `Hf`, and `Ef` are the usual products and closed-loop combinations, evaluated at the frequencies passed in. With interpolation on, a loop that contains an FRD can use a grid that is not the sample grid, as long as every block can evaluate that grid.

`modify`, `update` on a rational `Component`, `group_delay`, and `extrapolate_tf` raise `ValueError` on a block with no rational transfer function. `LOOP.noise_propagation_t` raises `ValueError` when the closed path has no `TE`. `noise_propagation_asd` uses the frequency-domain path and needs a grid that `TF` accepts.

`to_rational(order=6)` fits the stored samples with relaxed vector fitting. It returns a `RationalFit` with three fields: `component`, a discrete rational `Component` with the same name, sample rate, and unit; `rms_error`, the RMS of `|fit - sample|`; and `max_rel_error`, the largest `|fit - sample| / |sample|` on the samples. `order` must be a positive integer no larger than the number of samples. The FRD needs at least two samples. The fit runs eight pole-relocation iterations by default.

## Example

```python
import numpy as np
from loopkit import LOOP
from loopkit.components import FRDComponent, PIControllerComponent

sps = 80e6
f_meas = np.array([1.0e3, 1.0e4, 1.0e5, 1.0e6])
h_meas = np.array([1.0, 0.8 - 0.2j, 0.3 - 0.4j, 0.05 - 0.1j])

plant = FRDComponent(
    "Plant",
    sps=sps,
    f=f_meas,
    response=h_meas,
    interp="log",
    extrapolate="power",
)
ctrl = PIControllerComponent(
    "Controller", sps=sps, Kp=2.0, Ki=0.3, gain_scale="linear"
)
loop = LOOP(sps, [plant, ctrl])

f = np.geomspace(3.0e2, 3.0e6, 25)
g = loop.Gf(f=f)
h = loop.Hf(f=f)
e = loop.Ef(f=f)
print(g.shape, h.shape, e.shape)
```

`g`, `h`, and `e` are complex arrays of length 25. The grid includes frequencies between the samples and outside `[1e3, 1e6]` Hz. With `extrapolate=None`, a frequency outside the measured band raises `ValueError`.

## Key files

- `loopkit/components/frd.py`
- `tests/test_frd.py`
