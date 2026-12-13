# PLL blocks

The phase detector, the phase accumulator, and the lookup-table scale that `PLL` inserts around the filter and the PI.

```python
from loopkit.components import LUTComponent, PAComponent, PDComponent
```

## Goal

Supply the three fixed PLL gains that are not the filter, the bit shift, or the PI.

## Scope

In: `PDComponent`, `PAComponent`, and `LUTComponent` in `loopkit/components/pll_components.py`.

Out: `PLL` itself. The loop that wires these blocks together is [pll.md](pll.md).

## Behavior and conventions

`name` must be a `str` (`TypeError` otherwise). `sps` must be positive.

### PDComponent

```python
PDComponent(name, sps, Amp)
```

`Amp` must be positive. The transfer function is the constant `Amp / 4`. The property `Amp` returns the amplitude you passed. The property `ival` returns `Amp / 4`. Setting `ival` to a positive number sets `Amp = 4 * ival` and rebuilds the gain. The unit is dimensionless. `PLL` documents `Amp` as `Vpk / Vpp_adc`.

### PAComponent

```python
PAComponent(name, sps)
```

The transfer function is `1 / (1 - z**(-1))`. The unit string is `s`.

### LUTComponent

```python
LUTComponent(name, sps)
```

The transfer function is the constant `2π`. The unit string is `rad/cycle`.

## Example

```python
import numpy as np
from loopkit.components import LUTComponent, PAComponent, PDComponent

sps = 1e6
pd = PDComponent("PD", sps, Amp=0.5)
pa = PAComponent("PA", sps)
lut = LUTComponent("LUT", sps)
f = np.array([1e3])
print(pd.ival, pd.TF(f=f), pa.TF(f=f), lut.TF(f=f))
```

`pd.ival` is `0.125`. `pd.TF` and `lut.TF` are real constants (`0.125` and `2π`). `pa.TF` is complex.

## Key files

- `loopkit/components/pll_components.py`
- `tests/test_component.py`
