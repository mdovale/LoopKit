# Frequency-response data

An `FRDComponent` is a loop block defined by measured frequencies and a complex response, not by a rational transfer function.

```python
from loopkit.components import FRDComponent
```

## Goal

Put a measured frequency response into a `LOOP` and evaluate `G`, `H`, and `E` at the sample frequencies.

## Scope

In: `FRDComponent` in `loopkit/components/frd.py`.

Out: interpolation between samples, and a rational fit of the samples. Those are later work. Vector fitting of `F(s)` is already available in [vector-fitting.md](vector-fitting.md).

## Behavior and conventions

```python
FRDComponent(name, sps, f, response, unit=None)
```

`sps` must be positive. `name` must be a non-empty string. `f` and `response` must be 1-D arrays of the same length, with at least one sample. `f` must be real, finite, strictly positive, and strictly increasing, in hertz. `response` must be finite. A real `response` is stored as complex. Any other input raises `ValueError`, except a `unit` that is not a `Dimension`, which raises `TypeError`. Omitting `unit` stores a dimensionless `Dimension`.

The constructor copies `f` and `response`. Later edits to the caller's arrays do not change the component.

`TE`, `nume`, and `deno` are `None`. There is no python-control polynomial for a measured response.

`TF(f)` returns the stored complex sample at each requested frequency. Every query value must equal one of the stored frequencies. A subset of the samples is allowed, and the query order does not have to match the stored order. A frequency that is not a sample raises `ValueError`. Interpolation and extrapolation are not implemented.

`bode` and `bode_plot` use `TF`, so they take the same sample frequencies.

`a * b` and `a + b` still work when one operand is an `FRDComponent`. The result is a frequency-domain `Component` with `TE is None`. Its `TF` multiplies or adds the operand callables, so the product can be evaluated only where both operands can be evaluated.

`LOOP.update()` builds `Gc` from that product. When `Gc.TE` is `None`, `Hc` and `Ec` are frequency-domain blocks whose callables are `Hf` and `Ef`. `Gf`, `Hf`, and `Ef` are the usual products and closed-loop combinations, evaluated at the frequencies passed in.

`modify`, `update` on a rational `Component`, `group_delay`, and `extrapolate_tf` raise `ValueError` on a block with no rational transfer function. `LOOP.noise_propagation_t` raises `ValueError` when the closed path has no `TE`. `noise_propagation_asd` uses the frequency-domain path and needs sample frequencies.

## Example

```python
import numpy as np
from loopkit import LOOP
from loopkit.components import FRDComponent, PIControllerComponent

sps = 80e6
f_meas = np.array([1.0e3, 1.0e4, 1.0e5, 1.0e6])
h_meas = np.array([1.0, 0.8 - 0.2j, 0.3 - 0.4j, 0.05 - 0.1j])

plant = FRDComponent("Plant", sps=sps, f=f_meas, response=h_meas)
ctrl = PIControllerComponent(
    "Controller", sps=sps, Kp=2.0, Ki=0.3, gain_scale="linear"
)
loop = LOOP(sps, [plant, ctrl])

g = loop.Gf(f=f_meas)
h = loop.Hf(f=f_meas)
e = loop.Ef(f=f_meas)
print(g.shape, h.shape, e.shape)
```

`g`, `h`, and `e` are complex arrays of length 4. Passing a frequency that is not in `f_meas` raises `ValueError`.

## Key files

- `loopkit/components/frd.py`
- `tests/test_frd.py`
