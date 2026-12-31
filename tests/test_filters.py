"""Unit tests for loopkit filter components."""

import numpy as np
import pytest
from scipy.signal import sosfreqz

from loopkit.component import Component
from loopkit.components import (
    IIRFilterComponent,
    iir_from_sos,
    quantize_sos,
    rounding_noise,
    sos_quantization_error,
)
from loopkit.dsp import integral_rms
from loopkit.loop import LOOP


# -----------------------------------------------------------------------------
# Fixtures
# -----------------------------------------------------------------------------

SPS = 20e6  # Sample rate for IIR tests (Simulink PLL fLoop)
SOS_SCALED_26 = [
    16777216,
    33554432,
    16777216,
    16777216,
    -33181752,
    16408629,
]


# -----------------------------------------------------------------------------
# iir_from_sos tests
# -----------------------------------------------------------------------------


class TestIirFromSos:
    """Tests for iir_from_sos helper."""

    def test_basic_sos_conversion(self):
        """iir_from_sos returns correct (nume, deno) for single section."""
        nume, deno = iir_from_sos(SOS_SCALED_26)
        # Normalized: b/a0 = [1, 2, 1], a/a0 = [1, a1/a0, a2/a0]
        np.testing.assert_array_almost_equal(deno, [1.0, -1.9778, 0.9780], decimal=3)
        np.testing.assert_array_almost_equal(nume, [1.0, 2.0, 1.0], decimal=5)

    def test_sos_with_scaling(self):
        """iir_from_sos applies input_scale and output_scale correctly."""
        input_scale = 2**-24
        output_scale = 2**-14
        nume, deno = iir_from_sos(SOS_SCALED_26, input_scale, output_scale)
        expected_scale = input_scale * output_scale
        np.testing.assert_array_almost_equal(
            nume,
            np.array([1.0, 2.0, 1.0]) * expected_scale,
            decimal=15,
        )
        np.testing.assert_array_almost_equal(deno, [1.0, -1.9778, 0.9780], decimal=3)

    def test_sos_too_short_raises(self):
        """iir_from_sos raises if sos has fewer than 6 elements."""
        with pytest.raises(ValueError, match="at least 6 elements"):
            iir_from_sos([1, 2, 3, 4, 5])

    def test_sos_zero_a0_raises(self):
        """iir_from_sos raises if a0 is zero."""
        sos_bad = [1, 2, 1, 0, -2, 1]  # a0=0
        with pytest.raises(ValueError, match="a0.*non-zero"):
            iir_from_sos(sos_bad)


# -----------------------------------------------------------------------------
# IIRFilterComponent tests
# -----------------------------------------------------------------------------


