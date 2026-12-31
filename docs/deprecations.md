# Deprecations

LoopKit 1.1 warned about behaviors that 2.0 changed. Each warning was a `DeprecationWarning`. Those 2.0 changes, with before-and-after snippets, are in the [migration guide](migration.md).

## Controller `gain_scale`

Done in 2.0. `PIControllerComponent`, `DoubleIntegratorComponent`, and `PIIControllerComponent` treat omitted `gain_scale` as `"linear"`. Direct gain values are the default, and omitting `gain_scale` raises no warning.

Pass `gain_scale="log2"` to keep the 1.x interpretation, where a gain `g` means a linear gain of `2**g`.

```python
from loopkit.components import PIControllerComponent

# 2.0 default: Kp and Ki are linear gains
linear = PIControllerComponent("PI", sps, Kp=8, Ki=2)

# 1.x interpretation: Kp and Ki are log2 exponents
pi = PIControllerComponent("PI", sps, Kp=3, Ki=1, gain_scale="log2")
```

## Noise start node `"PD"`

Removed in LoopKit 2.0. `LOOP.noise_propagation_asd` and `LOOP.noise_propagation_t` start at the first component when `_from` is omitted. That call raises no warning. Pass `_from="PD"` to start at a node named `"PD"` when that node exists.

```python
propagated, unit, bode, rms = loop.noise_propagation_asd(f, asd)

propagated, unit, bode, rms = loop.noise_propagation_asd(
    f, asd, _from="PD"
)
```

## `NPROLaserLock.noise_propagation_asd` path arguments

Removed in LoopKit 2.0. `_from` and `_to` select the propagation path. Omitting both arguments still returns the combined closed-loop sensitivity `1/(1+G)`. A path whose nodes sit on the PZT loop or the temperature loop matches `LOOP.noise_propagation_asd` on that loop. Nodes that exist on both loops follow the PZT loop.

```python
asd_prop, unit, bode, rms = npro.noise_propagation_asd(f, asd)

asd_prop, unit, bode, rms = npro.noise_propagation_asd(
    f, asd, _from="Fpll", _to="pztFcond"
)
```

## `old_parameter_sweep_1d`

Removed in LoopKit 2.0. Accessing `old_parameter_sweep_1d` raises `AttributeError`.

Replacement: `parameter_sweep_1d`. That function takes a loop property name, a sequence of values, and a frequency array, and it does not modify the loop you pass in.

```python
from loopkit.simulation import parameter_sweep_1d

result = parameter_sweep_1d(loop, "Gain_gain", [0.5, 1.0, 2.0], f)
```
