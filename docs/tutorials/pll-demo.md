# PLL demo

A `PLL` is a digital phase-locked loop: phase detector, two-stage IIR low-pass, right bit shift, PI controller, phase accumulator, lookup table, and pipeline delay. This page builds one loop, reads its unity-gain frequency and phase margin, and overlays a few Bode plots while one delegated property changes.

The original notebook is `notebooks/0.1_pll-demo.ipynb`. Frequency grids here are shorter than that notebook so the page stays cheap to execute. `block_diagram()` is omitted: it needs the optional diagram extra and `pytikz`.

## Goal

Construct the PLL from the integer bit shifts, evaluate `G` on a hertz grid, and see how `LPF_Klf`, `PI_Ki`, and `DSP_n_reg` move the open-loop Bode plot.

## Build the loop

`Kp` and `Ki` are log2 exponents. `Klf` is the low-pass exponent: the stored linear coefficient is `2**(-Klf)`. After construction, the delegated properties return the linear values. `pll.Kp` stays the integer exponent; `pll.PI_Kp` is `2**Kp`. `pll.LPF_Klf` is the linear coefficient.

```python
import numpy as np
import matplotlib.pyplot as plt
from loopkit.loops import PLL
import loopkit.loopmath as lm

sps = 80e6
f = np.logspace(-6, 6, 2000)

pll = PLL(
    sps,
    Amp=1e-5,
    Cshift=19,
    Klf=5,
    Kp=18,
    Ki=4,
    twostages=True,
    n_reg=10,
)
ugf, margin = lm.get_margin(
    pll.Gf(f=f), f, deg=True, unwrap_phase=True, interpolate=True
)
print(list(pll.components_dict))
print(pll.property_list)
print(f"Unity-gain frequency = {ugf:.4e} Hz")
print(f"Phase margin = {margin:.4f} deg")
print(pll.Kp, pll.PI_Kp, pll.Klf, pll.LPF_Klf, pll.n_reg, pll.DSP_n_reg)
```

On this grid the unity-gain frequency is about 288 Hz and the phase margin is about 20 degrees. `bode_plot` returns `(ax_mag, ax_phase)`. Phase is in degrees.

```python
ax_mag, ax_phase = pll.bode_plot(f, dB=True)
ax_nyquist = pll.nyquist_plot(
    np.logspace(1, 6, 400),
    logy=True,
    logx=True,
    arrow_frequency=100,
    critical_point=True,
)
plt.close(ax_mag.figure)
plt.close(ax_nyquist.figure)
```

## Sweep one property

Each delegated name is writable. The overlays below reuse one pair of axes, restore the original value, and keep six traces so the figure stays readable.

`LPF_Klf` is the linear low-pass coefficient. The constructor value `Klf=5` is `2**(-5) = 0.03125`.

```python
ax_mag, ax_phase = pll.bode_plot(f, which="G", legend=False, dB=True)
for klf in np.linspace(0.01, 0.20, 5):
    pll.LPF_Klf = float(klf)
    pll.bode_plot(f, axes=(ax_mag, ax_phase), which="G", legend=False, dB=True)
pll.LPF_Klf = 2.0 ** (-5)
plt.close(ax_mag.figure)
```

`PI_Ki` is the linear integral gain. The constructor value `Ki=4` is `2**4 = 16`.

```python
f_pi = np.logspace(1, 6, 1500)
ax_mag, ax_phase = pll.bode_plot(f_pi, which="G", legend=False, dB=True)
for ki in np.linspace(4.0, 64.0, 5):
    pll.PI_Ki = float(ki)
    pll.bode_plot(f_pi, axes=(ax_mag, ax_phase), which="G", legend=False, dB=True)
pll.PI_Ki = 16.0
plt.close(ax_mag.figure)
```

`DSP_n_reg` is the pipeline delay in samples. The high-frequency grid shows the extra phase lag.

```python
f_delay = np.logspace(5, 7, 800)
ax_mag, ax_phase = pll.bode_plot(f_delay, which="G", legend=False, dB=True)
for n_reg in range(0, 21, 4):
    pll.DSP_n_reg = int(n_reg)
    pll.bode_plot(
        f_delay, axes=(ax_mag, ax_phase), which="G", legend=False, dB=True
    )
pll.DSP_n_reg = 10
plt.close(ax_mag.figure)
```

`parameter_sweep_1d` walks the same names without modifying the loop you pass in. See [simulation](../reference/simulation.md).

## Key files

- `loopkit/loops/pll.py`
- `docs/reference/pll.md`
- `notebooks/0.1_pll-demo.ipynb`