class TestIIRFilterComponent:
    """Tests for IIRFilterComponent."""

    def test_basic_construction(self):
        """IIRFilterComponent constructs with (b, a) and no scaling."""
        nume = np.array([1.0, 0.5])
        deno = np.array([1.0, -0.5])
        iir = IIRFilterComponent("IIR", SPS, nume, deno)
        assert iir.name == "IIR"
        assert iir.sps == SPS
        np.testing.assert_array_almost_equal(iir.nume, [1.0, 0.5])
        np.testing.assert_array_almost_equal(iir.deno, [1.0, -0.5])
        assert iir.input_scale == 1.0
        assert iir.output_scale == 1.0
        assert iir.TE is not None
        assert iir.TF is not None

    def test_construction_with_scaling(self):
        """IIRFilterComponent applies input_scale and output_scale."""
        input_scale = 2**-24
        output_scale = 2**-14
        nume = np.array([1.0, 2.0, 1.0])
        deno = np.array([1.0, -1.9778, 0.9780])
        iir = IIRFilterComponent(
            "IIR", SPS, nume, deno,
            input_scale=input_scale,
            output_scale=output_scale,
        )
        expected = nume * input_scale * output_scale
        np.testing.assert_array_almost_equal(iir.nume, expected, decimal=15)
        np.testing.assert_array_almost_equal(iir.deno, deno, decimal=10)

    def test_deno_normalization(self):
        """IIRFilterComponent normalizes denominator so a0=1."""
        nume = np.array([2.0, 4.0, 2.0])
        deno = np.array([4.0, -2.0, 1.0])  # a0=4
        iir = IIRFilterComponent("IIR", SPS, nume, deno)
        np.testing.assert_array_almost_equal(iir.deno, [1.0, -0.5, 0.25])
        np.testing.assert_array_almost_equal(iir.nume, [0.5, 1.0, 0.5])

    def test_matches_manual_component(self):
        """IIRFilterComponent matches manual Component for sosScaled26."""
        nume, deno = iir_from_sos(SOS_SCALED_26, 2**-24, 2**-14)
        iir = IIRFilterComponent("IIR", SPS, nume, deno)
        manual = Component("Manual", SPS, nume=nume, deno=deno)
        np.testing.assert_array_almost_equal(iir.nume, manual.nume)
        np.testing.assert_array_almost_equal(iir.deno, manual.deno)

    def test_from_sos_class_method(self):
        """IIRFilterComponent.from_sos creates correct filter."""
        iir = IIRFilterComponent.from_sos(
            "IIR",
            SPS,
            SOS_SCALED_26,
            input_scale=2**-24,
            output_scale=2**-14,
        )
        nume, deno = iir_from_sos(SOS_SCALED_26, 2**-24, 2**-14)
        np.testing.assert_array_almost_equal(iir.nume, nume)
        np.testing.assert_array_almost_equal(iir.deno, deno)

    def test_bode_response(self):
        """IIRFilterComponent produces expected Bode shape (low-pass)."""
        nume = np.array([1.0, 2.0, 1.0])
        deno = np.array([1.0, -1.9778, 0.9780])
        iir = IIRFilterComponent("IIR", SPS, nume, deno)
        # Stay well below Nyquist (10 MHz) to avoid log10(0) = -inf at zeros
        frfr = np.logspace(0, 6, 100)
        mag, phase = iir.bode(frfr, dB=True)
        # Low-pass: high freq should roll off
        assert mag[0] > mag[-1]
        assert np.all(np.isfinite(mag))
        assert np.all(np.isfinite(phase))

    def test_empty_nume_raises(self):
        """IIRFilterComponent raises on empty nume."""
        with pytest.raises(ValueError, match="nume must be non-empty"):
            IIRFilterComponent("IIR", SPS, [], [1.0])

    def test_empty_deno_raises(self):
        """IIRFilterComponent raises on empty deno."""
        with pytest.raises(ValueError, match="deno must be non-empty"):
            IIRFilterComponent("IIR", SPS, [1.0], [])

    def test_zero_deno_leading_raises(self):
        """IIRFilterComponent raises when deno[0]=0."""
        with pytest.raises(ValueError, match="deno.*leading.*non-zero"):
            IIRFilterComponent("IIR", SPS, [1.0], [0.0, 1.0])

    def test_deepcopy(self):
        """IIRFilterComponent deepcopy preserves state."""
        iir = IIRFilterComponent(
            "IIR", SPS,
            np.array([1.0, 2.0, 1.0]),
            np.array([1.0, -1.98, 0.98]),
            input_scale=2**-24,
            output_scale=2**-14,
        )
        import copy
        iir2 = copy.deepcopy(iir)
        assert iir2.name == iir.name
        assert iir2.sps == iir.sps
        np.testing.assert_array_almost_equal(iir2.nume, iir.nume)
        np.testing.assert_array_almost_equal(iir2.deno, iir.deno)
        assert iir2.input_scale == iir.input_scale
        assert iir2.output_scale == iir.output_scale

    def test_input_scale_setter(self):
        """IIRFilterComponent input_scale setter updates transfer function."""
        iir = IIRFilterComponent("IIR", SPS, [1.0], [1.0], input_scale=1.0)
        mag_before, _ = iir.bode([1e3], dB=True)
        iir.input_scale = 0.5
        mag_after, _ = iir.bode([1e3], dB=True)
        # Gain should halve -> -6 dB
        assert mag_after[0] == pytest.approx(mag_before[0] - 6.0, rel=0.01)


