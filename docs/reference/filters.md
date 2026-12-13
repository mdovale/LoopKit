# Filters

Low-pass blocks and a general IIR. All of them are dimensionless `Component` subclasses. Sample rate `sps` is in hertz and must be positive.

```python
from loopkit.components import (
    LPFComponent,
    ButterworthLPFComponent,
    TwoStageLPFComponent,
    IIRFilterComponent,
    iir_from_sos,
)
```

## Goal

Provide the digital filters the PLL and laser-lock models drop into a loop.

## Scope

In: the four classes and `iir_from_sos` in `loopkit/components/filters.py`.

Out: the Moku PID, which is a controller, and the rate-transition delay, which is not a low-pass.

## Behavior and conventions

A non-string `name`, an empty name, a non-positive `sps`, or a non-numeric gain raises `TypeError` or `ValueError` from the shared validators. Bool is rejected where an int is required.

### LPFComponent

```python
LPFComponent(name, sps, Klf, n=1)
```

`Klf` is a log2 exponent. The linear coefficient is `alpha = 2**(-Klf)`. One section is

```
H(z) = alpha / (1 - (1 - alpha) z**(-1))
```

`n` sections cascade that same section (`n` must be an integer ≥ 1). The constructor argument and the setter both take the exponent. The property `Klf` returns `alpha`, the linear coefficient, not the exponent. `n` reads and writes the stage count.

`Klf` may be any finite float here, including zero and negative values. `PLL` additionally requires its own `Klf` argument to be positive before it builds this block.

### TwoStageLPFComponent

```python
TwoStageLPFComponent(name, sps, Klf)
```

Two copies of the one-section `LPF` above, multiplied in series. Same exponent-in, linear-out rule for the `Klf` property. This is what `PLL(..., twostages=True)` inserts under the name `"LPF"`.

### ButterworthLPFComponent

```python
ButterworthLPFComponent(name, sps, f_c, order=1)
```

`f_c` is the cutoff in hertz and must be positive and strictly below Nyquist (`sps/2`). `order` is an integer ≥ 1. Coefficients come from `scipy.signal.butter(N=order, Wn=f_c/(sps/2), btype="low", analog=False)`.

`f_c` and `order` are readable properties. They have no public setter. `LOOP.update_component` can still assign them through the `properties` dict, which replaces `nume` and `deno`. `TF(f)` reads those arrays, so the frequency response follows. `TE` stays at the polynomial from the last `Component.update()`.

### iir_from_sos and IIRFilterComponent

```python
iir_from_sos(sos, input_scale=1.0, output_scale=1.0)
IIRFilterComponent(name, sps, nume, deno, input_scale=1.0, output_scale=1.0)
IIRFilterComponent.from_sos(name, sps, sos, input_scale=1.0, output_scale=1.0)
```

`iir_from_sos` reads the first six entries `[b0, b1, b2, a0, a1, a2]`. Fewer than six raises `ValueError`. `a0 == 0` raises `ValueError`. The return is

```
nume = [b0, b1, b2] / a0 * input_scale * output_scale
deno = [1, a1/a0, a2/a0]
```

`IIRFilterComponent` normalizes `deno[0]` to 1 and multiplies the numerator by `input_scale * output_scale`. Empty `nume` or `deno`, or `deno[0] == 0`, raises `ValueError`. The properties `input_scale` and `output_scale` return the factors you passed. Assigning them rebuilds the normalized coefficients. `nume` and `deno` on the instance are the normalized, scaled arrays. The setters `nume` and `deno` store the pre-normalization arrays and rebuild.

`from_sos` calls `iir_from_sos` first, so the scales are already inside the coefficients. It then constructs `IIRFilterComponent` with `input_scale=1` and `output_scale=1`, which avoids applying the scales twice. The object's `input_scale` and `output_scale` properties are therefore 1 after `from_sos`, even when the call passed other factors. `MultiRateLaserLock` builds its `"IIR"` block this way.

## Example

```python
import numpy as np
from loopkit.components import (
    ButterworthLPFComponent,
    IIRFilterComponent,
    LPFComponent,
    iir_from_sos,
)

sps = 80e6
lpf = LPFComponent("LPF", sps, Klf=4.0, n=1)
print(lpf.Klf)  # 2**(-4) = 0.0625

butter = ButterworthLPFComponent("BW", sps, f_c=1e6, order=2)
f = np.array([1e6])
print(butter.TF(f=f))

sos = [16777216, 33554432, 16777216, 16777216, -33181752, 16408629]
nume, deno = iir_from_sos(sos, input_scale=2**-24, output_scale=2**-14)
iir = IIRFilterComponent.from_sos(
    "IIR", sps, sos, input_scale=2**-24, output_scale=2**-14
)
print(nume, deno)
print(iir.TF(f=np.array([0.0])))
```

`lpf.Klf` prints `0.0625`. `iir.TF(0)` is the DC gain of the scaled section, a complex scalar array. `nume` and `deno` from `iir_from_sos` match the coefficients stored on `iir`.

## Key files

- `loopkit/components/filters.py`
- `tests/test_filters.py`
