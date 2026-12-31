# BSD 3-Clause License
#
# Copyright (c) 2025, Miguel Dovale
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
#
# 1. Redistributions of source code must retain the above copyright notice, this
#    list of conditions and the following disclaimer.
#
# 2. Redistributions in binary form must reproduce the above copyright notice,
#    this list of conditions and the following disclaimer in the documentation
#    and/or other materials provided with the distribution.
#
# 3. Neither the name of the copyright holder nor the names of its
#    contributors may be used to endorse or promote products derived from this
#    software without specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#
"""Frequency-response data as a loop component."""
from __future__ import annotations

from functools import partial
from typing import Any, Dict, Optional, Tuple

import numpy as np
from numpy.typing import ArrayLike, NDArray

from loopkit.component import Component
from loopkit.dimension import Dimension
from loopkit.loopmath import tf_power_extrapolate

from ._validation import (
    _validate_numeric,
    _validate_positive,
    _validate_str_non_empty,
)


def _as_1d_array(name: str, value: ArrayLike) -> NDArray[Any]:
    """Return a 1-D ndarray, raising ValueError on the wrong shape."""
    try:
        array = np.asarray(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a 1-D array, got {value!r}") from exc
    if array.ndim != 1:
        raise ValueError(f"{name} must be a 1-D array, got shape {array.shape}")
    if array.size == 0:
        raise ValueError(f"{name} must not be empty")
    return array


def validate_frd_arrays(
    f: ArrayLike,
    response: ArrayLike,
) -> Tuple[NDArray[np.floating[Any]], NDArray[np.complexfloating[Any, Any]]]:
    """
    Validate measured frequencies and complex response samples.

    Parameters
    ----------
    f : array_like
        Frequencies in hertz. Must be 1-D, finite, strictly positive, and
        strictly increasing.
    response : array_like
        Complex response at each frequency in `f`. Must be 1-D, the same
        length as `f`, and finite.

    Returns
    -------
    f_hz : ndarray
        Frequencies as float64.
    h : ndarray
        Response as complex128.

    Raises
    ------
    ValueError
        If the arrays have the wrong shape, length, or contain invalid values.
    """
    f_raw = _as_1d_array("f", f)
    h_raw = _as_1d_array("response", response)
    if f_raw.shape != h_raw.shape:
        raise ValueError(
            "f and response must have the same length, "
            f"got {f_raw.size} and {h_raw.size}"
        )

    if np.iscomplexobj(f_raw):
        raise ValueError("f must contain real frequencies in hertz")

    try:
        f_hz = np.array(f_raw, dtype=float, copy=True)
    except (TypeError, ValueError) as exc:
        raise ValueError("f must contain real frequencies in hertz") from exc

    try:
        h = np.array(h_raw, dtype=complex, copy=True)
    except (TypeError, ValueError) as exc:
        raise ValueError("response must contain numeric values") from exc

    if not np.all(np.isfinite(f_hz)):
        raise ValueError("f must contain only finite values")
    if not np.all(np.isfinite(h.real) & np.isfinite(h.imag)):
        raise ValueError("response must contain only finite values")
    if not np.all(f_hz > 0.0):
        raise ValueError("f must contain only positive frequencies")
    if f_hz.size > 1 and not np.all(np.diff(f_hz) > 0.0):
        raise ValueError("f must be strictly increasing")
    return f_hz, h


def _validate_interp(interp: Optional[str]) -> Optional[str]:
    """Return the interpolation mode, or None when lookup is sample-only."""
    if interp is None or interp is False:
        return None
    if interp == "log":
        return "log"
    raise ValueError(f"interp must be 'log' or None, got {interp!r}")


def _validate_extrapolate(extrapolate: Optional[str]) -> Optional[str]:
    """Return the extrapolation mode, or None when the band is closed."""
    if extrapolate is None or extrapolate is False:
        return None
    if extrapolate == "power":
        return "power"
    raise ValueError(f"extrapolate must be 'power' or None, got {extrapolate!r}")


def _validate_power(power: float) -> float:
    """Return a finite power-law exponent."""
    value = _validate_numeric("power", power)
    if not np.isfinite(value):
        raise ValueError(f"power must be finite, got {value}")
    return value


def _frequency_preview(values: NDArray[np.floating[Any]]) -> str:
    """Format a short list of frequencies for an error message."""
    preview = ", ".join(f"{value:.6g}" for value in values[:5])
    extra = "" if values.size <= 5 else f", and {values.size - 5} more"
    return f"{preview} Hz{extra}"


def _match_sample_indices(
    sample_f: NDArray[np.floating[Any]],
    query: NDArray[np.floating[Any]],
) -> Tuple[NDArray[np.intp], NDArray[np.bool_]]:
    """Return sample indexes and a mask of exact frequency matches."""
    index = np.searchsorted(sample_f, query)
    in_range = index < sample_f.size
    matched = np.zeros(query.shape, dtype=bool)
    matched[in_range] = sample_f[index[in_range]] == query[in_range]
    return index, matched


def interpolate_frd_log(
    f_samples: NDArray[np.floating[Any]],
    response: NDArray[np.complexfloating[Any, Any]],
    f_query: NDArray[np.floating[Any]],
) -> NDArray[np.complexfloating[Any, Any]]:
    """
    Interpolate magnitude and unwrapped phase on a log-frequency grid.

    Parameters
    ----------
    f_samples : ndarray
        Strictly increasing sample frequencies in hertz.
    response : ndarray
        Complex response at `f_samples`.
    f_query : ndarray
        Query frequencies inside the closed sample band.

    Returns
    -------
    ndarray
        Complex interpolated response at `f_query`.
    """
    if f_samples.size < 2:
        raise ValueError("log interpolation needs at least two sample frequencies")

    log_samples = np.log(f_samples)
    log_query = np.log(f_query)
    magnitude = np.abs(response)
    phase = np.unwrap(np.angle(response))
    if np.all(magnitude > 0.0):
        log_mag = np.interp(log_query, log_samples, np.log(magnitude))
        mag_query = np.exp(log_mag)
    else:
        mag_query = np.interp(log_query, log_samples, magnitude)
    phase_query = np.interp(log_query, log_samples, phase)
    return mag_query * np.exp(1j * phase_query)


def _power_law_side(
    f_query: NDArray[np.floating[Any]],
    f_edge: float,
    h_edge: complex,
    power: float,
    side: str,
) -> NDArray[np.complexfloating[Any, Any]]:
    """Evaluate `tf_power_extrapolate` on one side of a band edge."""
    f_grid = np.unique(np.concatenate([np.atleast_1d(f_query), [f_edge]]))
    h_grid = np.full(f_grid.shape, h_edge, dtype=complex)
    h_ext = tf_power_extrapolate(
        f_grid,
        h_grid,
        f_trans=f_edge,
        power=power,
        side=side,
    )
    index = np.searchsorted(f_grid, f_query)
    return h_ext[index]


def extrapolate_frd_power(
    component: FRDComponent,
    f_query: NDArray[np.floating[Any]],
) -> NDArray[np.complexfloating[Any, Any]]:
    """
    Continue an FRD outside its measured band with a power law.

    The low-frequency tail is anchored on the first sample. The
    high-frequency tail is anchored on the last sample. Both tails use
    `tf_power_extrapolate`.
    """
    f_query = np.asarray(f_query, dtype=float)
    values = np.empty(f_query.shape, dtype=complex)
    f_min = float(component.f[0])
    f_max = float(component.f[-1])
    below = f_query < f_min
    above = f_query > f_max
    if np.any(below):
        values[below] = _power_law_side(
            f_query[below],
            f_min,
            complex(component.response[0]),
            component.power,
            "left",
        )
    if np.any(above):
        values[above] = _power_law_side(
            f_query[above],
            f_max,
            complex(component.response[-1]),
            component.power,
            "right",
        )
    return values


def evaluate_frd(
    f: ArrayLike,
    component: FRDComponent,
) -> NDArray[np.complexfloating[Any, Any]]:
    """
    Return the FRD response at the requested frequencies.

    Exact sample frequencies return the stored complex values. Other
    frequencies inside the measured band are interpolated when
    `component.interp` is `"log"`. Frequencies outside the band follow a
    power law when `component.extrapolate` is `"power"`.

    Parameters
    ----------
    f : array_like
        Query frequencies in hertz.
    component : FRDComponent
        Component that holds the measured samples.

    Returns
    -------
    ndarray
        Complex response at the requested frequencies.

    Raises
    ------
    ValueError
        If a query frequency is not a sample and interpolation is off, or
        if a query lies outside the measured band and extrapolation is off.
    """
    try:
        query = np.asarray(f, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("f must contain real frequencies in hertz") from exc

    scalar = query.ndim == 0
    flat = np.atleast_1d(query).reshape(-1)
    if flat.size == 0:
        raise ValueError("Frequency array must not be empty")
    if not np.all(np.isfinite(flat)):
        raise ValueError("f must contain only finite values")

    index, matched = _match_sample_indices(component.f, flat)
    values = np.empty(flat.shape, dtype=complex)
    if np.any(matched):
        values[matched] = component.response[index[matched]]

    missing = ~matched
    if np.any(missing):
        unmatched = flat[missing]
        if not np.all(unmatched > 0.0):
            raise ValueError("f must contain only positive frequencies")

        f_min = float(component.f[0])
        f_max = float(component.f[-1])
        inside = (unmatched >= f_min) & (unmatched <= f_max)
        outside = ~inside
        missing_index = np.flatnonzero(missing)

        if np.any(inside):
            if component.interp != "log":
                interior = unmatched[inside]
                raise ValueError(
                    f"FRDComponent {component.name!r} is defined only at its "
                    f"sample frequencies. {interior.size} requested "
                    f"frequency(ies) are not samples, including "
                    f"{_frequency_preview(interior)}. Pass interp='log' to "
                    "interpolate between samples, or pass frequencies that "
                    "appear in `f`."
                )
            values[missing_index[inside]] = interpolate_frd_log(
                component.f, component.response, unmatched[inside]
            )

        if np.any(outside):
            exterior = unmatched[outside]
            if component.extrapolate != "power":
                raise ValueError(
                    f"FRDComponent {component.name!r} is measured from "
                    f"{f_min:.6g} Hz to {f_max:.6g} Hz. {exterior.size} "
                    f"requested frequency(ies) lie outside that band, including "
                    f"{_frequency_preview(exterior)}. Extrapolation is off; "
                    "pass extrapolate='power' to continue the response with a "
                    "power law, or query frequencies inside the measured band."
                )
            values[missing_index[outside]] = extrapolate_frd_power(
                component, exterior
            )

    if scalar:
        return values[0]
    return values.reshape(query.shape)


class FRDComponent(Component):
    """
    Loop component defined by measured frequency-response samples.

    Parameters
    ----------
    name : str
        Component name.
    sps : float
        Sample rate in Hz. Must be positive.
    f : array_like
        Sample frequencies in hertz. Must be 1-D, finite, strictly positive,
        and strictly increasing.
    response : array_like
        Complex response at each frequency in `f`.
    unit : Dimension, optional
        Unit of the component. Defaults to dimensionless.
    interp : {"log"} or None, optional
        Interpolation mode. `"log"` (the default) interpolates magnitude
        and unwrapped phase against log frequency. `None` keeps sample-only
        lookup.
    extrapolate : {"power"} or None, optional
        Extrapolation mode. `None` (the default) raises `ValueError` for a
        query outside the measured band. `"power"` continues the response
        with `a * (1j * 2π f)**power`.
    power : float, optional
        Power-law exponent used when `extrapolate="power"`. Defaults to -2.

    Attributes
    ----------
    f : ndarray
        Sample frequencies in hertz.
    response : ndarray
        Complex response at `f`.
    interp : {"log"} or None
        Interpolation mode used by `TF`.
    extrapolate : {"power"} or None
        Extrapolation mode used by `TF`.
    power : float
        Power-law exponent used outside the measured band.
    TE : None
        An FRD has no rational python-control transfer function.
    """

    def __init__(
        self,
        name: str,
        sps: float,
        f: ArrayLike,
        response: ArrayLike,
        unit: Optional[Dimension] = None,
        interp: Optional[str] = "log",
        extrapolate: Optional[str] = None,
        power: float = -2.0,
    ) -> None:
        name_s = _validate_str_non_empty("name", name)
        sps_f = _validate_positive("sps", sps)
        if unit is None:
            unit = Dimension(dimensionless=True)
        elif not isinstance(unit, Dimension):
            raise TypeError(f"unit must be a Dimension, got {type(unit).__name__}")

        f_hz, h = validate_frd_arrays(f, response)
        interp_s = _validate_interp(interp)
        extrapolate_s = _validate_extrapolate(extrapolate)
        power_f = _validate_power(power)

        self.name = name_s
        self.sps = sps_f
        self.unit = unit
        self.f = f_hz
        self.response = h
        self.interp = interp_s
        self.extrapolate = extrapolate_s
        self.power = power_f
        self.nume = None
        self.deno = None
        self.TE = None
        self.TF = None
        self.phase = None
        self.phase_deg = None
        self.mag = None
        self.mag_dB = None
        self.phase_unwrapped = None
        self.phase_deg_unwrapped = None
        self.update()

    def update(self) -> None:
        """Refresh the evaluation callable. An FRD has no rational `TE`."""
        self.nume = None
        self.deno = None
        self.TE = None
        self.TF = partial(evaluate_frd, component=self)
        self._recreate_derived_attrs()

        if getattr(self, "_loop", None) is not None:
            self._loop.update()
            self._loop.notify_callbacks()

    def __deepcopy__(self, memo: Dict[int, Any]) -> FRDComponent:
        new_obj = FRDComponent(
            self.name,
            self.sps,
            f=self.f,
            response=self.response,
            unit=self.unit,
            interp=self.interp,
            extrapolate=self.extrapolate,
            power=self.power,
        )
        if getattr(self, "_loop", None) is not None:
            new_obj._loop = self._loop
        return new_obj
