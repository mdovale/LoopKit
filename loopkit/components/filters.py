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
# This software may be subject to U.S. export control laws. By accepting this
# software, the user agrees to comply with all applicable U.S. export laws and
# regulations. User has the responsibility to obtain export licenses, or other
# export authority as may be required before exporting this software to
# foreign countries or providing access to foreign persons.
#
"""Low-pass filter components for control loops."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

import numpy as np
from numpy.typing import ArrayLike
from scipy.signal import butter

from loopkit.component import Component
from loopkit.dimension import Dimension

from ._validation import (
    _validate_int_positive,
    _validate_numeric,
    _validate_positive,
    _validate_str_non_empty,
)


class LPFComponent(Component):
    """
    Low pass filter component (first-order or cascaded first-order IIR).

    Models a low-pass IIR filter with tunable gain. Higher-order filters can be
    simulated by cascading multiple identical first-order sections.

    Parameters
    ----------
    name : str
        Name of the component.
    sps : float
        Sample rate in Hz. Must be positive.
    Klf : float
        Log2 representation of loop gain (gain = 2^-Klf).
    n : int, optional
        Number of cascaded first-order sections (default is 1). Must be >= 1.

    Attributes
    ----------
    Klf : float
        Filter gain as 2^-Klf.
    n : int
        Filter order (number of cascaded stages).
    """

    def __init__(
        self,
        name: str,
        sps: float,
        Klf: float,
        n: int = 1,
    ) -> None:
        name_s = _validate_str_non_empty("name", name)
        sps_f = _validate_positive("sps", sps)
        self._n = _validate_int_positive("n", n)
        klf_exp = _validate_numeric("Klf", Klf)
        self._Klf = 2.0 ** float(-klf_exp)

        num = np.array([self._Klf]) ** self._n
        den = np.poly1d([1.0, -(1.0 - self._Klf)]) ** self._n
        super().__init__(
            name_s, sps_f, num, den.coeffs, unit=Dimension(dimensionless=True)
        )
        self.properties = {
            "Klf": (lambda: self.Klf, lambda v: setattr(self, "Klf", v)),
            "n": (lambda: self.n, lambda v: setattr(self, "n", v)),
        }

    @property
    def n(self) -> int:
        """Number of cascaded first-order sections."""
        return self._n

    @n.setter
    def n(self, value: int) -> None:
        self._n = _validate_int_positive("n", value)
        self.update_component()

    def __deepcopy__(self, memo: Dict[int, Any]) -> LPFComponent:
        new_obj = LPFComponent.__new__(LPFComponent)
        new_obj.__init__(self.name, self.sps, -np.log2(self._Klf), self._n)
        if getattr(self, "_loop", None) is not None:
            new_obj._loop = self._loop
        return new_obj

    @property
    def Klf(self) -> float:
        """Filter gain (2^-Klf)."""
        return self._Klf

    @Klf.setter
    def Klf(self, value: float) -> None:
        self._Klf = 2.0 ** float(-_validate_numeric("Klf", value))
        self.update_component()

    def update_component(self) -> None:
        num = np.array([self._Klf]) ** self._n
        den = np.poly1d([1.0, -(1.0 - self._Klf)]) ** self._n
        super().__init__(
            self.name, self.sps, num, den.coeffs,
            unit=Dimension(dimensionless=True)
        )


class ButterworthLPFComponent(Component):
    """
    Digital Butterworth low-pass filter component (n-th order IIR).

    Uses scipy's butter() design to produce a maximally flat low-pass filter.

    Parameters
    ----------
    name : str
        Name of the component.
    sps : float
        Sample rate in Hz. Must be positive.
    f_c : float
        -3 dB cutoff frequency in Hz. Must be positive and < Nyquist (sps/2).
    order : int, optional
        Filter order (default: 1). Must be >= 1.

    Attributes
    ----------
    f_c : float
        Cutoff frequency in Hz.
    order : int
        Filter order.
    """

    def __init__(
        self,
        name: str,
        sps: float,
        f_c: float,
        order: int = 1,
    ) -> None:
        name_s = _validate_str_non_empty("name", name)
        sps_f = _validate_positive("sps", sps)
        self._f_c = _validate_positive("f_c", f_c)
        self._order = _validate_int_positive("order", order)

        nyquist = 0.5 * sps_f
        if self._f_c >= nyquist:
            raise ValueError(
                f"f_c must be < Nyquist (sps/2 = {nyquist} Hz), got {self._f_c}"
            )

        norm_cutoff = self._f_c / nyquist
        b, a = butter(
            N=self._order, Wn=norm_cutoff, btype="low", analog=False
        )

        super().__init__(
            name=name_s,
            sps=sps_f,
            nume=b,
            deno=a,
            unit=Dimension(dimensionless=True),
        )

        self.properties = {
            "f_c": (lambda: self.f_c, self._set_fc),
            "order": (lambda: self.order, self._set_order),
        }

    @property
    def f_c(self) -> float:
        """Cutoff frequency in Hz."""
        return self._f_c

    @property
    def order(self) -> int:
        """Filter order."""
        return self._order

    def _set_fc(self, f_c: float) -> None:
        f_c_f = _validate_positive("f_c", f_c)
        nyquist = 0.5 * self.sps
        if f_c_f >= nyquist:
            raise ValueError(
                f"f_c must be < Nyquist (sps/2 = {nyquist} Hz), got {f_c_f}"
            )
        self._f_c = f_c_f
        self._update_tf()

    def _set_order(self, order: int) -> None:
        self._order = _validate_int_positive("order", order)
        self._update_tf()

    def _update_tf(self) -> None:
        norm_cutoff = self._f_c / (0.5 * self.sps)
        b, a = butter(
            N=self._order, Wn=norm_cutoff, btype="low", analog=False
        )
        self.nume = np.atleast_1d(b)
        self.deno = np.atleast_1d(a)


class TwoStageLPFComponent(Component):
    """
    Cascaded low pass filter with two identical first-order stages.

    Parameters
    ----------
    name : str
        Component name.
    sps : float
        Sample rate in Hz. Must be positive.
    Klf : float
        Log2 representation of gain.

    Attributes
    ----------
    Klf : float
        Effective loop filter gain (applied twice in series).
    """

    def __init__(self, name: str, sps: float, Klf: float) -> None:
        name_s = _validate_str_non_empty("name", name)
        sps_f = _validate_positive("sps", sps)
        klf_exp = _validate_numeric("Klf", Klf)
        self._Klf = 2.0 ** float(-klf_exp)

        num = np.array([self._Klf])
        den = np.array([1.0, -(1.0 - self._Klf)])
        unit = Dimension(dimensionless=True)
        lf = Component(
            "LPF", sps_f, num, den, unit=unit
        )
        lf = lf * lf

        super().__init__(name_s, sps_f, lf.nume, lf.deno, unit=lf.unit)
        self.TE = lf.TE
        self.TE.name = name_s
        self.TF = lf.TF
        self.properties = {
            "Klf": (lambda: self.Klf, lambda v: setattr(self, "Klf", v)),
        }

    def __deepcopy__(self, memo: Dict[int, Any]) -> TwoStageLPFComponent:
        new_obj = TwoStageLPFComponent.__new__(TwoStageLPFComponent)
        new_obj.__init__(self.name, self.sps, -np.log2(self._Klf))
        if getattr(self, "_loop", None) is not None:
            new_obj._loop = self._loop
        return new_obj

    @property
    def Klf(self) -> float:
        """Filter gain (2^-Klf)."""
        return self._Klf

    @Klf.setter
    def Klf(self, value: float) -> None:
        self._Klf = 2.0 ** float(-_validate_numeric("Klf", value))
        self.update_component()

    def update_component(self) -> None:
        num = np.array([self._Klf])
        den = np.array([1.0, -(1.0 - self._Klf)])
        unit = Dimension(dimensionless=True)
        lf = Component("LPF", self.sps, num, den, unit=unit)
        lf = lf * lf
        super().__init__(self.name, self.sps, lf.nume, lf.deno, unit=lf.unit)
        self.TE = lf.TE
        self.TE.name = self.name
        self.TF = lf.TF


def iir_from_sos(
    sos: ArrayLike,
    input_scale: float = 1.0,
    output_scale: float = 1.0,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Convert SOS format [b0, b1, b2, a0, a1, a2] to (nume, deno) with scaling.

    Supports fixed-point DSP implementations (e.g. Simulink-style integer-scaled
    coefficients like sosScaled26). For a single second-order section, the format
    is [b0, b1, b2, a0, a1, a2]. The returned nume and deno are normalized so
    deno[0] = 1, and the numerator is scaled by input_scale * output_scale.

    Parameters
    ----------
    sos : array_like
        Second-order section coefficients [b0, b1, b2, a0, a1, a2].
    input_scale : float, optional
        Input scaling factor (e.g. 2^-24). Default 1.0.
    output_scale : float, optional
        Output scaling factor (e.g. 2^-14). Default 1.0.

    Returns
    -------
    nume : ndarray
        Numerator coefficients [b0, b1, b2] (normalized, scaled).
    deno : ndarray
        Denominator coefficients [1, a1, a2] (a0=1 convention).

    Examples
    --------
    >>> sos = [16777216, 33554432, 16777216, 16777216, -33181752, 16408629]
    >>> nume, deno = iir_from_sos(sos, input_scale=2**-24, output_scale=2**-14)
    """
    sos_arr = np.atleast_1d(np.asarray(sos, dtype=float))
    if sos_arr.size < 6:
        raise ValueError("sos must have at least 6 elements [b0,b1,b2,a0,a1,a2]")
    b0, b1, b2, a0, a1, a2 = sos_arr[:6]
    if a0 == 0:
        raise ValueError("sos a0 (denominator leading coefficient) must be non-zero")
    scale = float(input_scale) * float(output_scale)
    nume = np.array([b0 / a0, b1 / a0, b2 / a0]) * scale
    deno = np.array([1.0, a1 / a0, a2 / a0])
    return nume, deno


