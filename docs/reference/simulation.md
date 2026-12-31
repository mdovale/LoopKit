# Simulation

Parameter sweeps, a crossover optimizer, and a delay fit. The sweep copies the loop, so the object you pass is not modified.

```python
from loopkit.simulation import (
    fit_delay,
    loop_crossover_optimizer,
    old_parameter_sweep_1d,
    parameter_sweep_1d,
    parameter_sweep_nd,
    tqdm_joblib,
)
```

## Goal

Evaluate unity-gain frequency and phase margin on a grid of loop properties, or nudge a delay and a crossover into measured numbers.

## Scope

In: the public functions in `loopkit/simulation.py`.

Out: `_calculate_point`. The sweep calls it. Drawing the grid is [plotting.md](plotting.md), and `plot_sweep_result` wants the dict from `parameter_sweep_nd`, not the slimmer dict from `parameter_sweep_1d`.

## Behavior and conventions

### parameter_sweep_nd

```python
parameter_sweep_nd(
    loop, param_grid, frequencies,
    deg=True, unwrap_phase=False, interpolate=False, n_jobs=-1,
)
```

`param_grid` maps a property name to a sequence of values. Each name must already exist on `loop` (`register_component_properties()` is what creates `Gain_gain` and similar). An empty grid, an unknown name, an empty or non-positive frequency array, or `n_jobs=0` raises `ValueError`.

Each point deep-copies the loop, assigns the properties, and calls `get_margin` on `Gf`. `unwrap_phase` and `interpolate` default to `False` here, which is not the default of the ndarray `get_margin`. `n_jobs=-1` uses every core. `n_jobs=1` stays in-process. A tqdm bar counts finished batches through `tqdm_joblib`.

The return dict has:

- `parameter_names`: tuple of names, in `param_grid` order
- `parameter_grid`: each name mapped to its meshgrid (`indexing="ij"`)
- `frequencies`: copy of the frequency array, hertz
- `metrics["ugf"]`, `metrics["phase_margin"]`: arrays shaped like the mesh. Margin units follow `deg`
- `open_loop["magnitude"]`, `open_loop["phase"]`: those shapes plus a trailing frequency axis. Magnitude is linear. Phase is degrees when `deg=True`, otherwise radians

### parameter_sweep_1d

```python
parameter_sweep_1d(
    loop, prop_name, values, frequencies,
    deg=True, unwrap_phase=False, interpolate=False,
)
```

One property, run with `n_jobs=1`. An empty name, a missing property, or empty `values` raises `ValueError`. The return uses `parameter_name` and `parameter_values` instead of `parameter_names` and `parameter_grid`. Metrics and `open_loop` are the 1-D slice. This dict does not satisfy `plot_sweep_result`.

### old_parameter_sweep_1d

```python
old_parameter_sweep_1d(loop, frfr, noise, comp, sweep, space, tf_from, tf_to, isTF=True)
```

Deprecated and scheduled for removal. Calling it warns `DeprecationWarning` and tells you to use `parameter_sweep_1d`. It mutates a deep copy, sweeps `component.properties[sweep]`, and returns `(ugf, margin, rms, asd)` with `asd` shaped `(len(frfr), len(space))`. Missing component or property names raise `ValueError`. See [Deprecations](../deprecations.md).

### loop_crossover_optimizer

```python
loop_crossover_optimizer(
    loop1, loop2, frfr, desired_f_cross, meta,
    method="Nelder-Mead", options=None,
)
```

Minimizes `(loop_crossover(loop1, loop2, frfr) - desired_f_cross)**2`. `meta` maps a property of `loop1` to `(min, max, initial, is_int)`. `is_int` true casts the trial value with `int` before `setattr`. `desired_f_cross` must be positive. An empty `meta`, a spec that is not length 4, or an unknown property raises `ValueError`. `options` defaults to `{"maxiter": 1000}`. The return is `(OptimizeResult, loop_copy)`. The copy holds the last accepted parameters. The original loops are not modified. Progress is written to the module logger.

### fit_delay

```python
fit_delay(obj, measurement_frfr, measurement_phase, units="rad") -> float
```

`obj` is a `Component` (uses `TF`) or a `LOOP` (uses `Gf`). Anything else raises `NotImplementedError`. `units` is `"rad"` or `"deg"`. The two measurement arrays must be non-empty and the same length. The cost is the mean squared error between the unwrapped model phase and the unwrapped measurement, in radians, after multiplying by `DSPDelayComponent("_", sps=obj.sps, n_reg=delay)`. That constructor truncates `n_reg` with `int`, so the cost is a staircase. `scipy.optimize.minimize_scalar` searches `(0, 1000)` with `method="bounded"`. The return is the float `result.x`, not a rounded int.

### tqdm_joblib

`tqdm_joblib(tqdm_object)` is a context manager that points joblib's batch callback at that bar and closes the bar on the way out. `parameter_sweep_nd` already uses it.

## Example

```python
import numpy as np
from loopkit.component import Component
from loopkit.components import MultiplierComponent
from loopkit.dimension import Dimension
from loopkit.loop import LOOP
from loopkit.simulation import parameter_sweep_1d, parameter_sweep_nd

sps = 10_000.0
plant = Component("Plant", sps, tf="1/(s + 1)", domain="s")
gain = MultiplierComponent("Gain", sps, 1.0, Dimension(dimensionless=True))
loop = LOOP(sps, [plant, gain], name="Sweep")
loop.register_component_properties()

f = np.logspace(-1, 3, 400)
grid = parameter_sweep_nd(
    loop, {"Gain_gain": [0.5, 1.0, 2.0, 4.0]}, f, n_jobs=1,
)
one = parameter_sweep_1d(loop, "Gain_gain", [0.5, 1.0, 2.0, 4.0], f)
print(grid["metrics"]["ugf"].shape, one["metrics"]["phase_margin"].shape)
print(loop.Gain_gain)  # template is unchanged
```

`grid["metrics"]["ugf"]` has shape `(4,)`. `one["metrics"]["phase_margin"]` has the same shape. `loop.Gain_gain` is still `1.0`.

## Key files

- `loopkit/simulation.py`
- `tests/test_loop.py`
