# Deprecations

LoopKit 1.1 warns about behaviors that 2.0 will change. Each warning is a `DeprecationWarning`. The 1.0 result stays the same until 2.0. Pass the explicit form to silence the warning.

## Controller `gain_scale`

`PIControllerComponent`, `DoubleIntegratorComponent`, and `PIIControllerComponent` still treat omitted gains as log2 exponents (`linear = 2**exponent`). Omitting `gain_scale` raises:

```
Controller gains are interpreted as log2 exponents because gain_scale was omitted. Pass gain_scale='log2' to keep this behavior, or gain_scale='linear' to use direct gain values. LoopKit 2.0 will default gain_scale to 'linear'.
```

Replacement: pass `gain_scale="log2"` to keep the current interpretation, or `gain_scale="linear"` to pass direct gains. Explicit `gain_scale` raises no warning. LoopKit 2.0 will default `gain_scale` to `"linear"`.

```python
from loopkit.components import PIControllerComponent

# Current 1.0 result, with a warning:
# PIControllerComponent("PI", sps, Kp=3, Ki=1)

pi = PIControllerComponent("PI", sps, Kp=3, Ki=1, gain_scale="log2")
linear = PIControllerComponent("PI", sps, Kp=8, Ki=2, gain_scale="linear")
```

## Noise start node `"PD"`

`LOOP.noise_propagation_asd` and `LOOP.noise_propagation_t` still start at `"PD"` when `_from` is omitted. That call raises:

```
noise propagation start node defaults to 'PD' because _from was omitted. Pass _from explicitly. LoopKit 2.0 will start at the first component.
```

Replacement: pass `_from` with the component name you want. A loop that has no `"PD"` component still raises `ValueError` until `_from` names a real start node. LoopKit 2.0 will start at the first component when `_from` is omitted.

```python
propagated, unit, bode, rms = loop.noise_propagation_asd(
    f, asd, _from="PD"
)
```

## `NPROLaserLock.noise_propagation_asd` path arguments

`NPROLaserLock.noise_propagation_asd` still ignores `_from` and `_to`. Passing either argument raises:

```
NPROLaserLock.noise_propagation_asd currently ignores _from and _to. LoopKit 2.0 will honor these path arguments.
```

Replacement: omit `_from` and `_to` for the current closed-loop sensitivity result. LoopKit 2.0 will honor those path arguments.

```python
asd_prop, unit, bode, rms = npro.noise_propagation_asd(f, asd)
```

## `old_parameter_sweep_1d`

`old_parameter_sweep_1d` still runs and raises:

```
old_parameter_sweep_1d is deprecated and will be removed. Use parameter_sweep_1d.
```

Replacement: `parameter_sweep_1d`. That function takes a loop property name, a sequence of values, and a frequency array, and it does not modify the loop you pass in.

```python
from loopkit.simulation import parameter_sweep_1d

result = parameter_sweep_1d(loop, "Gain_gain", [0.5, 1.0, 2.0], f)
```