# Normalized floating SOS of sosScaled26. b1 = 2 needs two integer
# magnitude bits, so a signed word uses fractional_bits = word_length - 3.
SOS_FLOAT = [
    1.0,
    2.0,
    1.0,
    1.0,
    -33181752 / 16777216,
    16408629 / 16777216,
]


def _frac_bits_for_range4(word_length: int) -> int:
    """Fractional bits for a signed word whose range covers [-4, 4)."""
    return word_length - 3


class TestQuantizeSos:
    """Fixed-point quantization of SOS coefficients."""

    def test_nearest_half_away_from_zero(self):
        """nearest rounds half-way cases away from zero onto the Q grid."""
        # word_length=4, fractional_bits=1: LSB=0.5, range [-4, 3.5]
        sos = [0.25, -0.25, 0.75, 1.0, -0.75, 0.0]
        quantized = quantize_sos(sos, word_length=4, fractional_bits=1)
        np.testing.assert_array_equal(
            quantized, [0.5, -0.5, 1.0, 1.0, -1.0, 0.0]
        )

    def test_floor_and_trunc(self):
        """floor and trunc follow their directed rounding rules."""
        sos = [0.3, -0.3, 0.0, 1.0, -0.6, 0.6]
        floored = quantize_sos(
            sos, word_length=8, fractional_bits=2, rounding="floor"
        )
        truncated = quantize_sos(
            sos, word_length=8, fractional_bits=2, rounding="trunc"
        )
        np.testing.assert_array_equal(
            floored, [0.25, -0.5, 0.0, 1.0, -0.75, 0.5]
        )
        np.testing.assert_array_equal(
            truncated, [0.25, -0.25, 0.0, 1.0, -0.5, 0.5]
        )

    def test_overflow_raises_and_does_not_wrap(self):
        """A coefficient outside the signed word raises; it is not wrapped."""
        # Q1.2 with word_length=4, fractional_bits=2: range [-2, 1.75]
        sos = [2.0, 0.0, 0.0, 1.0, 0.0, 0.0]
        with pytest.raises(ValueError, match="overflow"):
            quantize_sos(sos, word_length=4, fractional_bits=2)

    def test_integer_scaled_sos_uses_zero_fractional_bits(self):
        """Integer SOS words quantize with fractional_bits=0."""
        quantized = quantize_sos(
            SOS_SCALED_26, word_length=27, fractional_bits=0
        )
        np.testing.assert_array_equal(quantized, SOS_SCALED_26)

    def test_quantization_precedes_coefficient_scaling(self):
        """iir_from_sos scales the already quantized SOS coefficients."""
        word_length = 12
        fractional_bits = _frac_bits_for_range4(word_length)
        sos_q = quantize_sos(SOS_FLOAT, word_length, fractional_bits)
        input_scale = 2**-24
        output_scale = 2**-14
        nume, deno = iir_from_sos(sos_q, input_scale, output_scale)
        expected_nume = sos_q[:3] / sos_q[3] * input_scale * output_scale
        expected_deno = np.array([1.0, sos_q[4] / sos_q[3], sos_q[5] / sos_q[3]])
        np.testing.assert_array_equal(nume, expected_nume)
        np.testing.assert_array_equal(deno, expected_deno)

    def test_from_quantized_sos_is_a_loop_component(self):
        """The quantized filter drops into a loop and keeps its metadata."""
        word_length = 16
        fractional_bits = _frac_bits_for_range4(word_length)
        iir = IIRFilterComponent.from_quantized_sos(
            "IIR",
            SPS,
            SOS_FLOAT,
            word_length,
            fractional_bits,
        )
        assert iir.quantization is not None
        assert iir.quantization.word_length == word_length
        assert iir.quantization.fractional_bits == fractional_bits
        assert iir.quantization.rounding == "nearest"
        assert iir.rounding_noise is None
        assert iir.quantization.rounding_noise is None
        np.testing.assert_array_equal(
            iir.quantization.residual,
            iir.quantization.sos_quantized - iir.quantization.sos,
        )

        loop = LOOP(SPS, name="quantized-iir")
        loop.add_component(iir)
        loop.update()
        freq = np.array([1e3, 1e5])
        response = loop.components_dict["IIR"].TF(f=freq)
        assert response.shape == freq.shape
        assert np.all(np.isfinite(response))

    def test_large_word_length_keeps_response(self):
        """A wide word leaves the SOS frequency response unchanged."""
        error = sos_quantization_error(
            SOS_FLOAT,
            SPS,
            word_length=32,
            fractional_bits=_frac_bits_for_range4(32),
        )
        assert error.max_mag_db < 1e-6
        assert error.max_phase_deg < 1e-4

    def test_small_word_length_reports_response_error(self):
        """A short word reports a nonzero magnitude and phase deviation."""
        error = sos_quantization_error(
            SOS_FLOAT,
            SPS,
            word_length=8,
            fractional_bits=_frac_bits_for_range4(8),
        )
        assert error.max_mag_db > 0.0
        assert error.max_phase_deg > 0.0
        assert error.frequencies.size == error.mag_db.size
        assert error.frequencies.size == error.phase_deg.size