_ROUNDING_MODES = ("nearest", "floor", "trunc")
_MAX_WORD_LENGTH = 64


def _validate_word_length(word_length: int) -> int:
    if isinstance(word_length, bool) or not isinstance(word_length, (int, np.integer)):
        raise TypeError(
            f"word_length must be int, got {type(word_length).__name__}"
        )
    value = int(word_length)
    if value < 2 or value > _MAX_WORD_LENGTH:
        raise ValueError(
            f"word_length must be in [2, {_MAX_WORD_LENGTH}], got {value}"
        )
    return value


def _validate_fractional_bits(fractional_bits: int, word_length: int) -> int:
    if isinstance(fractional_bits, bool) or not isinstance(
        fractional_bits, (int, np.integer)
    ):
        raise TypeError(
            "fractional_bits must be int, got "
            f"{type(fractional_bits).__name__}"
        )
    value = int(fractional_bits)
    if value < 0 or value > word_length - 1:
        raise ValueError(
            "fractional_bits must be in "
            f"[0, word_length-1={word_length - 1}], got {value}"
        )
    return value


def _validate_rounding(rounding: str) -> str:
    if not isinstance(rounding, str):
        raise TypeError(f"rounding must be str, got {type(rounding).__name__}")
    if rounding not in _ROUNDING_MODES:
        raise ValueError(
            "rounding must be one of "
            f"{_ROUNDING_MODES}, got {rounding!r}"
        )
    return rounding


