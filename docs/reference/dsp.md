# DSP helpers

Small array helpers used by the margin, the group delay, and the noise RMS. They are public in `loopkit.dsp`.

```python
from loopkit.dsp import crop_data, index_of_the_nearest, integral_rms, nan_checker
```

## Goal

Crop a spectrum, find a nearest sample, drop NaNs, and integrate an amplitude spectral density to an RMS.

## Scope

In: the four functions in `loopkit/dsp.py`.

Out: filtering and resampling. Those are components.

## Behavior and conventions

`index_of_the_nearest(data, value)` returns the index of the smallest absolute difference. An empty array raises `ValueError`. Ties go to the first minimum, which is what `numpy.argmin` returns.

`crop_data(x, y, xmin, xmax)` keeps samples with `xmin <= x <= xmax`. `x` and `y` must have the same length. `xmin > xmax` raises `ValueError`. The return is a pair of copies.

`nan_checker(x)` returns `(x_without_nans, mask)`. `mask` is true where the original sample was NaN and has the same length as `x`. An integer array cannot hold NaN, so the mask is all false and the array is returned unchanged. A NaN logs a warning. A value that cannot become a numeric array raises from NumPy; the docstring also names `TypeError`.

`integral_rms(fourier_freq, asd, pass_band=None)` returns

```
sqrt( cumulative_trapezoid(asd**2, f, initial=0)[-1] )
```

`fourier_freq` is in hertz. `asd` is a one-sided amplitude spectral density, one sample per frequency, same length. The RMS has the unit of `asd * sqrt(Hz)`. `pass_band=None` uses the whole array. Otherwise it is `(f_min, f_max)` with `f_min <= f_max`. The integrated interval is the overlap of that band with the frequencies present. No overlap, or a single sample, returns `0.0`. A bad length or a reversed band raises `ValueError`.

## Example

```python
import numpy as np
from loopkit.dsp import crop_data, index_of_the_nearest, integral_rms, nan_checker

f = np.array([0.0, 1.0, 2.0, 3.0])
asd = np.array([1.0, 1.0, 1.0, 1.0])
print(index_of_the_nearest(f, 1.2))
print(crop_data(f, asd, 1.0, 2.0))
print(integral_rms(f, asd, (1.0, 2.0)))
cleaned, mask = nan_checker(np.array([1.0, np.nan, 2.0]))
print(cleaned, mask)
```

The nearest index is `1`. The crop is the samples at 1 Hz and 2 Hz. The RMS on that 1 Hz-wide band of ASD 1 is `1.0`. `cleaned` is `[1, 2]` and `mask` is `[False, True, False]`.

## Key files

- `loopkit/dsp.py`
- `tests/test_dsp.py`
