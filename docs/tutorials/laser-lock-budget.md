# Laser-lock noise budget

A closed-loop laser lock has more than one noise source. `NoiseBudget` keeps each source on its injection node, propagates it to one observation node, and adds the contributions in quadrature.

## Goal

Build a `LaserLock`, attach laser-frequency noise, mixer noise, and mixer rounding noise, then read the closed-loop contributions, the total ASD, a plot, and an RMS table. A short sweep of the servo proportional gain then shows the 16-84% uncertainty band.

## Lock and frequency grid

The plant is the discrete laser model used by the laser-lock example. The mixer, Butterworth low-pass, bit-shift gain, PI servo, and pipeline delay are the `LaserLock` chain. The sample rate is 40 MHz.

```python
import numpy as np
import matplotlib.pyplot as plt
from loopkit.budget import NoiseBudget, NoiseSource
from loopkit.component import Component
from loopkit.loops import LaserLock

sps = 40e6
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
print(list(lock.components_dict))
```

The printed node list is `Plant`, `Mixer`, `LPF`, `Gain`, `Servo`, `Delay`. Free-running laser frequency noise and mixer noise both appear at the mixer, so that node is the injection point for those two sources and for mixer rounding. The budget observes the same node on the closed loop.

## Budget

The core listing is the budget itself: one grid, three sources, then the contributions, the total, the plot, and the RMS table.

```python
f = np.logspace(1, 6, 250)
budget = NoiseBudget(lock, f=f, observe="Mixer", output="closed")
budget.add(NoiseSource("laser frequency", f, 1.0e3 / np.sqrt(f), inject="Mixer", unit="Hz"))
budget.add(NoiseSource("mixer noise", f, np.full(f.shape, 10.0), inject="Mixer", unit="Hz"))
budget.add(
    NoiseSource.from_quantization(
        "mixer rounding", f, inject="Mixer", sps=sps,
        word_length=16, fractional_bits=15, unit="Hz",
    )
)
contrib = budget.contributions()
total = budget.total_asd()
print(sorted(contrib), total.shape, budget.unit.unit_string())
ax = budget.plot()
print(budget.rms_table(pass_band=(10.0, 1.0e6)))
plt.close(ax.figure)
```

`contrib` holds one array per source, each of length 250. `total` is the quadrature sum of those arrays. The observation unit is `cycle*Hz/s*rad`: the mixer sources are in hertz, and the closed-loop response at that node carries the servo unit. `plot()` draws each contribution and the total on log-log axes. The RMS table integrates from 10 Hz to 1 MHz. Laser frequency noise and mixer noise both take a visible share of the total RMS power. The 16-bit rounding source is white, with one-sided ASD `sqrt(2 * (q**2/12) / sps)` and `q = 2**(-15)`, and its share sits well below the other two.

`from_quantization` uses the same injection convention as any other `NoiseSource`. Here the rounded word is the mixer sample, treated as a frequency error in hertz.

## Uncertainty band

`bands_from_sweep` rebuilds the budget at each value of one loop property and returns the 16th, 50th, and 84th percentiles of the ensemble. `LaserLock` registers `Servo_Kp_dB` for that sweep. The loop stored on the budget is not modified.

```python
bands = budget.bands_from_sweep("Servo_Kp_dB", np.linspace(-56.0, -48.0, 5))
print(bands.n_samples, bands.total.lower.shape, bands.percentiles)
ax = budget.plot(bands=bands)
plt.close(ax.figure)
```

`bands.n_samples` is 5. `bands.total.lower` has length 250. `plot(bands=bands)` shades the 16-84 interval under each contribution and under the total. `bands_from_responses` is the same band object when the uncertain block is an `FRDComponent` and the ensemble is a set of measured responses.

## Key files

- `loopkit/budget.py`
- `loopkit/loops/laserlock.py`
- `docs/reference/budget.md`
- `docs/reference/laser-locks.md`
