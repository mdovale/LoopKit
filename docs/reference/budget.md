# Noise budget

`NoiseBudget` propagates several independent amplitude spectral densities through one `LOOP` and adds the contributions in quadrature at a chosen node.

```python
from loopkit.budget import NoiseBudget, NoiseSource
```

The same names are available from `loopkit`.

## Goal

Keep each source on its own injection node, carry units through the path, and report the per-source ASD and the total at one observation node.

## Scope

In: `NoiseSource` and `NoiseBudget` in `loopkit/budget.py`.

Out: plots, RMS tables, resampling onto a second frequency grid, and `NPROLaserLock`. Those stay on later work. Each source already stores an optional `sps` so a later multi-rate path can resample without changing the constructor.

## Behavior and conventions

```python
NoiseSource(name, f, asd, inject, unit=None, sps=None)
```

`name` and `inject` must be non-empty strings. `f` must be a 1-D finite grid and strictly increasing. `asd` must have the same shape as `f`, be finite, and be non-negative. A failure raises `ValueError`. The constructor copies both arrays.

`unit` may be a `Dimension`, a string, or `None`. `None` and `""` are dimensionless. A string follows `Dimension.unit_string()`: `Hz`, `Hz/V`, `cycle*Hz/s`. The ASD unit excludes the `1/sqrt(Hz)` factor, matching `LOOP.noise_propagation_asd`. `sps` is optional. When set it must be positive and is stored for later resampling.

```python
NoiseBudget(loop, f, observe, output="closed")
budget.add(source)
contrib = budget.contributions()
total = budget.total_asd()
```

`loop` must expose `components_dict`. `observe` is a component name, or `None`. `output` is `"closed"` or `"open"`. An unknown observation node or any other `output` raises `ValueError`. If the loop responses are unset, the constructor calls `update()`.

`add(source)` requires a `NoiseSource` whose `inject` node exists on the loop, whose frequency grid matches the budget grid, and whose name is not already present. Any of those failures raises `ValueError`.

The path from `inject` to `observe` is the same segment `LOOP.noise_propagation_asd` uses: start at the injection node and stop before the observation node. `output="closed"` multiplies by `E`, except when the two nodes are the same, which uses `H`. `output="open"` uses the open path only. `observe=None` leaves the stop node unset, so a closed budget applies `E`.

`contributions()` returns a dict of source name to the ASD at the observation point. The observation unit is the path unit times the source unit. If two sources land on different units, `contributions()` and `total_asd()` raise `ValueError`. `budget.unit` is that common unit. `contribution_units()` returns the unit of each source.

`total_asd()` is the quadrature sum

```text
sqrt(sum_i contrib_i**2)
```

on the budget grid. One source returns that source's contribution. An empty budget raises `ValueError`.

A single closed-loop source matches `LOOP.noise_propagation_asd` for the same `_from` and `_to`.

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
contrib = budget.contributions()
total = budget.total_asd()
print(contrib["laser frequency"].shape, total.shape, budget.unit.unit_string())
```

`contrib` holds one array per source, each of length 16. `total` is the quadrature sum of those arrays. The printed unit is `Hz`.

## Key files

- `loopkit/budget.py`
- `tests/test_budget.py`