def _fixed_point_codes(
    values: np.ndarray,
    fractional_bits: int,
    rounding: str,
) -> np.ndarray:
    scale = float(2 ** fractional_bits)
    scaled = values * scale
    if rounding == "nearest":
        # Half-way cases round away from zero.
        codes = np.copysign(np.floor(np.abs(scaled) + 0.5), scaled)
    elif rounding == "floor":
        codes = np.floor(scaled)
    else:
        codes = np.trunc(scaled)
    return codes


def quantize_fixed_point(
    values: ArrayLike,
    word_length: int,
    fractional_bits: int,
    rounding: str = "nearest",
) -> np.ndarray:
    """
    Quantize real values onto a signed two's-complement fixed-point grid.

    The format is Qm.n with ``word_length`` bits in total, one sign bit, and
    ``fractional_bits`` bits after the binary point. The integer magnitude
    width is ``word_length - 1 - fractional_bits``. The least significant bit
    is ``2**(-fractional_bits)``. Representable values run from
    ``-2**(word_length-1-fractional_bits)`` to
    ``(2**(word_length-1)-1) * 2**(-fractional_bits)``.

    Parameters
    ----------
    values : array_like
        Real coefficients or samples to quantize.
    word_length : int
        Total bits, including the sign bit. Must be in ``[2, 64]``.
    fractional_bits : int
        Bits to the right of the binary point. Must be in
        ``[0, word_length-1]``.
    rounding : {"nearest", "floor", "trunc"}, optional
        ``nearest`` rounds half away from zero. ``floor`` rounds toward
        -inf. ``trunc`` rounds toward zero. Default ``nearest``.

    Returns
    -------
    ndarray
        Quantized values as floats on the fixed-point grid.

    Raises
    ------
    ValueError
        If a rounded code falls outside the signed word. Overflow is
        reported; the value is not wrapped.
    """
    word_length_i = _validate_word_length(word_length)
    fractional_bits_i = _validate_fractional_bits(fractional_bits, word_length_i)
    rounding_s = _validate_rounding(rounding)

    arr = np.atleast_1d(np.asarray(values, dtype=float))
    if arr.size == 0:
        raise ValueError("values must be non-empty")
    if not np.all(np.isfinite(arr)):
        raise ValueError("values must be finite")

    codes = _fixed_point_codes(arr, fractional_bits_i, rounding_s)
    min_code = -(1 << (word_length_i - 1))
    max_code = (1 << (word_length_i - 1)) - 1
    overflow = (codes < min_code) | (codes > max_code)
    if np.any(overflow):
        bad = np.flatnonzero(np.ravel(overflow))
        details = ", ".join(
            f"index {int(i)} value {float(arr.reshape(-1)[i])}"
            for i in bad
        )
        raise ValueError(
            "fixed-point overflow for "
            f"word_length={word_length_i}, fractional_bits={fractional_bits_i}: "
            f"{details}"
        )
    scale = float(2 ** fractional_bits_i)
    return (codes / scale).reshape(arr.shape)


