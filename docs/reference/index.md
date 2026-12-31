# LoopKit reference

These notes describe the behavior in `loopkit/` and the tests that lock it. The public classes are available from the package and from their submodules:

```python
from loopkit import Component, LOOP, NoiseBudget, NoiseSource
from loopkit.components import PIControllerComponent
from loopkit.loops import PLL, LaserLock, MultiRateLaserLock, MokuLaserLock, NPROLaserLock
import loopkit.loopmath as lm
```

The breaking changes from 1.x to 2.0 are listed in the [migration guide](../migration.md). The 1.1 warnings that named those changes are listed in [Deprecations](../deprecations.md).

`import loopkit` also installs the old module paths `loopkit.pll`, `loopkit.mokulaserlock`, and `loopkit.nprolaserlock`. Those names are the modules under `loopkit.loops`.

Frequency responses are complex arrays evaluated at frequencies in hertz. Coefficients of a discrete transfer function are highest power of `z` first, the python-control convention. A one-sample delay is numerator `[1]` and denominator `[1, -1]` only when the denominator is length 2; a delay of `n` samples is numerator `[1]` and a denominator of length `n + 1` whose first entry is 1 and whose remaining entries are 0.

## Goal

Give a caller one place to see what each public object computes, in which units, and which module owns the formula.

## Scope

In:

- `Component` and `LOOP`, and the frequency-domain product `G`, `H`, and `E`
- `NoiseSource` and `NoiseBudget`
- the blocks exported by `loopkit.components`
- `PLL`, `LaserLock`, `MultiRateLaserLock`, `MokuLaserLock`, `NPROLaserLock`, `LaserLockPZT`, and `LaserLockTemp`
- loop math, dimensions, DSP helpers, sweeps, and vector fitting

Out:

- names that start with `_`
- the notebooks under `notebooks/`, which stay in the repository and are not pages of this site

## Behavior and conventions

Open-loop `G` is the product of the components in insertion order. There is no separate feedback list. `H` and `E` assume unity feedback:

- `H = G / (1 + G)`
- `E = 1 / (1 + G)`

`loop.Gf`, `loop.Hf`, and `loop.Ef` are callables. Pass `f=` in hertz. Several controller gains are stored as log2 exponents at construction (`gain = 2**exponent`) and the property afterwards returns the linear gain. The pages for those classes say which form each argument uses.

`block_diagram` needs PyMuPDF, IPython, and `pytikz`. The other calls in these notes need only the install dependencies: NumPy, SciPy, Matplotlib, tqdm, python-control, SymPy, and joblib.

## Key files

| Area | Note | Module |
|------|------|--------|
| Transfer-function block | [component.md](component.md) | `loopkit/component.py` |
| Measured frequency response | [frd.md](frd.md) | `loopkit/components/frd.py` |
| Loop graph, Bode, noise | [loop.md](loop.md) | `loopkit/loop.py` |
| Multi-source noise budget | [budget.md](budget.md) | `loopkit/budget.py` |
| IIR low-pass and SOS filters | [filters.md](filters.md) | `loopkit/components/filters.py` |
| PI, PII, Moku PID | [controllers.md](controllers.md) | `loopkit/components/controllers.py` |
| Gain, bit shift, pipeline delay | [gains-and-delay.md](gains-and-delay.md) | `loopkit/components/gains.py`, `loopkit/components/delay.py` |
| Downsample and rate change | [rate.md](rate.md) | `loopkit/components/rate.py` |
| Actuator, accumulator, lead-lag | [actuators.md](actuators.md) | `loopkit/components/actuators.py` |
| Phase detector, accumulator, LUT | [pll-components.md](pll-components.md) | `loopkit/components/pll_components.py` |
| Digital PLL | [pll.md](pll.md) | `loopkit/loops/pll.py` |
| Laser locks | [laser-locks.md](laser-locks.md) | `loopkit/loops/` |
| Margins, extrapolation, gain conversion | [loopmath.md](loopmath.md) | `loopkit/loopmath.py` |
| Symbolic units | [dimension.md](dimension.md) | `loopkit/dimension.py` |
| RMS, crop, nearest index | [dsp.md](dsp.md) | `loopkit/dsp.py` |
| Sweeps and delay fit | [simulation.md](simulation.md) | `loopkit/simulation.py` |
| Sweep figures and Matplotlib defaults | [plotting.md](plotting.md) | `loopkit/plots.py` |
| Rational fit of `F(s)` | [vector-fitting.md](vector-fitting.md) | `loopkit/vectfit3.py` |
| Transfer-function strings and op-amps | [utilities.md](utilities.md) | `loopkit/utils.py`, `loopkit/components/_opamp.py` |
