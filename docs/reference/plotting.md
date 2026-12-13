# Plotting

`plot_sweep_result` draws one metric from a `parameter_sweep_nd` result. `default_rc` is the Matplotlib style used inside `Component.bode_plot` and `LOOP` plot methods. Those methods apply it with `rc_context` and do not change your global rc.

```python
from loopkit.plots import default_rc, plot_sweep_result
```

## Goal

Show a 1-D or 2-D sweep without rebuilding the mesh by hand.

## Scope

In: `plot_sweep_result` and `default_rc` in `loopkit/plots.py`.

Out: Bode, Nyquist, and magnitude plots. Those are methods on `LOOP` and `Component`. See [loop.md](loop.md) and [component.md](component.md).

## Behavior and conventions

```python
plot_sweep_result(
    result, metric, *,
    logx=True, logy=False, ax=None, cmap="RdYlGn", levels=20,
    show_colorbar=True, title=None, interpolation=False,
) -> Axes
```

`result` must be a dict with `parameter_names` (length 1 or 2), `parameter_grid`, and `metrics`. That is the dict from `parameter_sweep_nd`. The 1-D helper's dict is missing those keys and raises `ValueError`. `metric` must be a non-empty string and a key of `result["metrics"]` (`"ugf"` or `"phase_margin"` from a sweep). `levels` must be a positive int.

A 1-D grid is a line with circle markers. `logx=True` sets the x axis to log. The y axis label is the metric name with underscores turned into spaces.

A 2-D grid calls `contourf`, except `metric="phase_margin"` with `interpolation=False` (the default), which uses `pcolormesh` and six bins:

| Phase margin | Label on the legend |
|--------------|---------------------|
| below 0° | Unstable |
| 0° to 30° | Marginally stable |
| 30° to 60° | Well damped |
| 60° to 76° | Optimally damped |
| 76° to 90° | Overdamped |
| above 90° | Very sluggish |

`interpolation=True` on `phase_margin` uses a continuous color scale from 0° to 90°, extended outside that range. Other metrics use `cmap` and `levels`. `logy` applies only in 2-D. `title=None` becomes `"{Metric} vs {parameters}"`.

`default_rc` is a read-only mapping: figure dpi 150, font size 8, grid on, gold dashed grid, and a fixed color cycle. Assigning into it raises `TypeError`.

## Example

```python
import numpy as np
from loopkit.component import Component
from loopkit.components import MultiplierComponent
from loopkit.dimension import Dimension
from loopkit.loop import LOOP
from loopkit.plots import plot_sweep_result
from loopkit.simulation import parameter_sweep_nd

sps = 10_000.0
plant = Component("Plant", sps, tf="1/(s + 1)", domain="s")
gain = MultiplierComponent("Gain", sps, 1.0, Dimension(dimensionless=True))
loop = LOOP(sps, [plant, gain])
loop.register_component_properties()

result = parameter_sweep_nd(
    loop,
    {"Gain_gain": np.array([0.5, 1.0, 2.0, 4.0])},
    np.logspace(-1, 3, 300),
    n_jobs=1,
)
ax = plot_sweep_result(result, "phase_margin", logx=True)
print(ax.get_ylabel(), ax.get_title())
```

The y label is `Phase Margin`. The title names the metric and `Gain_gain`. The call opens a Matplotlib figure. Close it with `ax.figure.clf()` if you are not showing it.

## Key files

- `loopkit/plots.py`
- `loopkit/simulation.py`