def _round_nearest_away(values, fractional_bits):
    """Independent nearest rounding, half away from zero."""
    scale = 2 ** fractional_bits
    scaled = np.asarray(values, dtype=float) * scale
    codes = np.copysign(np.floor(np.abs(scaled) + 0.5), scaled)
    return codes / scale


def _sos_response(sos, frequencies, sps, input_scale=1.0, output_scale=1.0):
    """Frequency response from scipy sosfreqz, with LoopKit SOS scaling."""
    section = np.asarray(sos, dtype=float)[:6].reshape(1, 6)
    _, response = sosfreqz(section, worN=frequencies, fs=sps)
    return response * float(input_scale) * float(output_scale)


class TestQuantizedResponseReference:
    """Quantized and float SOS responses against scipy.signal.sosfreqz."""

    @pytest.mark.parametrize("word_length", [8, 10, 12, 16, 24, 32])
    def test_quantized_and_float_responses_match_sosfreqz(self, word_length):
        """LoopKit responses match sosfreqz on independently rounded taps."""
        fractional_bits = _frac_bits_for_range4(word_length)
        frequencies = np.geomspace(SPS * 1e-5, 0.45 * SPS, 128)
        input_scale = 2**-24
        output_scale = 2**-14

        sos_q = _round_nearest_away(SOS_FLOAT, fractional_bits)
        np.testing.assert_array_equal(
            quantize_sos(SOS_FLOAT, word_length, fractional_bits),
            sos_q,
        )

        float_ref = _sos_response(
            SOS_FLOAT, frequencies, SPS, input_scale, output_scale
        )
        quant_ref = _sos_response(
            sos_q, frequencies, SPS, input_scale, output_scale
        )

        float_filt = IIRFilterComponent.from_sos(
            "float",
            SPS,
            SOS_FLOAT,
            input_scale=input_scale,
            output_scale=output_scale,
        )
        quant_filt = IIRFilterComponent.from_quantized_sos(
            "quant",
            SPS,
            SOS_FLOAT,
            word_length,
            fractional_bits,
            input_scale=input_scale,
            output_scale=output_scale,
        )

        float_h = np.asarray(float_filt.TF(f=frequencies))
        quant_h = np.asarray(quant_filt.TF(f=frequencies))
        np.testing.assert_allclose(float_h, float_ref, rtol=1e-9, atol=1e-16)
        np.testing.assert_allclose(quant_h, quant_ref, rtol=1e-9, atol=1e-16)

        error = sos_quantization_error(
            SOS_FLOAT,
            SPS,
            word_length,
            fractional_bits,
            frequencies=frequencies,
            input_scale=input_scale,
            output_scale=output_scale,
        )
        mag_f = np.abs(float_ref)
        mag_q = np.abs(quant_ref)
        positive = (mag_f > 0.0) & (mag_q > 0.0)
        mag_db = np.abs(
            20.0 * np.log10(mag_q[positive]) - 20.0 * np.log10(mag_f[positive])
        )
        phase_deg = np.abs(np.angle(quant_ref * np.conj(float_ref), deg=True))
        assert error.max_mag_db == pytest.approx(float(np.max(mag_db)), rel=1e-9)
        assert error.max_phase_deg == pytest.approx(
            float(np.max(phase_deg)), rel=1e-9
        )

        if word_length >= 32:
            assert error.max_mag_db < 1e-6
            assert error.max_phase_deg < 1e-4
        else:
            assert error.max_mag_db > 0.0
            assert error.max_phase_deg > 0.0


