# Noise budget

`NoiseBudget` propagates several independent amplitude spectral densities through one `LOOP` and adds the contributions in quadrature at a chosen node.

```python
from loopkit.budget import NoiseBudget, NoiseSource
```

The same names are available from `loopkit`.

## Goal

Keep each source on its own injection node, carry units through the path, and report the per-source ASD, the total, a log-log plot, an RMS table, and percentile uncertainty bands at one observation node.

## Scope

In: `NoiseSource`, `NoiseBudget`, `RmsContribution`, `RmsTable`, `AsdPercentiles`, and `UncertaintyBands` in `loopkit/budget.py`.

Out: resampling onto a second frequency grid. That stays on later work. Each source already stores an optional `sps` so a later change can resample without changing the constructor. Arithmetic rounding noise is a white `NoiseSource`; coefficient quantization of SOS taps stays on the filters page. `NPROLaserLock.noise_propagation_asd` evaluates its combined sensitivity and its inner-loop paths through `NoiseBudget`. See [laser locks](laser-locks.md).

## Behavior and conventions

```python
NoiseSource(name, f, asd, inject, unit=None, sps=None)
```

`name` and `inject` must be non-empty strings. `f` must be a 1-D finite grid and strictly increasing. `asd` must have the same shape as `f`, be finite, and be non-negative. A failure raises `ValueError`. The constructor copies both arrays.

`unit` may be a `Dimension`, a string, or `None`. `None` and `""` are dimensionless. A string follows `Dimension.unit_string()`: `Hz`, `Hz/V`, `cycle*Hz/s`. The ASD unit excludes the `1/sqrt(Hz)` factor, matching `LOOP.noise_propagation_asd`. LoopKit ASDs are one-sided. `sps` is optional. When set it must be positive and is stored for later resampling.

```python
NoiseSource.from_quantization(name, f, inject, sps, word_length, fractional_bits, unit=None)
```

`from_quantization` builds a white source for one arithmetic rounding point. The LSB is `q = 2**(-fractional_bits)`. The rounding error is uniform on `[-q/2, q/2]`, so the variance is `q**2/12`. The one-sided ASD on every bin of `f` is

```text
sqrt(2 * (q**2 / 12) / sps)
```

`sps` is stored on the source. `inject` is the loop node where the rounding noise enters, with the same path convention as any other source. The source is added with `budget.add` and propagates through `contributions()`, `total_asd()`, `plot()`, and `rms_table()`.

```python
NoiseBudget(loop, f, observe, output="closed")
budget.add(source)
contrib = budget.contributions()
total = budget.total_asd()
```

`loop` must expose `components_dict`. `observe` is a component name, or `None`. `output` is `"closed"` or `"open"`. An unknown observation node or any other `output` raises `ValueError`. If the loop responses are unset, the constructor calls `update()`.

`add(source)` requires a `NoiseSource` whose `inject` node exists on the loop, whose frequency grid matches the budget grid, and whose name is not already present. Any of those failures raises `ValueError`.

The path from `inject` to `observe` is the same segment `LOOP.noise_propagation_asd` uses: start at the injection node and stop before the observation node. Each component on that path is evaluated with its own `TF(f)`, which uses that component's sample rate. A `RateTransition` on a `MultiRateLaserLock` is another factor in the product. `G`, `H`, and `E` are the same product over the whole chain. `output="closed"` multiplies by `E`, except when the two nodes are the same, which uses `H`. `output="open"` uses the open path only. `observe=None` leaves the stop node unset, so a closed budget applies `E`.

`contributions()` returns a dict of source name to the ASD at the observation point. The observation unit is the product of the component units on the path, times the source unit. If two sources land on different units, `contributions()` and `total_asd()` raise `ValueError`. `budget.unit` is that common unit. `contribution_units()` returns the unit of each source.

`total_asd()` is the quadrature sum

```text
sqrt(sum_i contrib_i**2)
```

on the budget grid. One source returns that source's contribution. An empty budget raises `ValueError`.

A single closed-loop source matches `LOOP.noise_propagation_asd` for the same `_from` and `_to`. On `MultiRateLaserLock`, each contribution matches the magnitude of that lock's multi-rate path from the injection node to the observation node.

```python
ax = budget.plot()
table = budget.rms_table(pass_band=None)
```

`plot()` draws each contribution ASD and the quadrature total on log-log axes and returns the `Axes`. Lines are labelled with the source names and `total`. The y-axis label is the observation unit with a `/sqrt(Hz)` suffix, or `1/sqrt(Hz)` when that unit is dimensionless. `ax=` draws on an existing axes. `bands=` shades the lower-to-upper interval of an `UncertaintyBands` under each line. An empty budget raises `ValueError`.

`rms_table(pass_band=None)` integrates each contribution and the total with `integral_rms` from `loopkit.dsp`. `pass_band` is `(f_min, f_max)` in hertz and is forwarded to that helper. The return is an `RmsTable`. `table.rows` is a tuple of `RmsContribution` records with `name`, `rms`, and `share`. `str(table)` is a text table of those rows plus the total. The share of source `i` is `rms_i**2 / total_rms**2`. Independent sources add in quadrature, so the shares of RMS power sum to one when the total RMS is positive. A zero total gives every source a share of zero. An empty budget raises `ValueError`. A bad `pass_band` raises from `integral_rms`.