def quantize_sos(
    sos: ArrayLike,
    word_length: int,
    fractional_bits: int,
    rounding: str = "nearest",
) -> np.ndarray:
    """
    Quantize one SOS section ``[b0, b1, b2, a0, a1, a2]``.

    Quantization is applied to the six coefficients as supplied. It does not
    divide by ``a0`` and it does not apply ``input_scale`` or
    ``output_scale``. Those steps stay in :func:`iir_from_sos`, and they run
    on the quantized coefficients. Integer-scaled SOS values, such as the
    Simulink ``sosScaled26`` words, therefore use ``fractional_bits=0``.
    Normalized floating SOS values need enough integer bits for the largest
    coefficient; a numerator tap of 2 does not fit in a format whose range
    stops at 1.

    Parameters
    ----------
    sos : array_like
        Second-order section coefficients. At least six entries are required.
        The first six are quantized.
    word_length : int
        Total bits of the signed fixed-point word, including the sign bit.
    fractional_bits : int
        Fractional bits of that word.
    rounding : {"nearest", "floor", "trunc"}, optional
        Rounding mode. Default ``nearest`` (half away from zero).

    Returns
    -------
    ndarray
        Quantized ``[b0, b1, b2, a0, a1, a2]``.
    """
    sos_arr = np.atleast_1d(np.asarray(sos, dtype=float))
    if sos_arr.size < 6:
        raise ValueError("sos must have at least 6 elements [b0,b1,b2,a0,a1,a2]")
    quantized = quantize_fixed_point(
        sos_arr[:6], word_length, fractional_bits, rounding=rounding
    )
    return np.asarray(quantized, dtype=float)


