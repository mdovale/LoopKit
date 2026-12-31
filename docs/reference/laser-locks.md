# Laser locks

Four public loop objects share this page. `LaserLock` and `MokuLaserLock` are heterodyne locks on one nominal rate. `MultiRateLaserLock` is the Simulink-style optical PLL with an ADC rate, a loop rate, and an optional VCO rate. `NPROLaserLock` sums a fast PZT loop and a slow temperature loop. `LaserLockPZT` and `LaserLockTemp` are the two loops inside that sum. They are public because `loopkit.loops` exports them.

```python
from loopkit.loops import (
    LaserLock,
    MokuLaserLock,
    MultiRateLaserLock,
    NPROLaserLock,
    LaserLockPZT,
    LaserLockTemp,
)
```

`import loopkit.mokulaserlock` and `import loopkit.nprolaserlock` are the same modules as `loopkit.loops.mokulaserlock` and `loopkit.loops.nprolaserlock`.

## Goal

Assemble the component chain for each hardware-shaped lock and evaluate it with the `LOOP` frequency response, or, for the NPRO composite, with the sum of the two open-loop gains.

## Scope

In: `loopkit/loops/laserlock.py`, `mokulaserlock.py`, and `nprolaserlock.py`.

Out: designing the analog laser. You pass a `Component` plant, or you accept the discrete default inside `MultiRateLaserLock`.

## LaserLock

```python
LaserLock(
    sps, Plant, Amp_reference, Amp_input, LPF_cutoff, LPF_n, Cshift, Kp_db,
    f_I=None, f_II=None, n_reg=None, sps_mixer=None, nume_mixer=None,
    off=None, f_trans=None,
)
```

`sps` is the servo and delay rate in hertz. `Plant` must be a `Component`. `Amp_reference` and `Amp_input` are positive amplitudes in the mixer formula. `LPF_cutoff` is a positive Butterworth cutoff in hertz, and it must sit below the mixer Nyquist. `LPF_n` is an int ≥ 1. `Cshift` is a non-negative int (right-shift count). `Kp_db` is the servo proportional gain in decibels. `n_reg=None` becomes 0. `sps_mixer=None` uses `sps`.

`nume_mixer=None` uses `(2π * Amp_input * Amp_reference / sps_mixer,)`. The mixer block is that numerator over `[1, -1]`, a scaled accumulator, built at `sps_mixer`.

Servo corners:

- both `f_I` and `f_II` omitted: proportional servo
- `f_I` only: single integrator, `kind="I"`
- both set: I and II, `kind="II"`
- `f_II` only: `gain_for_crossover_frequency` receives `(None, f_II)` and raises

`off` is a sequence of names to skip. Recognized names are `Plant`, `Mixer`, `LPF`, `Gain`, `Servo`, `Delay`. Other strings skip nothing. There is no whitelist error.

Insertion order: `Plant`, `Mixer`, `LPF` (`ButterworthLPFComponent` at `sps_mixer`), `Gain` (`RightBitShiftComponent`), `Servo` (`MokuPIDController` at `sps`, with `Fc_d=None`), `Delay`. The loop `name` stays the `LOOP` default `"Loop"`. The constructor stores `Kp_log2`, and `Ki_log2` / `Kii_log2` when those corners exist.

`MokuLaserLock` is this class with `sps=78e6`, `sps_mixer=78.125e6`, and

```
nume_mixer = [1.25 * 2π * Amp_input * Amp_reference / 78.125e6]
```

The class attributes `MokuLaserLock.SPS` and `MokuLaserLock.SPS_MIXER` are those two rates. The constructor does not take `sps`.

## MultiRateLaserLock

```python
MultiRateLaserLock(
    sps_loop, Amp, Kp, Ki,
    *, sps_adc=None, sos=None, Plant=None, dac_gain=2/2**16, pre_gain=0.1,
    n_reg=1, iir_input_scale=2**-24, iir_output_scale=2**-14,
    vco_sps=None, off=None, name=None,
)
```

`sps_loop` is the loop rate in hertz. `sps_adc` defaults to `sps_loop` and must be ≥ `sps_loop`, with an integer ratio. `Amp` is the phase-detector amplitude. `Kp` and `Ki` are linear PI gains (`gain_scale="linear"`). `n_reg` is a non-negative int. `vco_sps`, when set, must be ≥ `sps_loop` and an integer multiple of it.

