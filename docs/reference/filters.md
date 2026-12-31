# Filters

Low-pass blocks and a general IIR. All of them are dimensionless `Component` subclasses. Sample rate `sps` is in hertz and must be positive.

```python
from loopkit.components import (
    LPFComponent,
    ButterworthLPFComponent,
    TwoStageLPFComponent,
    IIRFilterComponent,
    iir_from_sos,
    quantize_sos,
    rounding_noise,
    sos_quantization_error,
)
```

## Goal

Provide the digital filters the PLL and laser-lock models drop into a loop.

## Scope

In: the four classes, `iir_from_sos`, `quantize_sos`, `rounding_noise`, and `sos_quantization_error` in `loopkit/components/filters.py`.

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

### SOS coefficient quantization

```python
quantize_sos(sos, word_length, fractional_bits, rounding="nearest")
sos_quantization_error(sos, sps, word_length, fractional_bits, frequencies=None, input_scale=1.0, output_scale=1.0, rounding="nearest")
IIRFilterComponent.from_quantized_sos(name, sps, sos, word_length, fractional_bits, input_scale=1.0, output_scale=1.0, rounding="nearest")
```

The fixed-point format is signed two's complement. `word_length` is the total number of bits, including one sign bit. `fractional_bits` is the number of bits after the binary point, and must lie in `[0, word_length-1]`. The least significant bit is `2**(-fractional_bits)`. The representable range is from `-2**(word_length-1-fractional_bits)` to `(2**(word_length-1)-1) * 2**(-fractional_bits)`.

`rounding` is `"nearest"` (half away from zero), `"floor"` (toward -inf), or `"trunc"` (toward zero). The default is `"nearest"`.

Quantization is applied to the six SOS coefficients as supplied. `iir_from_sos` then divides by the quantized `a0` and multiplies the numerator by `input_scale * output_scale`. The scale factors are not quantized. Integer-scaled SOS words, such as `sosScaled26`, use `fractional_bits=0`. A normalized section with a numerator tap of 2 needs at least two integer magnitude bits, so `fractional_bits` must be at most `word_length - 3`.

If a rounded coefficient falls outside the signed word, `quantize_sos` raises `ValueError`. The value is not wrapped. A quantized `a0` of 0 also raises.

`from_quantized_sos` returns an `IIRFilterComponent` that can be added to a loop. `quantization` stores the format, the original coefficients, the quantized coefficients, and the residual `sos_quantized - sos`. `rounding_noise` is `None` until `set_rounding_noise` is called. Coefficient quantization changes the stored taps; it does not by itself add an arithmetic rounding-noise model.

`sos_quantization_error` builds the float and quantized filters with the same scales and returns the frequency grid, the magnitude deviation in dB, the wrapped phase deviation in degrees, `max_mag_db`, and `max_phase_deg`.

### Arithmetic rounding noise

```python
rounding_noise(sps, word_length, fractional_bits)
IIRFilterComponent.set_rounding_noise(word_length, fractional_bits)
```

One rounding point at a digital output is modelled as white noise. The LSB of the signed word is `q = 2**(-fractional_bits)`. `word_length` uses the same checks as coefficient quantization and does not change `q`. A uniform error on `[-q/2, q/2]` has variance

```text
q**2 / 12
```

LoopKit amplitude spectral densities are one-sided, matching `integral_rms`. The white one-sided ASD is therefore constant:

```text
sqrt(2 * (q**2 / 12) / sps)
```

Integrating that ASD from 0 to Nyquist `sps/2` recovers the RMS `q/sqrt(12)`.

`rounding_noise` returns a `RoundingNoise` record with `lsb`, `variance`, `sps`, and `asd`. `asd_spectrum(f)` fills a constant array on a frequency grid. `set_rounding_noise` stores that record on the IIR block as `rounding_noise`. If `quantization` is already set, the same record is written onto a copy of that metadata. The stored taps stay as they were.

The noise is injected into a `NoiseBudget` with `NoiseSource.from_quantization`. See [budget.md](budget.md).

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

sos_f = [1.0, 2.0, 1.0, 1.0, -33181752 / 16777216, 16408629 / 16777216]
quantized = IIRFilterComponent.from_quantized_sos(
    "IIRq", sps, sos_f, word_length=16, fractional_bits=13
)
error = sos_quantization_error(sos_f, sps, word_length=16, fractional_bits=13)
print(quantized.quantization.sos_quantized)
print(error.max_mag_db, error.max_phase_deg)

quantized.set_rounding_noise(word_length=16, fractional_bits=13)
print(quantized.rounding_noise.variance, quantized.rounding_noise.asd)
```

`lpf.Klf` prints `0.0625`. `iir.TF(0)` is the DC gain of the scaled section, a complex scalar array. `nume` and `deno` from `iir_from_sos` match the coefficients stored on `iir`.

## Key files

- `loopkit/components/filters.py`
- `tests/test_filters.py`
