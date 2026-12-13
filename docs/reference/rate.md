# Rate transitions

Models of a sample-rate change used by `MultiRateLaserLock`. The frequency response is a complex gain of magnitude near 1, not a time-domain resampler.

```python
from loopkit.components import DownsampleComponent, RateTransitionComponent
```

## Goal

Put a delay, or a zero-order-hold image, on the frequency-response product when the ADC, the loop, and the VCO do not share one clock.

## Scope

In: `DownsampleComponent` and `RateTransitionComponent` in `loopkit/components/rate.py`.

Out: actually decimating or interpolating a time series. These classes only supply `TF(f)`.

## Behavior and conventions

### DownsampleComponent

```python
DownsampleComponent(name, sps, M, include_delay=True)
```

`sps` is the input rate in hertz. `M` is an integer ≥ 1. `sps_out` is `sps/M` and is read-only.

`M=1`, or `include_delay=False`, stores `H = 1`. Otherwise the callable is

```
H(f) = exp(-1j * 2π * f * (M - 1) / sps)
```

with `f` in hertz and `sps` the input rate. The polynomial `TE` is the same delay (`z**(-(M-1))`). `M` and `include_delay` are writable properties.

### RateTransitionComponent

```python
RateTransitionComponent(name, sps_in, sps_out, include_delay=True)
```

Both rates must be positive. Their ratio must be an integer within `1e-9`, otherwise `ValueError`. `M` is that integer.

- `sps_in > sps_out`: downsample. Same delay rule as `DownsampleComponent`, evaluated at `sps_in`. `Component.sps` is `sps_in`.
- `sps_in < sps_out`: zero-order-hold upsample. `Component.sps` is `sps_out`. The callable is

```
H(f) = exp(-1j * π * f * (M - 1) / sps_out)
       * sin(π * f * M / sps_out) / (M * sin(π * f / sps_out))
```

At `f = 0` the code substitutes 1, so the DC gain is 1. `include_delay` does not change the upsample formula.

- `sps_in == sps_out`: `M` is 1 and `H` is 1.

`sps_in` and `sps_out` are writable and recompute `M`. `M` itself is read-only.

## Example

```python
import numpy as np
from loopkit.components import RateTransitionComponent

down = RateTransitionComponent("RateTransition", sps_in=40e6, sps_out=20e6)
up = RateTransitionComponent("Upsample", sps_in=20e6, sps_out=40e6)
f = np.array([0.0, 1e5])
print(down.M, up.M)
print(down.TF(f=f))
print(up.TF(f=f))
```

`down.M` and `up.M` are both 2. Both responses have length 2. The DC sample of each is `1+0j`.

## Key files

- `loopkit/components/rate.py`
- `tests/test_rate.py`
