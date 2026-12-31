# Laser lock

A `LaserLock` is a heterodyne lock: plant, mixer, Butterworth low-pass, right bit shift, Moku PID servo, and pipeline delay. This page builds the lock from the discrete plant and the engineering PI gains used in the original notebook, then plots each block and the closed chain.

The original notebook is `notebooks/1.0_laser-lock.ipynb`. The frequency grid here is shorter than that notebook so the page stays cheap to execute.

## Goal

Assemble the lock, read the unity-gain frequency and phase margin, and inspect the mixer, low-pass, servo, plant, and loop responses.

## Build the lock

The plant coefficients are a discrete laser model at 40 MHz. `Kp_db` is the servo proportional gain in decibels. `f_I` is the integrator crossover that matches the engineering integral gain `Ki_eng` to the proportional gain `Kp_eng`.

```python
import numpy as np
import matplotlib.pyplot as plt
import loopkit.loopmath as lm
from loopkit.component import Component
from loopkit.loops import LaserLock

sps = 40e6
f = np.logspace(-3, 6, 4000)[:-1]

nume = [
    -27391.4746505128605349,
    28991.6861562978592701,
    27391.5753081338189077,
    -28991.5850488191608747,
]
deno = [
    1.0, -2.9907469440381682, 2.9815121426943869, -0.9907651980332260,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
]
plant = Component("Plant", sps, nume=nume, deno=deno)

kp_eng = 2.63e-3
ki_eng = 1.16e-4
lock = LaserLock(
    sps,
    plant,
    Amp_reference=2.0,
    Amp_input=2.0,
    LPF_cutoff=100e3,
    LPF_n=2,
    Cshift=4,
    Kp_db=20.0 * np.log10(kp_eng),
    f_I=(sps / np.pi) * np.arcsin(ki_eng / (2.0 * kp_eng)),
    n_reg=2,
)
ugf, margin = lm.get_margin(
    lock.Gf(f=f), f, deg=True, unwrap_phase=True, interpolate=True
)
print(list(lock.components_dict))
print(f"Unity-gain frequency = {ugf:.4e} Hz")
print(f"Phase margin = {margin:.4f} deg")
```

The node list is `Plant`, `Mixer`, `LPF`, `Gain`, `Servo`, `Delay`. On this grid the unity-gain frequency is about 65.9 kHz. `bode_plot` returns `(ax_mag, ax_phase)`.

## Block and loop plots

The mixer plot uses linear magnitude. The other blocks and the loop use decibels. The dashed line on the loop Bode plot is the unity-gain frequency.

```python
ax_mixer = lock.components_dict["Mixer"].bode_plot(f, dB=False)
ax_lpf = lock.components_dict["LPF"].bode_plot(f, dB=True)
ax_servo = lock.components_dict["Servo"].bode_plot(f, dB=True)
ax_plant = lock.components_dict["Plant"].bode_plot(f, dB=True)
ax_mag, ax_phase = lock.bode_plot(f, dB=True)
ax_mag.axvline(x=ugf, ls="--", c="gray", lw=1)
ax_phase.axvline(x=ugf, ls="--", c="gray", lw=1)
ax_nyquist = lock.nyquist_plot(
    np.logspace(3, 6, 2000),
    which="G",
    logy=True,
    logx=True,
    arrow_frequency=ugf,
    critical_point=True,
    label=False,
)
for axes in (ax_mixer, ax_lpf, ax_servo, ax_plant):
    plt.close(axes[0].figure)
plt.close(ax_mag.figure)
plt.close(ax_nyquist.figure)
```

A closed-loop noise budget on this same lock is in [laser-lock-budget.md](laser-lock-budget.md).

## Key files

- `loopkit/loops/laserlock.py`
- `docs/reference/laser-locks.md`
- `notebooks/1.0_laser-lock.ipynb`
