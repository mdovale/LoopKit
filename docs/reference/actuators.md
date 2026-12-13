# Actuators

Analog plants brought into the discrete loop, plus a lead-lag written with the same coefficient arrays.

```python
from loopkit.components import (
    ActuatorComponent,
    ImplicitAccumulatorComponent,
    LeadLagComponent,
)
from loopkit.dimension import Dimension
```

## Goal

Represent a one-pole actuator, a scaled integrator, and a lead or lag.

## Scope

In: `loopkit/components/actuators.py`.

Out: the op-amp catalog. `set_opamp_parameters` and `OpAmp_dict` are in [utilities.md](utilities.md). `NPROLaserLock` uses an op-amp entry only to pick a pole frequency for another `ActuatorComponent`.

## Behavior and conventions

### ActuatorComponent

```python
ActuatorComponent(name, sps, Ka_pzt, Fa_pzt, unit)
```

`Ka_pzt` and `Fa_pzt` must be positive. `unit` must be a `Dimension`. The analog prototype is

```
Ka_pzt / (s / (2π Fa_pzt) + 1)
```

with `Fa_pzt` in hertz and `Ka_pzt` in the units you passed (`Hz/V` in the NPRO plant). Coefficients are converted with `polynomial_conversion_s_to_z`, the backward difference `s = sps (1 - z**(-1))`, highest power first. Properties `Ka_pzt` and `Fa_pzt` read and write the same positive floats and rebuild the discrete coefficients.

### ImplicitAccumulatorComponent

```python
ImplicitAccumulatorComponent(name, sps)
```

The analog prototype is `2π / s`, discretized with the same backward difference. The unit is `rad/Hz`. There are no gain properties.

### LeadLagComponent

```python
LeadLagComponent(name, sps, K, fz, fp, unit=Dimension(dimensionless=True))
```

`K` is any finite float. `fz` and `fp` are in hertz and must be ≥ 0. The coefficient arrays stored on the component are the continuous polynomial

```
K * (s + 2π fz) / (s + 2π fp)
```

placed directly into the discrete numerator and denominator (highest power first, sample time `1/sps`). They are not passed through the bilinear transform and not through `polynomial_conversion_s_to_z`. `K`, `fz`, and `fp` read and write those parameters and rebuild the same arrays.

## Example

```python
import numpy as np
from loopkit.components import ActuatorComponent, ImplicitAccumulatorComponent, LeadLagComponent
from loopkit.dimension import Dimension

sps = 1e6
pzt = ActuatorComponent(
    "Fplant", sps, Ka_pzt=1e6, Fa_pzt=1e4, unit=Dimension(["Hz"], ["V"])
)
acc = ImplicitAccumulatorComponent("Fnu2phi", sps)
lag = LeadLagComponent("Lag", sps, K=1.0, fz=10.0, fp=100.0)

f = np.array([10.0, 1e4])
print(pzt.unit.unit_string(), pzt.TF(f=f).shape)
print(acc.TF(f=f).shape, lag.TF(f=f).shape)
```

`pzt.unit.unit_string()` is `Hz/V`. Each `TF` call returns a complex array of length 2.

## Key files

- `loopkit/components/actuators.py`
- `tests/test_component.py`
