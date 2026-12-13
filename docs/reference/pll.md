# Phase-locked loop

`PLL` is a `LOOP` with a fixed digital-PLL chain: phase detector, IIR low-pass, right bit shift, PI, phase accumulator, lookup table, and pipeline delay.

```python
from loopkit.loops import PLL
```

`import loopkit.pll` is the same module.

## Goal

Build that chain from the integer bit shifts and the sample rate, then use the `LOOP` frequency response.

## Scope

In: `PLL` in `loopkit/loops/pll.py`.

Out: the laser-lock topologies. Those are a different component list.

## Behavior and conventions

```python
PLL(
    sps, Amp, Cshift, Klf, Kp, Ki,
    *, twostages=True, n_reg=10, but=None, name=None,
)
```

| Argument | Meaning |
|----------|---------|
| `sps` | Sample rate in hertz, positive number |
| `Amp` | Positive amplitude passed to `PDComponent` (`Vpk / Vpp_adc` in the class docstring). Detector gain is `Amp/4` |
| `Cshift` | Non-negative `int`. Right-shift count. The gain block is `2**(-Cshift)` |
| `Klf` | Positive log2 exponent for the low-pass. The filter's linear coefficient is `2**(-Klf)` |
| `Kp`, `Ki` | Non-negative `int`s. Log2 exponents for `PIControllerComponent` (`gain_scale="log2"`) |
| `twostages` | `True` (default) uses `TwoStageLPFComponent`. `False` uses `LPFComponent` with `n=1` |
| `n_reg` | Non-negative `int`. Pipeline delay in samples. Default 10 |
| `but` | Names to leave out. Default includes every block |
| `name` | Loop name. Default `"PLL"` |

A bad type or range raises `ValueError`. `but` must be a sequence, not a `str` (`TypeError`). Each entry must be `None` or one of `PD`, `LPF`, `Gain`, `PI`, `PA`, `LUT`, `DSP` (`ValueError` otherwise).

Insertion order, unless the name is in `but`:

1. `PD` — `PDComponent`
2. `LPF` — two-stage or single-stage low-pass
3. `Gain` — `RightBitShiftComponent`
4. `PI` — `PIControllerComponent`
5. `PA` — `PAComponent`
6. `LUT` — `LUTComponent`
7. `DSP` — `DSPDelayComponent`

The constructor calls `update()` and `register_component_properties()`. Properties on the PLL object (`Amp`, `Cshift`, `Klf`, `Kp`, `Ki`, `n_reg`, `twostages`, `but`) return the constructor values. `but` is `(None,)` when nothing is excluded. Delegated names such as `PI_Kp` and `Gain_Cshift` forward to the component properties, which return linear gains. `pll.Kp` is the integer exponent; `pll.PI_Kp` is `2**Kp`.

`show_all_te()` prints each component's `TE` and `Gc`, `Hc`, `Ec`. `point_to_point_component` and `point_to_point_tf` call the `LOOP` methods.

## Example

```python
import numpy as np
from loopkit.loops import PLL
import loopkit.loopmath as lm

pll = PLL(
    sps=1e6,
    Amp=0.5,
    Cshift=2,
    Klf=4.0,
    Kp=3,
    Ki=1,
    twostages=False,
    n_reg=4,
)
f = np.logspace(1, 5, 2000)
ugf, margin = lm.get_margin(pll.Gf(f=f), f, deg=True, unwrap_phase=True, interpolate=True)
print(list(pll.components_dict))
print(pll.Kp, pll.PI_Kp, pll.Cshift, pll.Gain_Cshift)
print(ugf, margin)
```

The component names are `PD`, `LPF`, `Gain`, `PI`, `PA`, `LUT`, `DSP`. `pll.Kp` is `3` and `pll.PI_Kp` is `8`. `pll.Cshift` is `2` and `pll.Gain_Cshift` is `0.25`. On this grid the unity-gain frequency is about 53890 Hz and the phase margin is about −126.2 degrees. If the magnitude never crosses 1, both values are `nan`.

## Key files

- `loopkit/loops/pll.py`
- `tests/test_pll.py`
