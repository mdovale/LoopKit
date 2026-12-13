# Utilities

Two helpers sit beside the transfer-function objects: the string normalizer `Component` uses before SymPy, and the op-amp parameter catalog the NPRO analog path reads.

```python
from loopkit.utils import normalize_tf_string
from loopkit.components import OpAmp_dict, set_opamp_parameters
```

## Goal

Make a hand-written transfer-function string parse, and package a gain-bandwidth product into the four numbers an analog model needs.

## Scope

In: `normalize_tf_string` in `loopkit/utils.py`, and `set_opamp_parameters` plus `OpAmp_dict` in `loopkit/components/_opamp.py`. Both names are exported from `loopkit.components`.

Out: building the op-amp circuit. `NPROLaserLock` only uses `OpAmp_dict[name]["GBP"]` as a cutoff.

## Behavior and conventions

### normalize_tf_string

```python
normalize_tf_string(tf_str, debug=False) -> str
```

A non-string raises `TypeError`. An empty string raises `ValueError`. `debug` must be a bool.

The function protects tokens that look like scientific notation (`1e-05`), inserts `*` between juxtaposed numbers and names (`2z` becomes `2*z`), turns `^` into `**`, and writes the protected numbers back as decimal floats from `format(float(raw), ".16f")`. `debug=True` logs the three stages with the module logger. `Component` calls this with `debug=False` before `sympy.parse_expr`.

### set_opamp_parameters

```python
set_opamp_parameters(gbp, aol, ccm, cdiff, *, db=True) -> Mapping
```

`gbp` is the gain-bandwidth product in hertz and must be positive. `aol` is the DC open-loop gain, in dB when `db=True` (the default) and linear when `db=False`. It must be positive, and the linear value must be greater than 1. `ccm` and `cdiff` are capacitances in farads and must be ≥ 0. A non-numeric argument raises `TypeError`. A bad range raises `ValueError`.

The return is a read-only mapping:

| Key | Value |
|-----|--------|
| `GBP` | `gbp` in hertz |
| `AOL` | linear open-loop gain (`10**(aol/20)` when `db=True`) |
| `omegaA` | `2π GBP / (AOL - 1)` in rad/s |
| `Ccm` | common-mode capacitance in farads |
| `Cdiff` | differential capacitance in farads |

The implementation cites TI application note SBOA122.

### OpAmp_dict

A read-only mapping of two devices, each built by `set_opamp_parameters`:

| Name | Arguments |
|------|-----------|
| `LMH6624` | `gbp=1.5e9`, `aol=81` dB, `ccm=0.9e-12`, `cdiff=2.0e-12` |
| `OP27` | `gbp=8e6`, `aol=1.8e6` linear (`db=False`), `ccm=8e-12`, `cdiff=8e-12` |

`NPROLaserLock(..., OPpzt="LMH6624")` reads `GBP` and sets an extra actuator cutoff to `GBP / Kc_pzt` hertz.

## Example

```python
from loopkit.components import OpAmp_dict, set_opamp_parameters
from loopkit.utils import normalize_tf_string

print(normalize_tf_string("2z / (1 - z**-1)"))
amp = set_opamp_parameters(gbp=1e6, aol=100.0, ccm=1e-12, cdiff=2e-12, db=True)
print(amp["GBP"], amp["AOL"], amp["omegaA"])
print(OpAmp_dict["OP27"]["GBP"], OpAmp_dict["LMH6624"]["AOL"])
```

The normalized string is `2*z / (1 - z**-1)`. `amp["AOL"]` is `10**(100/20) = 1e5`. `OP27` `GBP` is `8e6`. `LMH6624` `AOL` is the linear gain corresponding to 81 dB.

## Key files

- `loopkit/utils.py`
- `loopkit/components/_opamp.py`
- `tests/test_component.py`
