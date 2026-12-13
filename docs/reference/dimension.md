# Dimension

`Dimension` is a symbolic unit: a bag of numerator strings and a bag of denominator strings. It does not convert meters to feet. `Component.unit` carries one, and `LOOP.noise_propagation_asd` multiplies the noise unit by the path unit.

```python
from loopkit.dimension import Dimension
```

## Goal

Cancel matching unit tokens when components are multiplied, and print the result.

## Scope

In: `Dimension` in `loopkit/dimension.py`.

Out: a unit system with prefixes or SI conversion. Tokens are compared as strings.

## Behavior and conventions

```python
Dimension(numes=None, denos=None, dimensionless=False)
```

`numes` and `denos` are iterables of strings. A non-string token raises `TypeError`. `dimensionless=True` ignores both lists and stores empty tuples. Common tokens are cancelled. `numes` and `denos` are read-only tuples.

`a * b` returns a new dimension with both numerators and both denominators, after cancellation. `a / b` multiplies by the reciprocal. `__mul__` does not check the type of `other`; it reads `other.numes` and `other.denos`. Equality ignores order. The hash matches that equality.

`unit_string()` joins tokens with `*`. Both sides present gives `num/den`. Numerator only gives the numerator. Denominator only gives `1/den`. Dimensionless gives `""`. `show()` prints `[` + that string + `]`. `repr` is `Dimension('m/s')` or `Dimension(dimensionless=True)`.

## Example

```python
from loopkit.dimension import Dimension

speed = Dimension(["m"], ["s"])
per_volt = Dimension(["Hz"], ["V"])
print(speed.unit_string())
print((speed / speed).unit_string())
print(per_volt.unit_string())
print(Dimension(dimensionless=True) == Dimension(["m"], ["m"]))
```

The prints are `m/s`, an empty string, and `Hz/V`. The comparison is `True` because `m` cancels.

## Key files

- `loopkit/dimension.py`
- `tests/test_dimension.py`