`sos` defaults to the six Simulink coefficients

```
[16777216, 33554432, 16777216, 16777216, -33181752, 16408629]
```

`Plant=None` uses the fixed discrete laser in `_default_laser_plant(sps_loop)`: numerator

```
[-52937.5288030121, 59309.27023733428, 52938.33203142742, -59308.466786107]
```

and denominator

```
[1, -2.98154285463868, 2.9631583948738554, -0.9816155352742084]
```

followed by ten zeros. The component name is `"Laser"`.

`off` entries must be in `PD`, `IIR`, `RateTransition`, `Upsample`, `PIII`, `Delay`, `DAC`, `Laser`, `PreGain`, `PA`, `LUT`. Anything else raises `ValueError`.

Order:

1. `PD` at `sps_adc`
2. `IIR` from `IIRFilterComponent.from_sos` at `sps_adc`
3. `RateTransition` from `sps_adc` to `sps_loop`, when the loop is multi-rate
4. `PIII` (`PIControllerComponent`, linear gains) at `sps_loop`
5. `Delay`, `DAC` (`dac_gain`), `Laser`, `PreGain` (`pre_gain`)
6. `Upsample` from `sps_loop` to `vco_sps` when `vco_sps > sps_loop`
7. `PA` and `LUT` at `vco_sps`, or at `sps_loop` when `vco_sps` is omitted

The loop is multi-rate when `sps_adc > sps_loop` or `vco_sps > sps_loop`. In that case `RateTransition` is still inserted even if the ADC rate equals the loop rate (the block is then unity, `M=1`). `multirate` is that flag. `Gf`, `Hf`, and `Ef` multiply each component's `TF`. `Gc.TE`, `Hc.TE`, and `Ec.TE` are placeholders in the multi-rate case; use the callables.

Read-only properties: `sps_adc`, `sps_loop`, `Amp`, `Kp`, `Ki`, `n_reg`, `dac_gain`, `pre_gain`, `off`, `vco_sps`. `name` defaults to `"MultiRateLaserLock"`.

## NPROLaserLock

```python
NPROLaserLock(
    sps, pll, C1, C2, Ki1, Kii1, Kp2, Ki2, Kdac,
    Kc_pzt, Fc_pzt, Ka_pzt, Fa_pzt,
    Kc_temp, Fc_temp, Ka_temp, Fa_temp,
    Nreg1, OPpzt=None, OPtemp=None, mode="frequency",
    extrapolate=None, off=None,
)
```

This object is not a `LOOP`. It builds `self.pzt` (`LaserLockPZT`) and `self.temp` (`LaserLockTemp`) and sets `self.Gf` to the sum of their open-loop callables.

`pll` must provide `point_to_point_component` (a `PLL` does). `TypeError` if it does not. `mode` is `"frequency"` or `"phase"`.

- `"phase"`: the shared sensor is the closed point-to-point from `"PD"` to `"PD"`, which is the PLL's `H`.
- `"frequency"`: the sensor is the closed path from `"PD"` up to but not including `"PA"`. If `extrapolate["Fpll"][0]` is true, that sensor's `TF` is power-law extrapolated below `Fpll[1]` with exponent `Fpll[2]`.

The sensor is renamed `"Fpll"`. `sps` is in hertz. `C1` and `C2` are non-negative int right-shift counts. `Ki1`, `Kii1`, `Kdac`, and every `K*` / `F*` actuator number must be positive. `Kp2` must be ≥ 0. `Ki2` must be positive. `Ki1` and `Kii1` are log2 exponents for `DoubleIntegratorComponent`. `Kp2` and `Ki2` are log2 exponents for `PIControllerComponent`. `Nreg1` is a non-negative int.

`extrapolate=None` uses

```python
{"Fpll": (False, 1e2, 1.0), "p_II1": (False, 1e2), "t_II1": (False, 1e2)}
```

`Fpll` is `(enable, f_trans_Hz, power)`. `p_II1` and `t_II1` are `(enable, f_trans_Hz)` for the two double integrators. Missing keys are filled from those defaults. A present `Fpll` entry must have length 3 and the others length 2.

