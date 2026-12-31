
# LoopKit control loops

[![PyPI](https://img.shields.io/pypi/v/loopkit)](https://pypi.org/project/loopkit/)
[![tests](https://github.com/mdovale/LoopKit/actions/workflows/tests.yml/badge.svg)](https://github.com/mdovale/LoopKit/actions/workflows/tests.yml)
[![docs](https://github.com/mdovale/LoopKit/actions/workflows/docs.yml/badge.svg)](https://mdovale.github.io/LoopKit/)

A Python library for modeling, analyzing, and simulating feedback control loops, with a focus on scientific and engineering applications such as laser locking, electronics, and precision instrumentation.

---

## 🔧 What is `loopkit`?

`loopkit` provides an object-oriented framework for building and analyzing a feedback loop as an ordered chain of signal-processing components with unity feedback. It supports:

- Modular design of control systems using Python classes and NumPy/Scipy tools
- Construction of linear time-invariant (LTI) models from a string expression, a scalar gain, a python-control transfer function, or numerator and denominator coefficients
- Frequency-domain evaluation of open-loop, closed-loop, and error responses, and time-domain noise propagation through a loop segment
- Visualization and analysis of loop stability, gain, noise propagation, and performance
- Extensibility through subclassing `Component` and `LOOP`

The library is designed with scientific control systems in mind—especially applications in optics, interferometry, and laser metrology.

---

## 🧩 Key Features

- **Component-based modeling**: Each system block is a `Component` with a discrete transfer function.
- **Ordered chain**: A `LOOP` multiplies its components in insertion order. With unity feedback, the closed-loop gain is `G / (1 + G)`.
- **Simulation support**: Built-in methods for noise propagation and open/closed-loop frequency response. Parameter sweeps report unity-gain frequency and phase margin.
- **Plotting utilities**: Visualize Bode plots, Nyquist plots, magnitude plots, block diagrams, and parameter-sweep results.
- **Extensible**: Define custom blocks by subclassing `Component`, or start from the ready-made loops in `loopkit.loops`.

---

## 📦 Installation

```bash
pip install loopkit
```

For block diagram generation (`loop.block_diagram()`), install the optional dependencies:

```bash
pip install loopkit[diagram]
```

**Note:** `pytikz` is required for block diagrams but is not on PyPI. Install it from the allefeld fork:

```bash
pip install git+https://github.com/allefeld/pytikz.git
```

---

## 🚀 Quick Start

### Example

```python
import numpy as np
import matplotlib.pyplot as plt
from loopkit.component import Component
from loopkit.components import PIControllerComponent
from loopkit.loop import LOOP
import loopkit.loopmath as lm

# Define loop parameters
sps = 80e6  # Loop update frequency in Hz
frfr = np.logspace(np.log10(1e0), np.log10(40e6), int(1e5))[:-1]  # Frequency array (Hz)

# Define Plant using Laplace-domain string (auto-discretized)
w_n = 2 * np.pi * 1e6 # 1 MHz natural frequency
zeta = 2.0 # damping ratio
plant = Component("Plant", sps=sps, tf=f"{w_n**2} / (s**2 + {2*zeta*w_n}*s + {w_n**2})", domain='s')

# Define Sensor using z-domain string
sensor = Component("Sensor", sps=sps, tf="(0.391 + 0.391*z**-1) / (1 - 0.218*z**-1)", domain='z')

# Compute the P-servo log2 gain from a dB value
p_log2_gain = lm.db_to_log2_gain(15)

# Compute the integrator log2 gains for a certain cross-over frequency with the P-servo
i_log2_gain = lm.gain_for_crossover_frequency(p_log2_gain, sps, 1e5, kind='I')

# Define PI controller component with those gains
controller = PIControllerComponent("Controller", sps=sps, Kp=p_log2_gain, Ki=i_log2_gain, gain_scale="log2")

# Build the loop
loop = LOOP(sps, [plant, sensor, controller], name="My Loop")

ugf, margin = lm.get_margin(loop.Gf(f=frfr), frfr, deg=True, unwrap_phase=True, interpolate=True) # compute UGF and phase margin

print(f"Unity gain frequency = {ugf:.4e} Hz; Phase margin = {margin:.4f} degrees")

# Visualize block diagram
loop.block_diagram(dpi=150)

# Bode plot of open-loop gain
ax = loop.bode_plot(frfr)
ax[0].axvline(x=ugf, ls='--', c='gray')
ax[1].axvline(x=ugf, ls='--', c='gray')
plt.show()

# Nyquist plot of open-loop gain
ax = loop.nyquist_plot(frfr, which='G', logy=True, logx=True, critical_point=True)
plt.show()
```

---

## 🧪 Specialized Loop Implementations

The `loopkit.loops` subpackage provides pre-built loop models:

- **`PLL`**: Digital phase-locked loop model.
- **`MokuLaserLock`**: Laser frequency lock model for Moku hardware (heterodyne phase-locking).
- **`NPROLaserLock`**: Composite model for NPRO laser frequency stabilization using PZT and temperature control loops with digital PLL (phasemeter) readout.
- **`LaserLockPZT`**, **`LaserLockTemp`**: Building blocks for laser lock subsystems.

```python
from loopkit.loops import PLL, MokuLaserLock, NPROLaserLock
```

---

## 📚 Documentation

Documentation: <https://mdovale.github.io/LoopKit/>.

---

## 💡 Design Philosophy

- Represent the loop as an ordered chain of components with unity feedback
- Maintain clarity between loop structure and numerical simulation
- Support rapid prototyping of complex control systems
- Build each block from a transfer function: a string expression, a scalar, a python-control object, or numerator and denominator coefficients

---

## 👥 Contributing

Contributions are welcome! We are especially interested in:

- New component definitions (hardware models, filters, sensors)
- Visualization tools for loop inspection
- Test coverage and validation scripts
- Real-world loop configurations from physics labs

---

## 📜 License

BSD 3-Clause License.

---

## 🛰 Authors & Acknowledgments

Developed by Miguel Dovale, based on an initial implementation by Kohei Yamamoto.

---
