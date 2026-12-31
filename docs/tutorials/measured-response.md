# Measured response

A measured frequency response can sit in a loop as an `FRDComponent`. `to_rational` then fits a rational model that the rest of the library can discretize, multiply, and close.

## Goal

Take tabulated frequencies and a complex response, evaluate the open-loop and closed-loop products, and replace the samples with a rational `Component`.

## Example

The samples below are a continuous one-pole plant with a 1 kHz corner, recorded from 10 Hz to 100 kHz. The sample rate is 80 MHz, so those frequencies sit well below Nyquist.

```python
import numpy as np
from loopkit import LOOP
from loopkit.components import FRDComponent, PIControllerComponent

sps = 80e6
f_meas = np.geomspace(10.0, 1.0e5, 80)
s = 1j * 2.0 * np.pi * f_meas
h_meas = 1.0 / (1.0 + s / (2.0 * np.pi * 1.0e3))

plant = FRDComponent("Plant", sps=sps, f=f_meas, response=h_meas)
ctrl = PIControllerComponent(
    "Controller", sps=sps, Kp=2.0, Ki=0.3, gain_scale="linear"
)
loop = LOOP(sps, [plant, ctrl])
g = loop.Gf(f=f_meas)
print(g.shape, loop.Gc.TE is None)

fit = plant.to_rational(order=6)
print(fit.component.TE is not None)
print(f"{fit.rms_error:.6e}")
print(f"{fit.max_rel_error:.6e}")

fitted_loop = LOOP(sps, [fit.component, ctrl])
g_fit = fitted_loop.Gf(f=f_meas)
print(g_fit.shape, fitted_loop.Gc.TE is not None)
```

`g` has length 80. The FRD loop reports `Gc.TE is None`. `to_rational` returns a `RationalFit`: `fit.component` is a rational `Component`, `fit.rms_error` is the RMS of the complex residual on the samples, and `fit.max_rel_error` is the largest relative residual. On this noise-free one-pole record those errors are a few parts in a million or smaller. The fitted loop has a rational `Gc.TE`.

`order` is the number of poles. The default is 6. The fit uses relaxed vector fitting on `s = 1j * 2π f` and discretizes the continuous model with the bilinear transform at `sps`.

## Key files

- `loopkit/components/frd.py`
- `docs/reference/frd.md`
- `docs/reference/vector-fitting.md`
