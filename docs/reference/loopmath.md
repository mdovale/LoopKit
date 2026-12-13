# Loop math

Functions that turn a complex response into a margin, a delay, an extrapolated tail, or a log2 gain. Import them from `loopkit.loopmath`.

```python
import loopkit.loopmath as lm
```

## Goal

Support the loop objects without making the caller reimplement unity-gain search, backward difference, or the log2 gain conversion.

## Scope

In: the public functions in `loopkit/loopmath.py`. `_LoopWithGf` and `_get_margin_ndarray` are not a separate API. The ndarray behavior is the `get_margin` overload below.

Out: plotting those numbers. That is `LOOP.bode_plot` and `plot_sweep_result`.

## Behavior and conventions

### get_margin

`get_margin` is a `functools.singledispatch` on the first argument.

A list `[magnitude, phase]` uses the base function:

```python
get_margin([mag, phase], f, *, dB=False, deg=True) -> (ugf, margin)
```

`f` is in hertz. NaNs in the magnitude are dropped, and the phase and frequency arrays drop the same indexes. The unity-gain index is the sample nearest 1, or nearest 0 dB when `dB=True`. The margin is `phase + 180` or `phase + π`. Phase is not unwrapped and not interpolated. This overload does not accept `unwrap_phase` or `interpolate`. Passing them raises `TypeError`. The list must have length 2.

A complex `numpy.ndarray` uses the other overload:

```python
get_margin(tf, f, *, deg=True, unwrap_phase=True, interpolate=True) -> (ugf, margin)
```

`tf` and `f` must have the same length. If the magnitude never goes both above and below 1, and it is not entirely close to 1, both return values are `nan`. Otherwise the unity-gain frequency is the first logarithmic crossing of magnitude 1, refined with `brentq` when `interpolate=True` and at least two valid samples exist. A failed bracket falls back to the nearest sample. `unwrap_phase=True` unwraps before the margin is read.

The margin is `phase + 180` when `deg=True` and `phase + π` when `deg=False`. The value that is returned is then `(margin + 180) % 360 - 180` in both cases. With `deg=True` that is a wrap into `[-180, 180)`. With `deg=False` the same degree expression is still applied to the radian number.

### Crossover, phase, delay

`loop_crossover(loop1, loop2, frfr)` returns the first frequency in `frfr` where `|loop1.Gf| - |loop2.Gf|` changes sign. Both objects must accept `Gf(f=...)`. An empty grid, or no sign change, returns `nan`. Exact zeros in the difference are treated as positive so they are not themselves a crossing.

`wrap_phase(phase, deg=False)` wraps radians into `[-π, π)` or degrees into `[-180, 180)`. A scalar in comes back as a Python float. An array comes back as an array.

`tf_group_delay(f, tf)` returns group delay in seconds, `−d(unwrap(angle)) / d(2πf)`, using `numpy.gradient` on the finite samples. `f` and `tf` must have the same length. NaNs in `tf` stay NaN in the output and are omitted from the derivative. A warning is logged when NaNs are present (`nan_checker`).

`polynomial_conversion_s_to_z(s_coeffs, sps)` maps a polynomial, highest power of `s` first, through the backward difference `s = sps (1 - z**(-1))`. `s_coeffs` must be 1-D. `sps` must be positive. The return is the `z` polynomial, highest power first, same length as the input.

### Power-law tails

`tf_power_solver(f, tf, fnew, power)` requires a scalar `f` in hertz and a complex `tf` at that frequency. It returns `a * (1j * 2π fnew)**power` with `a` chosen so the magnitude matches at `f`. A non-scalar `f` raises `ValueError`.

`tf_power_fitting(f, tf, fnew, power)` fits that same magnitude law to several samples with `scipy.optimize.curve_fit`, then evaluates the complex law on `fnew`.

`tf_power_extrapolate(f, tf, f_trans, power, *, side="left", size=2, solver=True)` builds the law on the whole grid, then restores the original `tf` on the side that should not be extrapolated. `side="left"` keeps the original samples above `f_trans` and replaces the samples at and below it. `side="right"` does the opposite. `solver=True` uses the nearest sample. `solver=False` fits the first `size` samples at and above `f_trans` (`size` must be ≥ 1). Length mismatch, a bad `side`, or `size < 1` raises `ValueError`.

`add_transfer_function(f, tf1, tf2, *, extrapolate=False, f_trans=0.1, power=-2, size=2, solver=True)` and `mul_transfer_function(...)` add or multiply two callables. Each callable is invoked as `tf(f)`. The optional tail uses `tf_power_extrapolate` with `side="left"`. `Component.__add__` and `Component.__mul__` store these as the new `TF`.

### Gains

`gain_for_crossover_frequency(Kp_log2, sps, f_cross, *, kind="I")` returns a log2 exponent (or a pair of them) so a discrete I, II, or D term matches the proportional gain `2**Kp_log2` at `f_cross` hertz.

- `kind="I"`: `Ki = Kp * 2 sin(π f_cross / sps)`, returned as `log2(Ki)`. `f_cross` is one frequency.
- `kind="D"`: the magnitude model is `|(1 - exp(-jω)) / (1 + exp(-jω))|` with `ω = 2π f_cross / sps`, floored at `1e-12`. The return is `log2(Kp / that)`.
- `kind="II"`: `f_cross` must be a pair `(f_I, f_II)`. The return is `(log2(Ki), log2(Kii))` with `Ki = Kp * 2 sin(π f_I / sps)` and `Kii` set so `|II|` equals `|P + I|` at `f_II`. A single frequency raises `ValueError`.

`kind` must be `"I"`, `"II"`, or `"D"`. `sps` must be positive.

`Klf_from_cutoff(f_c, sps, *, n=1)` returns the log2 exponent `Klf` for an `n`-stage one-pole IIR so the cascade is −3 dB at `f_c`. `alpha = 2**(-Klf)` is solved with a bisection on `(1e-6, 1-1e-6)`. `f_c` and `sps` must be positive. `n` must be ≥ 1. Failure to converge raises `RuntimeError`. Pass the return value as `LPFComponent(..., Klf=...)`.

`log2_gain_to_db(log2_gain)` is `20 log10(2**log2_gain)`. `db_to_log2_gain(db_gain)` is `log2(10**(db_gain/20))`. `linear_to_log2_gain(linear_gain)` is `log2(linear_gain)` and raises `ValueError` if `linear_gain <= 0`.

## Example

```python
import numpy as np
import loopkit.loopmath as lm
from loopkit.component import Component
from loopkit.loop import LOOP

sps = 10_000.0
plant = Component("Plant", sps, tf="1/(s + 1)", domain="s")
gain = Component("Gain", sps, nume=[4.0], deno=[1.0])
loop = LOOP(sps, [plant, gain])
f = np.logspace(-2, 3, 2000)
ugf, margin = lm.get_margin(loop.Gf(f=f), f, deg=True, unwrap_phase=True, interpolate=True)
print(ugf, margin)

print(lm.db_to_log2_gain(20.0))
print(lm.gain_for_crossover_frequency(lm.db_to_log2_gain(15.0), 80e6, 1e5, kind="I"))
print(lm.Klf_from_cutoff(1e6, 80e6, n=1))
print(lm.wrap_phase(190.0, deg=True))
```

`ugf` is in hertz and `margin` is in degrees. `db_to_log2_gain(20)` is about `3.3219`. `wrap_phase(190, deg=True)` is `-170`.

## Key files

- `loopkit/loopmath.py`
- `tests/test_loopmath.py`
