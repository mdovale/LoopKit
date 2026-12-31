# Loop

`LOOP` multiplies its components into an open-loop gain and forms the unity-feedback responses `H` and `E`.

```python
from loopkit.loop import LOOP
```

## Goal

Own an ordered set of components, evaluate `G`, `H`, and `E` on a frequency grid, and plot or propagate noise through a segment of that chain.

## Scope

In: `LOOP` in `loopkit/loop.py`.

Out: `PLL`, `LaserLock`, and the other subclasses. They add a fixed component list and then call this class. See [pll.md](pll.md) and [laser-locks.md](laser-locks.md).

## Behavior and conventions

```python
LOOP(sps, component_list=None, name="Loop")
```

`sps` must be a positive number. `name` must be a non-empty string. Either failure raises `ValueError`. When `component_list` is given, each entry is added and `update()` runs. An empty loop leaves `Gc`, `Hc`, `Ec`, `Gf`, `Hf`, and `Ef` as `None`.

`update()` sets:

- `Gc`, the product of the components in insertion order (a `Component`)
- `Hc`, the python-control negative feedback of `Gc.TE` with 1, so `G / (1 + G)`
- `Ec`, `control.feedback(1, Gc.TE)`, so `1 / (1 + G)`
- `Gf`, `Hf`, `Ef`, callables of frequency in hertz

`Gf(f)` is the product of each component's `TF(f)`. `Hf(f)` is `G/(1+G)`. `Ef(f)` is `1/(1+G)`. Those callables go through `tf_series`, so a component whose `TF` was replaced (extrapolation, a rate transition) is what the product uses. `Gc.TE` is the product of the polynomials and can disagree with `Gf` when a component's callable is not its polynomial.

When a component has no rational transfer function, such as an [`FRDComponent`](frd.md), `Gc.TE` is `None`. `Hc` and `Ec` are then frequency-domain blocks driven by `Hf` and `Ef`. `noise_propagation_t` raises `ValueError` on that path. Frequency-domain products still run at the frequencies each component can evaluate.

`mag`, `mag_dB`, `phase`, `phase_deg`, and the unwrapped variants are the open-loop `Gf` response. Phase without the `_deg` suffix is in radians.

### Editing the chain

`add_component(newcomp, loop_update=False)` inserts `newcomp` under `newcomp.name` and sets `newcomp._loop`. An empty name raises `ValueError`. A duplicate name logs an error and returns without changing the dict. It does not raise.

`remove_component(name, loop_update=False)` deletes that name. A missing name raises `ValueError`.

`replace_component(name, newcomp, loop_update=False)` overwrites an existing entry. A missing name raises `ValueError`. The new component keeps its own name as the object attribute; the dict key stays `name`.

`update_component(component, prop_name, newvalue, loop_update=False)` calls the setter stored in `component.properties[prop_name]`. A missing component or a missing property raises `ValueError`. Base `Component` objects do not define `properties`. The concrete blocks in `loopkit.components` do.

`loop_update=True` calls `update()` after the edit. `register_callback(fn, *args, **kwargs)` appends a callback. `notify_callbacks()` runs them. A component `update()` notifies the loop it belongs to.

`register_component_properties()` walks every component that has a `properties` dict and installs `{component}_{property}` on the **class**, with a getter and setter that forward to that component. `PLL` and the laser-lock constructors call this. The names are recorded on `property_list`.

### Frequency response of a segment

`tf_series(f, components=None, mode=None, extrapolate=False, f_trans=0.1, power=-2, size=2, solver=True)` multiplies the chosen components (all of them, in dict order, when `components` is `None`). `mode=None` returns that product. `mode="H"` returns `G/(1+G)`. `mode="E"` returns `1/(1+G)`. Any other mode raises `ValueError`. `extrapolate=True` then applies `tf_power_extrapolate` below `f_trans`.

`collect_components(_from, _to)` returns `(components, path_string)`. `_to` is excluded. The walk wraps around the dict order. A name that is not in the loop raises `ValueError`. `_to=None` returns `([], "")`.

`point_to_point_component(_from, _to, closed=False, view=False)` returns the product of that path as a `Component`. `closed=True` appends `Ec`, except when `_from == _to`, in which case the result is a copy of `Hc`. `view=True` prints the path.

