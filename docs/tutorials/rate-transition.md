# Rate transition

`RateTransitionComponent` models a sample-rate change between two parts of a feedback loop. The frequency response is a complex gain of magnitude near 1, not a time-domain resampler. A typical optical PLL runs the ADC path at 40 MHz and the loop path at 20 MHz, then may upsample the control signal back to 40 MHz for the VCO.

The original notebook is `notebooks/1.5_rate-transition.ipynb`.

## Goal

Build a 40 MHz to 20 MHz transition, compare the response with and without the causal delay, and build the matching 20 MHz to 40 MHz zero-order-hold upsample.

## Expected behaviour

| Aspect | Downsampling (`sps_in > sps_out`) | Upsampling (`sps_in < sps_out`) |
|--------|-----------------------------------|---------------------------------|
| Ratio | `sps_in / sps_out` must be an integer | `sps_out / sps_in` must be an integer |
| DC gain | Unity | Unity |
| Delay | Causal delay of `M - 1` samples at the input rate | Zero-order hold, about half a sample at the output rate |
| Component `sps` | `sps_in` | `sps_out` |

## Downsample from 40 MHz to 20 MHz

`M` is 2. With `include_delay=True`, the component adds a one-sample delay at 40 MHz. `Component.sps` is the input rate.

```python
import numpy as np
import matplotlib.pyplot as plt
from loopkit.components import RateTransitionComponent

sps_in = 40e6
sps_out = 20e6
rt = RateTransitionComponent(
    "RateTransition",
    sps_in=sps_in,
    sps_out=sps_out,
    include_delay=True,
)
print(f"Downsample factor M = {rt.M}")
print(f"Delay = {rt.M - 1} sample(s) at input rate ({sps_in / 1e6:.0f} MHz)")
print(f"Component sps (for TF eval) = {rt.sps:.0f} Hz")

freq = np.logspace(2, np.log10(sps_in / 2.0), 500)
ax_mag, ax_phase = rt.bode_plot(
    freq, dB=True, figsize=(6, 5), title="RateTransition 40 to 20 MHz"
)
plt.close(ax_mag.figure)
```

## With and without delay

`include_delay=False` leaves a pure unity gain. The delay adds phase lag and does not change the magnitude.

```python
rt_no_delay = RateTransitionComponent(
    "RateTransition (no delay)",
    sps_in=sps_in,
    sps_out=sps_out,
    include_delay=False,
)
fig, axes = plt.subplots(2, 1, figsize=(6, 5), sharex=True)
rt.bode_plot(freq, dB=True, axes=axes, label="include_delay=True")
rt_no_delay.bode_plot(freq, dB=True, axes=axes, label="include_delay=False")
axes[0].set_title("RateTransition: effect of include_delay")
fig.tight_layout()
plt.close(fig)

mag_rt, phase_rt = rt.bode(freq, dB=True)
mag_nd, phase_nd = rt_no_delay.bode(freq, dB=True)
print("DC magnitude:")
print(f"  include_delay=True:  {mag_rt[0]:.4f} dB")
print(f"  include_delay=False: {mag_nd[0]:.4f} dB")
print("DC phase:")
print(f"  include_delay=True:  {phase_rt[0]:.2f} deg")
print(f"  include_delay=False: {phase_nd[0]:.2f} deg")

f_nyq = sps_in / 2.0
idx_nyq = np.argmin(np.abs(freq - f_nyq))
print(f"At Nyquist (f = {f_nyq / 1e6:.0f} MHz):")
print(
    f"  include_delay=True:  {mag_rt[idx_nyq]:.4f} dB, "
    f"{phase_rt[idx_nyq]:.2f} deg"
)
print(
    f"  include_delay=False: {mag_nd[idx_nyq]:.4f} dB, "
    f"{phase_nd[idx_nyq]:.2f} deg"
)
```

DC magnitude is 0 dB for both configurations. At Nyquist, `include_delay=True` is 0 dB and -180 degrees, and `include_delay=False` is 0 dB and 0 degrees.

## Upsample from 20 MHz to 40 MHz

When `sps_in < sps_out`, the component is a zero-order hold. Each input sample is held for `M` output samples. `include_delay` does not change that formula. `Component.sps` is the output rate. The DC gain is 1.

```python
rt_up = RateTransitionComponent(
    "Upsample",
    sps_in=20e6,
    sps_out=40e6,
)
print(f"Upsample factor M = {rt_up.M}")
print(f"Component sps (for TF eval) = {rt_up.sps:.0f} Hz")
mag_up, _phase_up = rt_up.bode([1.0], dB=True)
print(f"DC gain = {10 ** (mag_up[0] / 20.0):.4f}")

freq_up = np.logspace(2, np.log10(40e6 / 2.0), 500)
ax_mag, ax_phase = rt_up.bode_plot(
    freq_up, dB=True, figsize=(6, 5), title="RateTransition 20 to 40 MHz"
)
plt.close(ax_mag.figure)
```

`MultiRateLaserLock` inserts this block when the ADC rate, the loop rate, and the VCO rate differ. See [laser locks](../reference/laser-locks.md) and [rate transitions](../reference/rate.md).

## Key files

- `loopkit/components/rate.py`
- `docs/reference/rate.md`
- `notebooks/1.5_rate-transition.ipynb`
