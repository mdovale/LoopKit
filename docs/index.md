# LoopKit control loops

LoopKit models a feedback loop as an ordered chain of discrete-time components. The open-loop gain `G` is the product of those components. With unity feedback, the closed-loop gain is `H = G / (1 + G)` and the error response is `E = 1 / (1 + G)`. Frequency arrays are in hertz. Sample rates are in hertz. A call such as `loop.Gf(f)` returns one complex sample per frequency.

The same objects cover a digital phase-locked loop, a heterodyne laser lock, and a two-actuator NPRO lock. Ready-made loops live in `loopkit.loops`. Individual blocks live in `loopkit.components`.

## Install

```bash
pip install loopkit
```

`loop.block_diagram()` needs the optional diagram extra and `pytikz`, which is not on PyPI:

```bash
pip install loopkit[diagram]
pip install git+https://github.com/allefeld/pytikz.git
```

## A worked example

This loop is a second-order plant, a discrete sensor, and a PI controller. The plant string is a Laplace transfer function. LoopKit discretizes it with the bilinear transform at the sample rate. The sensor string is already in `z`. The PI gains are log2 exponents: a value `g` means a linear gain of `2**g`.

```python
import numpy as np
from loopkit.component import Component
from loopkit.components import PIControllerComponent
from loopkit.loop import LOOP
import loopkit.loopmath as lm

sps = 80e6  # Hz
f = np.logspace(0, np.log10(40e6), 4000)[:-1]

w_n = 2 * np.pi * 1e6  # rad/s, 1 MHz natural frequency
zeta = 2.0
plant = Component(
    "Plant",
    sps=sps,
    tf=f"{w_n**2} / (s**2 + {2 * zeta * w_n}*s + {w_n**2})",
    domain="s",
)
sensor = Component(
    "Sensor",
    sps=sps,
    tf="(0.391 + 0.391*z**-1) / (1 - 0.218*z**-1)",
    domain="z",
)

p_log2 = lm.db_to_log2_gain(15)  # 15 dB as a log2 exponent
i_log2 = lm.gain_for_crossover_frequency(p_log2, sps, 1e5, kind="I")
controller = PIControllerComponent(
    "Controller", sps=sps, Kp=p_log2, Ki=i_log2, gain_scale="log2"
)

loop = LOOP(sps, [plant, sensor, controller], name="My Loop")
ugf, margin = lm.get_margin(
    loop.Gf(f=f), f, deg=True, unwrap_phase=True, interpolate=True
)
print(f"Unity-gain frequency = {ugf:.4e} Hz")
print(f"Phase margin = {margin:.4f} deg")
```

`loop.Gf(f)` is the open-loop response, a complex array with the same length as `f`. `get_margin` returns the unity-gain frequency in hertz and the phase margin in degrees. On this grid the printout is `1.3792e+06` Hz and `71.6968` degrees. The integrator was matched to the proportional term at 100 kHz; the plant and the sensor move the loop unity-gain frequency away from that corner.

`loop.bode_plot(f, which="G", dB=True)` draws magnitude and phase of that same response. Phase on that plot is in degrees.

## Reference

The [reference](reference/index.md) records each public constructor, what the arguments mean, what shape comes back, and which errors the code raises. The [migration guide](migration.md) lists each breaking change from 1.x to 2.0. The [deprecations](deprecations.md) page records the 1.1 warnings that named those changes.

[Repository](https://github.com/mdovale/LoopKit) · [PyPI](https://pypi.org/project/loopkit/)