`point_to_point_tf(f, _from, _to=None, closed=False, view=False)` is the same product evaluated at `f`. `closed=True` multiplies by `Ef(f)`, except when `_from == _to`, which returns `Hf(f)`.

### Noise

`noise_propagation_asd(f, asd, unit=None, _from=None, _to=None, view=False, isTF=True)` multiplies `asd` by the magnitude of the closed path from `_from` up to but not including `_to`. `f` and `asd` are in hertz and in amplitude spectral density. `unit` defaults to dimensionless and is multiplied by the path component's unit. The return is `(asd_prop, unit_prop, bode, rms)`.

- `asd_prop` has the same length as `f`
- `bode` is `{"f", "mag", "phase"}` with `phase` in radians
- `rms` is `integral_rms(f, asd_prop, [0, inf])`

Omitting `_from` starts at the first component. Passing `_from="PD"` still starts at `"PD"` when that node exists. An empty loop raises `ValueError`. See [Deprecations](../deprecations.md). `isTF=True` is the path above. `isTF=False` unpacks `Component.bode` as three values, which that method does not return. Leave `isTF` at its default.

`noise_propagation_t(tau, noise, unit=None, _from=None, _to=None, view=False)` runs `control.forced_response` on the closed path's `TE`. `tau` is time in seconds. The return is `(noise_prop, unit_prop)`. Omitting `_from` starts at the first component.

Several independent sources on the same loop are collected by `NoiseBudget`. See [budget.md](budget.md).

### Plots

`magnitude_plot(frfr, which="G", dB=False, ...)` returns the `Axes`. `which` is `"G"`, `"H"`, `"E"`, a sequence of those, or `"all"`. An unknown letter raises `ValueError`. The docstring mentions a figure in the return; the method returns the axes only.

`bode_plot(frfr, which="all", dB=False, ...)` returns `(ax_mag, ax_phase)`. Phase is always in degrees (`np.angle(..., deg=True)`). Magnitude is `loglog` unless `dB=True`.

`nyquist_plot(frfr, which="all", critical_point=False, unity_gain_circle=False, sensitivity_keepout=None, arrow_scale=1.0, arrow_frequency=None, logx=False, logy=False, label="", ...)` plots real and imaginary parts and returns the `Axes`. `sensitivity_keepout` must be positive; otherwise `ValueError`. A positive value draws a disk of radius `1/sensitivity_keepout` centered at −1. `logx` and `logy` use `symlog` with `linthresh=1e-2`. The direction arrow sits at `arrow_frequency` when that is set, otherwise at half the arc length. `label=False` skips the legend.

`block_diagram(dpi=150, filename=None, transfer_functions=True)` renders a TikZ picture through PyMuPDF and displays it with IPython. It returns `None`. A missing `PyMuPDF`, `pytikz`, or `IPython` raises `ImportError` with the install lines. An empty loop prints a message and returns `None`. `filename` writes the LaTeX source. This call needs a TeX install behind `pytikz` as well as the Python packages. The snippet below is the call, not a run from this documentation build.

```python
loop.block_diagram(dpi=150, transfer_functions=True)
```

## Example

```python
import numpy as np
from loopkit.component import Component
from loopkit.dimension import Dimension
from loopkit.loop import LOOP

sps = 1_000.0
plant = Component("Plant", sps, tf="1/(s + 1)", domain="s")
gain = Component("Gain", sps, nume=[2.0], deno=[1.0])
loop = LOOP(sps, [plant, gain], name="Demo")

f = np.logspace(-2, 2, 200)
g = loop.Gf(f=f)
h = loop.Hf(f=f)
segment = loop.point_to_point_tf(f, "Plant", "Gain", closed=False)
asd = np.full(f.shape, 1e-3)
propagated, unit, bode, rms = loop.noise_propagation_asd(
    f, asd, unit=Dimension(dimensionless=True), _from="Plant", _to="Gain"
)
print(g.shape, h.shape, segment.shape)
print(unit.unit_string(), rms)
```

`g`, `h`, and `segment` are complex arrays of length 200. `segment` is the plant alone, because the end name is excluded. `propagated` is that closed-path magnitude times `1e-3`. `rms` is a float.

## Key files

- `loopkit/loop.py`
- `tests/test_loop.py`
