# Migrating from 1.x to 2.0

LoopKit 2.0 changes four 1.x defaults and removes one leftover sweep helper. Submodule imports, the `loopkit.pll` aliases, and the ready-made loop constructors keep working. The 1.1 deprecation warnings named these changes; 2.0 applies them.

Each section below states what changed, why, a before-and-after snippet, and how to keep the 1.x result.

## Controller `gain_scale` defaults to `"linear"`

`PIControllerComponent`, `DoubleIntegratorComponent`, and `PIIControllerComponent` treated omitted `gain_scale` as `"log2"` in 1.x. A constructor argument `g` meant a linear gain of `2**g`. In 2.0 the default is `"linear"`: the same argument is the gain itself. Omitting `gain_scale` raises no warning.

The log2 default matched the bit-shift gains used by `PLL`. Direct linear gains are the usual form outside that hardware mapping, and `MultiRateLaserLock` already passed `gain_scale="linear"`. Making linear the default removes a silent factor of `2**g` when a caller meant a plain gain.

1.x, with the implicit log2 interpretation:

```python
from loopkit.components import PIControllerComponent

# 1.x: Kp=3 and Ki=1 meant linear gains 8 and 2
pi = PIControllerComponent("PI", sps, Kp=3, Ki=1)
```

2.0, same numbers, linear gains:

```python
from loopkit.components import PIControllerComponent

# 2.0 default: Kp and Ki are linear gains
pi = PIControllerComponent("PI", sps, Kp=8, Ki=2)
```

Keep the 1.x interpretation by passing `gain_scale="log2"`:

```python
from loopkit.components import (
    PIControllerComponent,
    DoubleIntegratorComponent,
    PIIControllerComponent,
)

pi = PIControllerComponent("PI", sps, Kp=3, Ki=1, gain_scale="log2")
ii = DoubleIntegratorComponent(
    "II", sps, Ki=-15, Kii=-20, extrapolate=(False, 1e2), gain_scale="log2"
)
pii = PIIControllerComponent(
    "PII", sps, Kp=3, Ki=1, Kii=-4, gain_scale="log2"
)
```

`gain_for_crossover_frequency` and `db_to_log2_gain` still return log2 exponents. Pass those values with `gain_scale="log2"`, as the quickstart notebook does:

```python
import loopkit.loopmath as lm
from loopkit.components import PIControllerComponent

p_log2 = lm.db_to_log2_gain(15)
i_log2 = lm.gain_for_crossover_frequency(p_log2, sps, 1e5, kind="I")
controller = PIControllerComponent(
    "Controller", sps=sps, Kp=p_log2, Ki=i_log2, gain_scale="log2"
)
```

The same 1.x call without `gain_scale` appears in the README example. On 2.0 that constructor needs `gain_scale="log2"`, or the log2 exponents rewritten as linear gains.

`PLL` still constructs its PI block with `gain_scale="log2"` and integer bit shifts. `NPROLaserLock` still passes log2 exponents into its double integrators and PI blocks. Those constructors did not change.

## Noise propagation starts at the first component

`LOOP.noise_propagation_asd` and `LOOP.noise_propagation_t` started at the node named `"PD"` when `_from` was omitted. That default fitted a PLL chain, whose first block is the phase detector. A loop whose first component has another name raised, or followed a `"PD"` node that was not the intended start.

In 2.0, omitting `_from` starts at the first component in the loop. The call raises no warning. An empty loop raises `ValueError`.

1.x, implicit `"PD"` start:

```python
propagated, unit, bode, rms = loop.noise_propagation_asd(f, asd)
noise_prop, unit_prop = loop.noise_propagation_t(tau, noise)
```

2.0, the same calls start at the first component:

```python
propagated, unit, bode, rms = loop.noise_propagation_asd(f, asd)
noise_prop, unit_prop = loop.noise_propagation_t(tau, noise)
```

On a `PLL`, the first component is still `"PD"`, so the omitted-`_from` result matches 1.x. On any other loop, pass `_from` for the node you want:

```python
propagated, unit, bode, rms = loop.noise_propagation_asd(
    f, asd, _from="Plant"
)
```

Keep the 1.x PLL start on a loop that has a `"PD"` node:

```python
propagated, unit, bode, rms = loop.noise_propagation_asd(
    f, asd, _from="PD"
)
noise_prop, unit_prop = loop.noise_propagation_t(
    tau, noise, _from="PD"
)
```

Passing `_from="PD"` on a loop with no such node still raises `ValueError`.

## `NPROLaserLock.noise_propagation_asd` honors `_from` and `_to`

In 1.x, `NPROLaserLock.noise_propagation_asd` ignored `_from` and `_to` and always returned the combined closed-loop sensitivity `|1 / (1 + G)|`. Passing either argument warned in 1.1 and still returned that combined result.

In 2.0 those arguments select a path. Omitting both still returns the combined sensitivity. A path whose nodes sit on the PZT loop or the temperature loop matches `LOOP.noise_propagation_asd` on that loop. Nodes that exist on both loops follow the PZT loop. Passing only `_to` uses the inner loop that owns that node. A missing node raises `ValueError`. Nodes that are not on the same inner loop raise `ValueError`.

1.x, path arguments ignored:

```python
# 1.x: _from and _to were ignored; result was always |1/(1+G)|
asd_prop, unit, bode, rms = npro.noise_propagation_asd(
    f, asd, _from="Fpll", _to="pztFcond"
)
```

2.0, the same call follows the PZT path:

```python
asd_prop, unit, bode, rms = npro.noise_propagation_asd(
    f, asd, _from="Fpll", _to="pztFcond"
)
```

Keep the 1.x combined-sensitivity result by omitting both path arguments:

```python
asd_prop, unit, bode, rms = npro.noise_propagation_asd(f, asd)
```

A temperature-loop path uses a node that lives only on that loop, for example `_to="tempFcond"`.

## `old_parameter_sweep_1d` is removed

`old_parameter_sweep_1d` was the earlier one-dimensional sweep. `parameter_sweep_1d` replaced it. The old name warned in 1.1. In 2.0, accessing `loopkit.simulation.old_parameter_sweep_1d` raises `AttributeError`.

1.x:

```python
from loopkit.simulation import old_parameter_sweep_1d

result = old_parameter_sweep_1d(loop, "Gain_gain", [0.5, 1.0, 2.0], f)
```

2.0:

```python
from loopkit.simulation import parameter_sweep_1d

result = parameter_sweep_1d(loop, "Gain_gain", [0.5, 1.0, 2.0], f)
```

`parameter_sweep_1d` takes a loop property name, a sequence of values, and a frequency array. It copies the loop, so the object you pass in is not modified. There is no 2.0 alias for the old name.

## Imports that still work

These 1.x imports are unchanged. 2.0 also exports the public classes from the package itself:

```python
from loopkit.component import Component
from loopkit.loop import LOOP
from loopkit.components import PIControllerComponent
from loopkit.loops import PLL, NPROLaserLock
import loopkit.pll as pll

from loopkit import Component, LOOP, PIControllerComponent, PLL, NPROLaserLock
```

The notebooks in this repository already pass `gain_scale="log2"` wherever they build a PI, double-integrator, or PII block from log2 exponents. They do not call `old_parameter_sweep_1d`, and they do not rely on the old noise-start default.
