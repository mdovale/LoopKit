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

from typing import Any, Optional, Tuple

import numpy as np
from numpy.typing import ArrayLike, NDArray

from loopkit.component import Component
from loopkit.dimension import Dimension

from ._validation import _validate_positive, _validate_str_non_empty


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

    Attributes
    ----------
    f : ndarray
        Sample frequencies in hertz.
    response : ndarray
        Complex response at `f`.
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
    ) -> None:
        name_s = _validate_str_non_empty("name", name)
        sps_f = _validate_positive("sps", sps)
        if unit is None:
            unit = Dimension(dimensionless=True)
        elif not isinstance(unit, Dimension):
            raise TypeError(f"unit must be a Dimension, got {type(unit).__name__}")

        f_hz, h = validate_frd_arrays(f, response)

        self.name = name_s
        self.sps = sps_f
        self.unit = unit
        self.f = f_hz
        self.response = h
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
