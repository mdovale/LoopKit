# Controllers

Digital PI, double integrator, P+I+II, and the two Moku PID blocks. Gains that are documented as log2 exponents use `linear = 2**exponent`. The property that reads the gain returns the linear value. The setter still expects the exponent, except where `gain_scale="linear"`.

```python
from loopkit.components import (
    PIControllerComponent,
    DoubleIntegratorComponent,
    PIIControllerComponent,
    MokuPIDController,
    MokuPIDSymbolicController,
)
```

## Goal

Build the servo transfer functions used by `PLL`, `LaserLock`, and `NPROLaserLock`.

## Scope

In: the five classes in `loopkit/components/controllers.py`.

Out: `gain_for_crossover_frequency`, which chooses the log2 exponents. That function is in [loopmath.md](loopmath.md).

## Behavior and conventions

`sps` must be positive. Non-numeric gains raise `TypeError`. `gain_scale` other than `"log2"` or `"linear"` raises `ValueError`. Omitting `gain_scale` keeps the log2 interpretation and raises `DeprecationWarning`. See [Deprecations](../deprecations.md).

### PIControllerComponent

```python
PIControllerComponent(name, sps, Kp, Ki, gain_scale="log2")

Omitting `gain_scale` still uses `"log2"` and warns.
```

The transfer function is `Kp_lin + Ki_lin / (1 - z**(-1))`. The unit is `cycle/(s*rad)`.

With `gain_scale="log2"` (the default), the constructor and the setters interpret `Kp` and `Ki` as log2 exponents, and the properties return `2**exponent`. With `gain_scale="linear"`, both the arguments and the properties are the linear gains. Changing `gain_scale` does not convert the stored linear gains. `MultiRateLaserLock` uses `gain_scale="linear"`. `PLL` uses the default and passes integer bit shifts.

### DoubleIntegratorComponent

```python
DoubleIntegratorComponent(name, sps, Ki, Kii, extrapolate, gain_scale="log2")
```

`Ki` and `Kii` are log2 exponents unless `gain_scale="linear"`. Omitting `gain_scale` warns. The response is

```
Ki_lin / (1 - z**(-1))  +  Kii_lin / (1 - z**(-1))**2
```

`extrapolate` is `(enable, f_trans)`. `enable` must be a bool and `f_trans` must be positive. A bad tuple raises `TypeError` or `ValueError`. When `enable` is true, the double-integrator term uses `tf_power_extrapolate` below `f_trans` with `power=-2`. The property `extrapolate` returns that pair and has no setter. The unit is dimensionless. `Ki` and `Kii` properties return the linear gains.

### PIIControllerComponent

```python
PIIControllerComponent(name, sps, Kp, Ki, Kii, extrapolate=(False, 1e2), gain_scale="log2")
```

Log2 exponents for all three gains unless `gain_scale="linear"`. Omitting `gain_scale` warns. The response is the PI sum plus `Kii_lin / (1 - z**(-1))**2`, with the same extrapolation rule on the double-integrator term. The unit is `cycle/(s*rad)`. Properties return linear gains.

### MokuPIDController

```python
MokuPIDController(name, sps, Kp_dB, Fc_i=None, Fc_ii=None, Fc_d=None, f_trans=None)
```

`Kp_dB` is proportional gain in decibels. Corner frequencies are in hertz and must be positive when you pass them. `None` omits that term. The unit is `cycle/(s*rad)`.

The proportional term is `Kp = 10**(Kp_dB/20)`.

- `Fc_i` set and `Fc_ii` left as `None`: an integrator `Ki/(1-z**(-1))` is added, with `Ki` chosen by `gain_for_crossover_frequency(..., kind="I")` so that `|I| = |P|` at `Fc_i`. After construction, the `Ki` attribute is cleared by the following branch, so `Ki_dB` reads `None` even though the integrator is in `TF`.
- `Fc_i` and `Fc_ii` both set: I and II are added together. The log2 gains come from `kind="II"` at `(Fc_i, Fc_ii)`. If `f_trans` is set, the II callable is extrapolated below that frequency with power −2. `Ki_dB` and `Kii_dB` then return the linear gains converted with `log2_gain_to_db`.
- `Fc_d` set: a derivative block is added with numerator `[Kd, -Kd]` and denominator `[1, 0, 1]`. `Kd = 2**gain_for_crossover_frequency(..., kind="D")`. The D helper's magnitude model is `|(1 - exp(-jω))/(1 + exp(-jω))|` with `ω = 2π Fc_d / sps`. The stored polynomial is the coefficient pair above, not that bilinear ratio rewritten as `(z-1)/(z+1)`.

`Fc_ii` without `Fc_i` adds neither I nor II. Assigning `Ki_dB`, `Kii_dB`, or `Kd_dB` clears the matching corner frequency and then rebuilds from the corners, so the dB value is not what remains in the transfer function. Build the servo from `Kp_dB` and the corner frequencies.

### MokuPIDSymbolicController

```python
MokuPIDSymbolicController(name, sps, Kp_dB, Fc_i=None, Fc_ii=None, Fc_d=None, f_trans=None)
```

This builds one SymPy string and parses it as a `z`-domain transfer function:

```
Kp * (1 + Ki/(1 - z**-1) + Kii_term + Kd*(1 - z**-1)/(1 + z**-1))
```

`Kp` is `10**(Kp_dB/20)`. `Ki`, `Kii`, and `Kd` are computed with `gain_for_crossover_frequency` at `Kp_log2=0` (a unity proportional term), then the whole parenthesis is scaled by `Kp`. If `f_trans` is set, `Kii_term` is `Kii / ((1 - z**-1)**2 + delta)` with `delta = (2π f_trans / sps)**2`. Otherwise `Kii_term` is `Kii / (1 - z**-1)**2`.

Passing `Fc_ii` calls `gain_for_crossover_frequency` with `kind="II"` and a single frequency. That function requires a pair and raises `ValueError`. Leave `Fc_ii` as `None`. The class docstring points at `MokuPIDController` for a double integrator. `LaserLock` uses `MokuPIDController`, not this class.

## Example

```python
import numpy as np
from loopkit.components import MokuPIDController, PIControllerComponent

sps = 78e6
pi = PIControllerComponent(
    "PI", sps, Kp=3, Ki=1, gain_scale="log2"
)  # linear gains 8 and 2
print(pi.Kp, pi.Ki)

f = np.logspace(0, 5, 1000)
servo = MokuPIDController(
    "Servo", sps, Kp_dB=6.0, Fc_i=1e4, Fc_ii=100.0, f_trans=10.0
)
response = servo.TF(f=f)
print(response.shape, servo.Ki_dB, servo.Kii_dB)
```

`pi.Kp` is `8` and `pi.Ki` is `2`. `response` has shape `(1000,)`. With both corners set, `Ki_dB` and `Kii_dB` are floats.

## Key files

- `loopkit/components/controllers.py`
- `tests/test_controllers.py`
