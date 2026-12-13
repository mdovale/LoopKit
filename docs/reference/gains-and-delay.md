# Gains and delay

Static gains and a pipeline delay. These are the `"Gain"` and `"DSP"` blocks inside `PLL`, and the DAC and pre-gain multipliers inside `MultiRateLaserLock`.

```python
from loopkit.components import (
    MultiplierComponent,
    RightBitShiftComponent,
    DSPDelayComponent,
)
from loopkit.dimension import Dimension
```

## Goal

Apply a real scale factor, a power-of-two shift, or a whole number of sample delays.

## Scope

In: `loopkit/components/gains.py` and `loopkit/components/delay.py`.

Out: the log2 PI gains. Those are controllers.

## Behavior and conventions

### MultiplierComponent

```python
MultiplierComponent(name, sps, gain, unit)
```

`gain` is the linear scale and may be any finite float. `unit` must be a `Dimension`; otherwise `TypeError`. The transfer function is that constant. The property `gain` reads and writes the same linear value. `sps` must be positive and `name` must be a non-empty string.

### RightBitShiftComponent

```python
RightBitShiftComponent(name, sps, Cshift)
```

The constructor argument `Cshift` is the shift count. The linear gain is `2**(-Cshift)`. A positive count attenuates. The property `Cshift` returns that linear gain, not the count. The setter again expects the count and stores `2**(-count)`. The unit is dimensionless.

`PLL` keeps the integer count on `pll.Cshift`. After `register_component_properties`, `pll.Gain_Cshift` is this property, so it returns the linear gain.

### DSPDelayComponent

```python
DSPDelayComponent(name, sps, n_reg)
```

`n_reg` is a whole number of samples, ≥ 0. Bool raises `TypeError`. A negative value raises `ValueError`. A float is truncated with `int` toward zero. The coefficients are numerator `[1]` and a denominator of length `n_reg + 1` whose first entry is 1 and whose other entries are 0, i.e. `z**(-n_reg)`. The property `n_reg` returns the integer count. The unit is dimensionless.

## Example

```python
import numpy as np
from loopkit.components import DSPDelayComponent, MultiplierComponent, RightBitShiftComponent
from loopkit.dimension import Dimension

sps = 1_000.0
gain = MultiplierComponent("DAC", sps, 2 / 2**16, Dimension(dimensionless=True))
shift = RightBitShiftComponent("Gain", sps, Cshift=2)
delay = DSPDelayComponent("DSP", sps, n_reg=4)

f = np.array([100.0])
print(gain.TF(f=f), shift.Cshift, delay.TF(f=f))
```

`gain.TF` is the constant `2/65536`. `shift.Cshift` prints `0.25`. `delay.TF` is `exp(-1j * 2π * 100 * 4 / 1000)`.

## Key files

- `loopkit/components/gains.py`
- `loopkit/components/delay.py`
- `tests/test_component.py`