class TestRoundingNoise:
    """Arithmetic rounding noise at a digital filter output."""

    def test_variance_and_one_sided_asd_match_q_squared_over_12(self):
        """Uniform rounding has variance q^2/12 and one-sided ASD sqrt(2*var/sps)."""
        word_length = 16
        fractional_bits = 15
        sps = SPS
        q = 2.0 ** (-fractional_bits)
        model = rounding_noise(sps, word_length, fractional_bits)
        assert model.lsb == pytest.approx(q)
        assert model.variance == pytest.approx((q * q) / 12.0)
        # LoopKit ASDs are one-sided, so the white density uses 2*variance/sps.
        expected_asd = np.sqrt(2.0 * (q * q) / 12.0 / sps)
        assert model.asd == pytest.approx(expected_asd)
        f = np.linspace(0.0, 0.5 * sps, 2049)
        asd = model.asd_spectrum(f)
        np.testing.assert_allclose(asd, expected_asd)
        rms = integral_rms(f, asd, [0.0, 0.5 * sps])
        assert rms == pytest.approx(q / np.sqrt(12.0), rel=1e-4)

    def test_word_length_does_not_change_the_lsb(self):
        """q depends on fractional_bits; word_length only sets the range."""
        short = rounding_noise(SPS, word_length=8, fractional_bits=5)
        wide = rounding_noise(SPS, word_length=16, fractional_bits=5)
        assert short.lsb == pytest.approx(wide.lsb)
        assert short.variance == pytest.approx(wide.variance)
        assert short.asd == pytest.approx(wide.asd)

    def test_set_rounding_noise_attaches_the_model(self):
        """An IIR block stores the rounding-noise record on the component."""
        iir = IIRFilterComponent("IIR", SPS, [1.0], [1.0])
        assert iir.rounding_noise is None
        model = iir.set_rounding_noise(word_length=12, fractional_bits=11)
        assert iir.rounding_noise is model
        assert model.sps == pytest.approx(SPS)
        assert model.fractional_bits == 11
        iir.output_scale = 2.0
        assert iir.rounding_noise is model

    def test_quantized_filter_keeps_coefficient_record(self):
        """set_rounding_noise fills the quantization metadata without changing taps."""
        word_length = 16
        fractional_bits = _frac_bits_for_range4(word_length)
        iir = IIRFilterComponent.from_quantized_sos(
            "IIR", SPS, SOS_FLOAT, word_length, fractional_bits
        )
        taps = np.array(iir.quantization.sos_quantized, copy=True)
        assert iir.rounding_noise is None
        model = iir.set_rounding_noise(word_length=18, fractional_bits=15)
        assert iir.rounding_noise is model
        assert iir.quantization.rounding_noise is model
        np.testing.assert_array_equal(iir.quantization.sos_quantized, taps)
        assert iir.quantization.word_length == word_length

    def test_invalid_format_raises(self):
        """The rounding-noise model uses the same word-length checks as quantization."""
        with pytest.raises(ValueError, match="word_length"):
            rounding_noise(SPS, word_length=1, fractional_bits=0)
        with pytest.raises(ValueError, match="fractional_bits"):
            rounding_noise(SPS, word_length=8, fractional_bits=8)
        with pytest.raises(ValueError, match="sps"):
            rounding_noise(0.0, word_length=8, fractional_bits=4)