@dataclass(frozen=True)
class SOSQuantization:
    """
    Coefficient-quantization record for one SOS section.

    ``residual`` is ``sos_quantized - sos``. ``rounding_noise`` stays
    ``None`` until :meth:`IIRFilterComponent.set_rounding_noise` attaches
    an arithmetic rounding-noise model. Coefficient quantization and
    output rounding are separate: the first changes the stored taps, the
    second is additive noise at the filter output.
    """

    word_length: int
    fractional_bits: int
    rounding: str
    sos: np.ndarray
    sos_quantized: np.ndarray
    residual: np.ndarray
    rounding_noise: Optional[Any] = None


@dataclass(frozen=True)
class SOSResponseError:
    """Magnitude and phase deviation between two SOS frequency responses."""

    frequencies: np.ndarray
    mag_db: np.ndarray
    phase_deg: np.ndarray
    max_mag_db: float
    max_phase_deg: float


def _default_response_frequencies(sps: float) -> np.ndarray:
    nyquist = 0.5 * float(sps)
    return np.geomspace(nyquist * 1e-4, nyquist * 0.9, 256)


def sos_quantization_error(
    sos: ArrayLike,
    sps: float,
    word_length: int,
    fractional_bits: int,
    frequencies: Optional[ArrayLike] = None,
    input_scale: float = 1.0,
    output_scale: float = 1.0,
    rounding: str = "nearest",
) -> SOSResponseError:
    """
    Compare the float and quantized SOS frequency responses.

    Both filters are built with :func:`iir_from_sos`, so ``input_scale`` and
    ``output_scale`` are applied after coefficient quantization. The returned
    ``max_mag_db`` is the largest absolute change in ``20*log10(|H|)`` on
    bins where both magnitudes are positive. ``max_phase_deg`` is the largest
    absolute wrapped phase difference, in degrees.

    Parameters
    ----------
    sos : array_like
        Floating SOS coefficients ``[b0, b1, b2, a0, a1, a2]``.
    sps : float
        Sample rate in Hz.
    word_length : int
        Total bits of the signed fixed-point word.
    fractional_bits : int
        Fractional bits of that word.
    frequencies : array_like, optional
        Frequency grid in Hz. Default is a geometric grid below Nyquist.
    input_scale, output_scale : float, optional
        Same scale factors as :func:`iir_from_sos`.
    rounding : {"nearest", "floor", "trunc"}, optional
        Rounding mode used for the quantized coefficients.

    Returns
    -------
    SOSResponseError
    """
    sps_f = _validate_positive("sps", sps)
    if frequencies is None:
        freq = _default_response_frequencies(sps_f)
    else:
        freq = np.atleast_1d(np.asarray(frequencies, dtype=float))
        if freq.size == 0:
            raise ValueError("frequencies must be non-empty")

    sos_q = quantize_sos(sos, word_length, fractional_bits, rounding=rounding)
    nume_f, deno_f = iir_from_sos(sos, input_scale, output_scale)
    nume_q, deno_q = iir_from_sos(sos_q, input_scale, output_scale)
    float_filt = IIRFilterComponent("float", sps_f, nume_f, deno_f)
    quant_filt = IIRFilterComponent("quant", sps_f, nume_q, deno_q)

    href = np.asarray(float_filt.TF(f=freq))
    hq = np.asarray(quant_filt.TF(f=freq))
    mag_f = np.abs(href)
    mag_q = np.abs(hq)
    mag_db = np.full(freq.shape, np.nan, dtype=float)
    positive = (mag_f > 0.0) & (mag_q > 0.0)
    mag_db[positive] = 20.0 * np.log10(mag_q[positive]) - 20.0 * np.log10(
        mag_f[positive]
    )
    phase_deg = np.angle(hq * np.conj(href), deg=True)

    finite_mag = mag_db[np.isfinite(mag_db)]
    max_mag_db = float(np.max(np.abs(finite_mag))) if finite_mag.size else float("nan")
    max_phase_deg = float(np.max(np.abs(phase_deg)))
    return SOSResponseError(
        frequencies=freq,
        mag_db=mag_db,
        phase_deg=phase_deg,
        max_mag_db=max_mag_db,
        max_phase_deg=max_phase_deg,
    )