```python
bands = budget.bands_from_responses(component, responses, f=None, percentiles=(16, 50, 84))
bands = budget.bands_from_sweep(prop_name, values, percentiles=(16, 50, 84))
```

Both calls return an `UncertaintyBands`. `bands.contributions[name]` and `bands.total` are `AsdPercentiles` records with `lower`, `median`, and `upper` arrays on the budget grid. `percentiles` is `(low, median, high)` in percent and must satisfy `0 <= low < median < high <= 100`. The default is `(16, 50, 84)`. At each frequency the three values are those percentiles of the ensemble. The total band is the percentile of the ensemble of quadrature totals, not the quadrature of the per-source bands. The loop stored on the budget is not modified.

`bands_from_responses` replaces one `FRDComponent` with each array in `responses`. `f` is the sample grid of those arrays. `None` uses the sample frequencies already stored on that block. Each response must match that grid. The block keeps its interpolation, extrapolation, power, unit, and sample rate. A component that is not an `FRDComponent`, fewer than two responses, or an unknown name raises `ValueError`.

`bands_from_sweep` calls `parameter_sweep_1d` on the budget loop, then rebuilds the budget at each swept value. `prop_name` must already exist on the loop; `register_component_properties()` creates names such as `Gain_gain`. The sweep uses the positive frequencies of the budget grid. Fewer than two values, an unknown property, or a grid with no positive frequency raises `ValueError`. See [simulation](simulation.md).

A spread centred on the stored response or the stored parameter brackets the nominal contribution and the nominal total. Shrinking that spread narrows the bands.

## Example

```python
import numpy as np
from loopkit.budget import NoiseBudget, NoiseSource
from loopkit.component import Component
from loopkit.loop import LOOP

sps = 1_000.0
plant = Component("Plant", sps, nume=[1.0], deno=[1.0])
sensor = Component("PD", sps, nume=[2.0], deno=[1.0])
loop = LOOP(sps, [plant, sensor], name="Demo")

f = np.logspace(-1, 1, 16)
asd_laser = np.full(f.shape, 1e-3)
asd_sensor = np.full(f.shape, 2e-3)

budget = NoiseBudget(loop, f=f, observe="PD", output="closed")
budget.add(NoiseSource("laser frequency", f, asd_laser, inject="Plant", unit="Hz"))
budget.add(NoiseSource("sensor noise", f, asd_sensor, inject="PD", unit="Hz"))
budget.add(
    NoiseSource.from_quantization(
        "PD rounding",
        f,
        inject="PD",
        sps=sps,
        word_length=16,
        fractional_bits=15,
        unit="Hz",
    )
)
contrib = budget.contributions()
total = budget.total_asd()
print(contrib["laser frequency"].shape, total.shape, budget.unit.unit_string())
ax = budget.plot()
print(budget.rms_table())
print(budget.rms_table(pass_band=(0.5, 5.0)).rows)
```

`contrib` holds one array per source, each of length 16. `total` is the quadrature sum of those arrays. The printed unit is `Hz`. The rounding source is white, with one-sided ASD `sqrt(2 * (q**2/12) / sps)` and `q = 2**(-15)`. `plot()` opens a log-log figure with four lines. The printed table lists each source RMS, its share of the total RMS power, and the total. The shares of those three sources sum to one. The banded call returns the same three records integrated from 0.5 Hz to 5 Hz. Close the figure with `ax.figure.clf()` if you are not showing it.

```python
import numpy as np
from loopkit.budget import NoiseBudget, NoiseSource
from loopkit.components import FRDComponent, MultiplierComponent
from loopkit.dimension import Dimension
from loopkit.loop import LOOP

sps = 1_000.0
f = np.logspace(-1, 1, 16)
plant = FRDComponent("Plant", sps, f=f, response=np.ones(f.shape, dtype=complex))
gain = MultiplierComponent("Gain", sps, 1.0, Dimension(dimensionless=True))
sensor = FRDComponent("PD", sps, f=f, response=np.full(f.shape, 2.0 + 0.0j))
loop = LOOP(sps, [plant, gain, sensor], name="BandDemo")
loop.register_component_properties()

budget = NoiseBudget(loop, f=f, observe="PD", output="closed")
budget.add(NoiseSource("laser frequency", f, np.full(f.shape, 1e-3), inject="Plant", unit="Hz"))
budget.add(NoiseSource("sensor noise", f, np.full(f.shape, 2e-3), inject="PD", unit="Hz"))

responses = [scale * plant.response for scale in np.linspace(0.8, 1.2, 9)]
response_bands = budget.bands_from_responses("Plant", responses)
sweep_bands = budget.bands_from_sweep("Gain_gain", np.linspace(0.8, 1.2, 9))
print(response_bands.total.lower.shape, sweep_bands.n_samples)
ax = budget.plot(bands=response_bands)
```

`response_bands.total.lower` has length 16. `sweep_bands.n_samples` is 9. `plot(bands=response_bands)` shades the 16-84 interval under each contribution and under the total. Close the figure with `ax.figure.clf()` if you are not showing it.

## Key files

- `loopkit/budget.py`
- `loopkit/simulation.py`
- `loopkit/loops/laserlock.py`
- `loopkit/loops/nprolaserlock.py`
- `tests/test_budget.py`
- `tests/test_npro.py`