`off=None` becomes `(None,)`, which excludes nothing. Names that skip a block: `Fgain1`, `Fctrl1` (PZT loop only; the temperature loop always inserts `Fctrl1`), `Kdac`, `pztFcond`, `pztFplant`, `Fnu2phi`, `DSP`, `Fgain2`, `Fctrl2`, `tempFcond`, `tempFplant`.

`OPpzt` and `OPtemp`, when not `None`, must be keys of `OpAmp_dict` (`"LMH6624"` or `"OP27"`). The code adds an extra actuator of gain 1 whose cutoff is `GBP / Kc` in hertz.

PZT order: `Fpll`, `Fgain1`, `Fctrl1`, `Kdac`, `pztFcond`, optional `pztFop`, `Fplant` (unit `Hz/V`), `Fnu2phi`, `DSP`.

Temperature order: `Fpll`, `Fgain1`, `Fctrl1`, `Fgain2`, `Fctrl2`, `Kdac`, `tempFcond`, optional `tempFop`, `tempFplant` (unit `Hz/V`), `Fnu2phi`, `DSP`.

Shared component objects are copied across the two loops through callbacks, and `Gf` is rebuilt when either side changes.

`noise_propagation_asd(f, asd, unit=None, ...)` multiplies `asd` by `|1 / (1 + Gf(f))|` when `_from` and `_to` are omitted. That combined sensitivity is evaluated through `NoiseBudget` on a one-block view of the summed gain. The return is `(asd_prop, unit, bode, rms)`. `unit` defaults to dimensionless and is returned unchanged. `bode["phase"]` is in radians. `rms` integrates over `(0, inf)`. Passing `_from` or `_to` selects that path on the PZT loop or the temperature loop and matches `LOOP.noise_propagation_asd` on that loop. Those path spectra also go through `NoiseBudget` on the inner loop. Nodes that exist on both loops follow the PZT loop. See [Deprecations](../deprecations.md) and [Noise budget](budget.md).

## Example

```python
import numpy as np
from loopkit.component import Component
from loopkit.loops import LaserLock, MultiRateLaserLock, NPROLaserLock, PLL

sps = 1e6
pole = 2 * np.pi * 1e4  # rad/s
plant = Component("Plant", sps, tf=f"1/(s/{pole} + 1)", domain="s")
lock = LaserLock(
    sps, plant, Amp_reference=0.5, Amp_input=0.2,
    LPF_cutoff=2e4, LPF_n=2, Cshift=2, Kp_db=0.0, f_I=1e3, n_reg=4,
)
f = np.logspace(1, 5, 500)
print(list(lock.components_dict), lock.Gf(f=f).shape)

optical = MultiRateLaserLock(sps_loop=20e6, Amp=0.5, Kp=5000.0, Ki=4000.0, sps_adc=40e6)
print(optical.multirate, list(optical.components_dict))
print(optical.Gf(f=np.logspace(2, 6, 200)).shape)

pll = PLL(sps=1e6, Amp=0.5, Cshift=2, Klf=4.0, Kp=3, Ki=1, n_reg=4, twostages=False)
npro = NPROLaserLock(
    sps=1e6, pll=pll, C1=2, C2=3, Ki1=1.0, Kii1=1.0, Kp2=1.0, Ki2=1.0,
    Kdac=1.0, Kc_pzt=2.0, Fc_pzt=1e4, Ka_pzt=1e6, Fa_pzt=1e4,
    Kc_temp=2.0, Fc_temp=1.0, Ka_temp=1e3, Fa_temp=1.0, Nreg1=2,
)
print(npro.Gf(f=np.logspace(0, 4, 200)).shape)
print(list(npro.pzt.components_dict))
```

`lock.Gf` has shape `(500,)`. `optical.multirate` is true and the name list includes `RateTransition`. `npro.Gf` has shape `(200,)`.

## Key files

- `loopkit/loops/laserlock.py`
- `loopkit/loops/mokulaserlock.py`
- `loopkit/loops/nprolaserlock.py`
- `tests/test_multirate_laserlock.py`
- `tests/test_loop.py`