@dataclass(frozen=True)
class RoundingNoise:
    """
    White arithmetic rounding noise at one digital output.

    A uniform rounding error on ``[-q/2, q/2]`` has variance ``q**2/12``,
    where ``q = 2**(-fractional_bits)`` is the least-significant-bit step
    of the signed word. LoopKit amplitude spectral densities are one-sided,
    matching :func:`loopkit.dsp.integral_rms`. The white one-sided ASD is
    therefore

    ``sqrt(2 * (q**2/12) / sps)``.

    Integrating that ASD from 0 to Nyquist ``sps/2`` recovers the RMS
    ``q/sqrt(12)``.
    """

    word_length: int
    fractional_bits: int
    sps: float
    lsb: float
    variance: float
    asd: float

    def asd_spectrum(self, f: ArrayLike) -> np.ndarray:
        """Return the constant one-sided ASD on frequency grid ``f``."""
        freq = np.atleast_1d(np.asarray(f, dtype=float))
        if freq.size == 0:
            raise ValueError("f must be non-empty")
        return np.full(freq.shape, self.asd, dtype=float)


def rounding_noise(
    sps: float,
    word_length: int,
    fractional_bits: int,
) -> RoundingNoise:
    """
    Model one arithmetic rounding point as white noise of variance ``q**2/12``.

    ``q`` is the LSB of the signed fixed-point word:
    ``q = 2**(-fractional_bits)``. ``word_length`` is validated with the
    same rules as :func:`quantize_fixed_point` and does not change ``q``.
    The returned ``asd`` is the one-sided white amplitude spectral density
    ``sqrt(2 * (q**2/12) / sps)``.

    Parameters
    ----------
    sps : float
        Sample rate of the rounding point in Hz. Must be positive.
    word_length : int
        Total bits of the signed word, including the sign bit.
    fractional_bits : int
        Bits to the right of the binary point.

    Returns
    -------
    RoundingNoise
    """
    sps_f = _validate_positive("sps", sps)
    word_length_i = _validate_word_length(word_length)
    fractional_bits_i = _validate_fractional_bits(fractional_bits, word_length_i)
    lsb = float(2 ** (-fractional_bits_i))
    variance = (lsb * lsb) / 12.0
    asd = float(np.sqrt(2.0 * variance / sps_f))
    return RoundingNoise(
        word_length=word_length_i,
        fractional_bits=fractional_bits_i,
        sps=sps_f,
        lsb=lsb,
        variance=variance,
        asd=asd,
    )


class IIRFilterComponent(Component):
    """
    IIR filter from direct numerator/denominator coefficients.

    Supports optional input/output scaling for fixed-point DSP implementations
    (e.g. Simulink-style integer-scaled coefficients).

    Parameters
    ----------
    name : str
        Component name.
    sps : float
        Sample rate in Hz. Must be positive.
    nume : array_like
        Numerator coefficients [b0, b1, b2, ...] (z^-1 convention).
    deno : array_like
        Denominator coefficients [a0, a1, a2, ...]. If a0 != 1, coefficients
        are normalized so a0=1.
    input_scale : float, optional
        Input scaling factor (e.g. 2^-24). Default 1.0.
    output_scale : float, optional
        Output scaling factor (e.g. 2^-14). Default 1.0.

    Attributes
    ----------
    nume : ndarray
        Numerator coefficients (normalized, scaled).
    deno : ndarray
        Denominator coefficients (a0=1).
    input_scale : float
        Input scaling factor.
    output_scale : float
        Output scaling factor.
    """

    def __init__(
        self,
        name: str,
        sps: float,
        nume: ArrayLike,
        deno: ArrayLike,
        input_scale: float = 1.0,
        output_scale: float = 1.0,
    ) -> None:
        name_s = _validate_str_non_empty("name", name)
        sps_f = _validate_positive("sps", sps)
        _validate_numeric("input_scale", input_scale)
        _validate_numeric("output_scale", output_scale)

        nume_arr = np.atleast_1d(np.asarray(nume, dtype=float))
        deno_arr = np.atleast_1d(np.asarray(deno, dtype=float))

        if nume_arr.size == 0:
            raise ValueError("nume must be non-empty")
        if deno_arr.size == 0:
            raise ValueError("deno must be non-empty")
        if deno_arr[0] == 0:
            raise ValueError("deno[0] (leading coefficient) must be non-zero")

        self._input_scale = float(input_scale)
        self._output_scale = float(output_scale)
        scale = self._input_scale * self._output_scale

        # Normalize: a0=1
        a0 = deno_arr[0]
        deno_norm = deno_arr / a0
        nume_norm = nume_arr / a0 * scale

        super().__init__(
            name_s,
            sps_f,
            nume=nume_norm,
            deno=deno_norm,
            unit=Dimension(dimensionless=True),
        )
        # Store original (pre-normalization, pre-scaling) for update_component
        self._nume = np.array(nume_arr, copy=True)
        self._deno = np.array(deno_arr, copy=True)
        # Coefficient quantization metadata. rounding_noise stays None until
        # set_rounding_noise attaches an arithmetic model.
        self.quantization: Optional[SOSQuantization] = None
        self.rounding_noise: Optional[RoundingNoise] = None
        self.properties = {
            "nume": (lambda: self.nume, self._set_nume),
            "deno": (lambda: self.deno, self._set_deno),
            "input_scale": (
                lambda: self.input_scale,
                lambda v: setattr(self, "input_scale", v),
            ),
            "output_scale": (
                lambda: self.output_scale,
                lambda v: setattr(self, "output_scale", v),
            ),
        }

    def _set_nume(self, v: ArrayLike) -> None:
        arr = np.atleast_1d(np.asarray(v, dtype=float))
        if arr.size == 0:
            raise ValueError("nume must be non-empty")
        self._nume = arr
        self.update_component()

    def _set_deno(self, v: ArrayLike) -> None:
        arr = np.atleast_1d(np.asarray(v, dtype=float))
        if arr.size == 0:
            raise ValueError("deno must be non-empty")
        if arr[0] == 0:
            raise ValueError("deno[0] must be non-zero")
        self._deno = arr
        self.update_component()

    def __deepcopy__(self, memo: Dict[int, Any]) -> IIRFilterComponent:
        new_obj = IIRFilterComponent.__new__(IIRFilterComponent)
        new_obj.__init__(
            self.name,
            self.sps,
            self._nume.copy(),
            self._deno.copy(),
            self._input_scale,
            self._output_scale,
        )
        new_obj.quantization = self.quantization
        new_obj.rounding_noise = self.rounding_noise
        if getattr(self, "_loop", None) is not None:
            new_obj._loop = self._loop
        return new_obj

    @property
    def input_scale(self) -> float:
        """Input scaling factor."""
        return self._input_scale

    @input_scale.setter
    def input_scale(self, value: float) -> None:
        self._input_scale = _validate_numeric("input_scale", value)
        self.update_component()

    @property
    def output_scale(self) -> float:
        """Output scaling factor."""
        return self._output_scale

    @output_scale.setter
    def output_scale(self, value: float) -> None:
        self._output_scale = _validate_numeric("output_scale", value)
        self.update_component()

    def set_rounding_noise(
        self,
        word_length: int,
        fractional_bits: int,
    ) -> RoundingNoise:
        """
        Attach arithmetic rounding noise for this filter's output word.

        The model uses the filter sample rate. ``rounding_noise`` on the
        component is the :class:`RoundingNoise` record. If ``quantization``
        is already set, a copy of that record is stored with the same
        rounding-noise model. Coefficient quantization is left unchanged.

        Parameters
        ----------
        word_length : int
            Total bits of the signed output word, including the sign bit.
        fractional_bits : int
            Fractional bits of that word. The LSB is ``2**(-fractional_bits)``.

        Returns
        -------
        RoundingNoise
        """
        model = rounding_noise(self.sps, word_length, fractional_bits)
        self.rounding_noise = model
        if self.quantization is not None:
            current = self.quantization
            self.quantization = SOSQuantization(
                word_length=current.word_length,
                fractional_bits=current.fractional_bits,
                rounding=current.rounding,
                sos=current.sos,
                sos_quantized=current.sos_quantized,
                residual=current.residual,
                rounding_noise=model,
            )
        return model

    def update_component(self) -> None:
        scale = self._input_scale * self._output_scale
        a0 = self._deno[0]
        if a0 == 0:
            raise ValueError("deno[0] must be non-zero")
        deno_norm = self._deno / a0
        nume_norm = self._nume / a0 * scale
        super().__init__(
            self.name,
            self.sps,
            nume=nume_norm,
            deno=deno_norm,
            unit=Dimension(dimensionless=True),
        )

    @classmethod
    def from_sos(
        cls,
        name: str,
        sps: float,
        sos: ArrayLike,
        input_scale: float = 1.0,
        output_scale: float = 1.0,
    ) -> "IIRFilterComponent":
        """
        Create IIRFilterComponent from SOS format [b0, b1, b2, a0, a1, a2].

        Parameters
        ----------
        name : str
            Component name.
        sps : float
            Sample rate in Hz.
        sos : array_like
            Second-order section [b0, b1, b2, a0, a1, a2].
        input_scale : float, optional
            Input scaling factor. Default 1.0.
        output_scale : float, optional
            Output scaling factor. Default 1.0.

        Returns
        -------
        IIRFilterComponent
        """
        nume, deno = iir_from_sos(sos, input_scale, output_scale)
        return cls(name, sps, nume, deno, input_scale=1.0, output_scale=1.0)

    @classmethod
    def from_quantized_sos(
        cls,
        name: str,
        sps: float,
        sos: ArrayLike,
        word_length: int,
        fractional_bits: int,
        input_scale: float = 1.0,
        output_scale: float = 1.0,
        rounding: str = "nearest",
    ) -> "IIRFilterComponent":
        """
        Create an IIR block from SOS coefficients quantized to a fixed-point word.

        The six SOS coefficients are quantized first. :func:`iir_from_sos` then
        divides by the quantized ``a0`` and multiplies the numerator by
        ``input_scale * output_scale``. The scale factors themselves are not
        quantized. The returned object is a normal loop component. Its
        ``quantization`` attribute records the format, the original and
        quantized coefficients, and the residual. ``rounding_noise`` is
        ``None`` until :meth:`set_rounding_noise` attaches an arithmetic
        rounding-noise model.

        Parameters
        ----------
        name : str
            Component name.
        sps : float
            Sample rate in Hz.
        sos : array_like
            Second-order section ``[b0, b1, b2, a0, a1, a2]``.
        word_length : int
            Total bits of the signed fixed-point word, including the sign bit.
        fractional_bits : int
            Fractional bits of that word.
        input_scale : float, optional
            Input scaling factor. Default 1.0.
        output_scale : float, optional
            Output scaling factor. Default 1.0.
        rounding : {"nearest", "floor", "trunc"}, optional
            Rounding mode. Default ``nearest``.

        Returns
        -------
        IIRFilterComponent
        """
        sos_arr = np.atleast_1d(np.asarray(sos, dtype=float))
        if sos_arr.size < 6:
            raise ValueError(
                "sos must have at least 6 elements [b0,b1,b2,a0,a1,a2]"
            )
        word_length_i = _validate_word_length(word_length)
        fractional_bits_i = _validate_fractional_bits(
            fractional_bits, word_length_i
        )
        rounding_s = _validate_rounding(rounding)
        sos_f = np.array(sos_arr[:6], dtype=float, copy=True)
        sos_q = quantize_sos(
            sos_f, word_length_i, fractional_bits_i, rounding=rounding_s
        )
        if sos_q[3] == 0.0:
            raise ValueError(
                "quantized sos a0 (denominator leading coefficient) must be non-zero"
            )
        filt = cls.from_sos(name, sps, sos_q, input_scale, output_scale)
        filt.quantization = SOSQuantization(
            word_length=word_length_i,
            fractional_bits=fractional_bits_i,
            rounding=rounding_s,
            sos=sos_f,
            sos_quantized=np.array(sos_q, dtype=float, copy=True),
            residual=np.array(sos_q - sos_f, dtype=float, copy=True),
            rounding_noise=None,
        )
        filt.rounding_noise = None
        return filt
