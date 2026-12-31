"""Unit tests for FRDComponent construction, validation, and evaluation."""

import copy

import numpy as np
import pytest

from loopkit.component import Component
from loopkit.components import FRDComponent, PIControllerComponent, RationalFit
from loopkit.dimension import Dimension
from loopkit.loop import LOOP


SPS = 80e6


def _samples():
    f = np.array([1.0, 10.0, 100.0, 1.0e3])
    response = np.array([1.0 + 0.0j, 0.5 - 0.5j, 0.1 - 0.2j, 0.01 - 0.02j])
    return f, response


class TestFRDComponentConstruction:
    """Tests for FRDComponent construction."""

    def test_stores_validated_samples(self):
        """FRDComponent stores copies of the frequency and response arrays."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        assert plant.name == "Plant"
        assert plant.sps == SPS
        np.testing.assert_array_equal(plant.f, f)
        np.testing.assert_array_equal(plant.response, response)
        assert plant.TE is None
        assert plant.nume is None
        assert plant.deno is None
        f[0] = 99.0
        response[0] = 0.0
        assert plant.f[0] == 1.0
        assert plant.response[0] == 1.0 + 0.0j

    def test_accepts_real_response(self):
        """A real-valued response is stored as complex samples."""
        f = np.array([2.0, 4.0])
        plant = FRDComponent("Plant", SPS, f=f, response=[1.0, 0.5])
        assert np.iscomplexobj(plant.response)
        np.testing.assert_array_equal(plant.response, [1.0 + 0.0j, 0.5 + 0.0j])

    def test_default_unit_is_dimensionless(self):
        """Omitting unit stores a dimensionless Dimension."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        assert plant.unit.numes == ()
        assert plant.unit.denos == ()

    def test_custom_unit(self):
        """A Dimension passed to the constructor is stored."""
        f, response = _samples()
        unit = Dimension(numes=["m"], denos=["s"])
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response, unit=unit)
        assert plant.unit.numes == ("m",)
        assert plant.unit.denos == ("s",)


class TestFRDComponentValidation:
    """Tests for FRDComponent input validation."""

    def test_rejects_non_positive_sps(self):
        """sps must be positive."""
        f, response = _samples()
        with pytest.raises(ValueError, match="sps must be positive"):
            FRDComponent("Plant", sps=0.0, f=f, response=response)

    def test_rejects_empty_name(self):
        """name must be a non-empty string."""
        f, response = _samples()
        with pytest.raises(ValueError, match="name must be non-empty"):
            FRDComponent("  ", sps=SPS, f=f, response=response)

    def test_rejects_mismatched_shapes(self):
        """f and response must have the same length."""
        with pytest.raises(ValueError, match="same length"):
            FRDComponent(
                "Plant",
                sps=SPS,
                f=[1.0, 2.0, 3.0],
                response=[1.0, 0.5],
            )

    def test_rejects_non_1d_arrays(self):
        """f and response must be 1-D."""
        with pytest.raises(ValueError, match="1-D"):
            FRDComponent(
                "Plant",
                sps=SPS,
                f=[[1.0, 2.0], [3.0, 4.0]],
                response=[1.0, 0.5, 0.2, 0.1],
            )

    def test_rejects_empty_arrays(self):
        """Empty sample arrays are rejected."""
        with pytest.raises(ValueError, match="must not be empty"):
            FRDComponent("Plant", sps=SPS, f=[], response=[])

    def test_rejects_non_monotonic_frequencies(self):
        """Frequencies must be strictly increasing."""
        with pytest.raises(ValueError, match="strictly increasing"):
            FRDComponent(
                "Plant",
                sps=SPS,
                f=[1.0, 3.0, 2.0],
                response=[1.0, 0.5, 0.2],
            )

    def test_rejects_duplicate_frequencies(self):
        """Duplicate frequencies are not strictly increasing."""
        with pytest.raises(ValueError, match="strictly increasing"):
            FRDComponent(
                "Plant",
                sps=SPS,
                f=[1.0, 2.0, 2.0],
                response=[1.0, 0.5, 0.2],
            )

    def test_rejects_non_positive_frequencies(self):
        """Frequencies must be positive."""
        with pytest.raises(ValueError, match="positive frequencies"):
            FRDComponent(
                "Plant",
                sps=SPS,
                f=[0.0, 1.0, 2.0],
                response=[1.0, 0.5, 0.2],
            )
        with pytest.raises(ValueError, match="positive frequencies"):
            FRDComponent(
                "Plant",
                sps=SPS,
                f=[-1.0, 1.0, 2.0],
                response=[1.0, 0.5, 0.2],
            )

    def test_rejects_non_finite_frequencies(self):
        """Frequencies must be finite."""
        with pytest.raises(ValueError, match="finite"):
            FRDComponent(
                "Plant",
                sps=SPS,
                f=[1.0, np.inf, 3.0],
                response=[1.0, 0.5, 0.2],
            )
        with pytest.raises(ValueError, match="finite"):
            FRDComponent(
                "Plant",
                sps=SPS,
                f=[1.0, np.nan, 3.0],
                response=[1.0, 0.5, 0.2],
            )

    def test_rejects_non_finite_response(self):
        """Response samples must be finite."""
        with pytest.raises(ValueError, match="finite"):
            FRDComponent(
                "Plant",
                sps=SPS,
                f=[1.0, 2.0, 3.0],
                response=[1.0, np.nan + 0.0j, 0.2],
            )
        with pytest.raises(ValueError, match="finite"):
            FRDComponent(
                "Plant",
                sps=SPS,
                f=[1.0, 2.0, 3.0],
                response=[1.0, 0.5 + 1.0j * np.inf, 0.2],
            )

    def test_rejects_non_dimension_unit(self):
        """unit must be a Dimension."""
        f, response = _samples()
        with pytest.raises(TypeError, match="unit must be a Dimension"):
            FRDComponent("Plant", sps=SPS, f=f, response=response, unit="m/s")


class TestFRDComponentEvaluation:
    """Tests for evaluating an FRD at its sample frequencies."""

    def test_tf_returns_stored_response_at_samples(self):
        """TF at the sample frequencies returns the stored complex values."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        np.testing.assert_array_equal(plant.TF(f=f), response)
        np.testing.assert_array_equal(plant.TF(f=f[::-1]), response[::-1])
        assert plant.TF(f=f[1]) == response[1]

    def test_tf_accepts_a_subset_of_samples(self):
        """A subset of the sample frequencies is a valid query."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        query = f[[0, 2]]
        np.testing.assert_array_equal(plant.TF(f=query), response[[0, 2]])

    def test_tf_rejects_frequencies_that_are_not_samples_when_interp_is_off(self):
        """With interp=None, a query frequency that is not a sample raises."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response, interp=None)
        with pytest.raises(ValueError, match="not samples"):
            plant.TF(f=np.array([1.0, 15.0, 100.0]))
        with pytest.raises(ValueError, match="Extrapolation is off"):
            plant.TF(f=np.array([0.5]))

    def test_bode_and_bode_plot_at_samples(self):
        """bode and bode_plot evaluate the FRD at the sample frequencies."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        mag, phase = plant.bode(f, dB=False, deg=True)
        np.testing.assert_allclose(mag, np.abs(response))
        np.testing.assert_allclose(phase, np.angle(response, deg=True))
        ax_mag, ax_phase = plant.bode_plot(f)
        assert ax_mag is not None
        assert ax_phase is not None


class TestFRDLoopProducts:
    """Tests for LOOP products that include an FRDComponent."""

    def _loop(self):
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        ctrl = PIControllerComponent(
            "Controller", sps=SPS, Kp=2.0, Ki=0.3, gain_scale="linear"
        )
        return LOOP(SPS, [plant, ctrl]), f, response, plant, ctrl

    def test_loop_products_at_sample_frequencies(self):
        """Gf, Hf, and Ef evaluate at the FRD sample frequencies."""
        loop, f, response, plant, ctrl = self._loop()
        g = loop.Gf(f=f)
        expected_g = response * ctrl.TF(f=f)
        np.testing.assert_allclose(g, expected_g)
        np.testing.assert_allclose(loop.Hf(f=f), expected_g / (1.0 + expected_g))
        np.testing.assert_allclose(loop.Ef(f=f), 1.0 / (1.0 + expected_g))
        np.testing.assert_allclose(loop.Gc.TF(f=f), expected_g)
        np.testing.assert_allclose(loop.Hc.TF(f=f), loop.Hf(f=f))
        np.testing.assert_allclose(loop.Ec.TF(f=f), loop.Ef(f=f))
        assert loop.Gc.TE is None
        assert loop.Hc.TE is None
        assert loop.Ec.TE is None

    def test_loop_plots_at_sample_frequencies(self):
        """Loop magnitude, Bode, and Nyquist plots accept the sample grid."""
        loop, f, _, _, _ = self._loop()
        ax = loop.magnitude_plot(f, which="all")
        assert ax is not None
        ax_mag, ax_phase = loop.bode_plot(f, which="all")
        assert ax_mag is not None
        assert ax_phase is not None
        nyquist_ax = loop.nyquist_plot(f, which="G")
        assert nyquist_ax is not None

    def test_loop_evaluates_on_an_arbitrary_in_band_grid(self):
        """A LOOP with an FRD interpolates onto a grid that is not the samples."""
        loop, f, _, plant, ctrl = self._loop()
        query = np.geomspace(f[0], f[-1], 9)
        g = loop.Gf(f=query)
        expected = plant.TF(f=query) * ctrl.TF(f=query)
        np.testing.assert_allclose(g, expected)
        np.testing.assert_allclose(loop.Hf(f=query), expected / (1.0 + expected))
        np.testing.assert_allclose(loop.Ef(f=query), 1.0 / (1.0 + expected))
        assert g.shape == query.shape

    def test_series_product_with_rational_component(self):
        """Multiplying an FRD by a rational component stays frequency-only."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        gain = Component("Gain", SPS, nume=[2.0], deno=[1.0])
        product = plant * gain
        np.testing.assert_allclose(product.TF(f=f), 2.0 * response)
        assert product.TE is None
        reverse = gain * plant
        np.testing.assert_allclose(reverse.TF(f=f), 2.0 * response)


class TestFRDUnsupportedPaths:
    """Tests for operations that need a rational transfer function."""

    def test_time_domain_noise_raises(self):
        """noise_propagation_t raises when the path includes an FRD."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        loop = LOOP(SPS, [plant])
        tau = np.arange(8) / SPS
        with pytest.raises(ValueError, match="Time-domain"):
            loop.noise_propagation_t(tau, np.ones_like(tau))

    def test_group_delay_raises(self):
        """group_delay raises because an FRD has no polynomial coefficients."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        with pytest.raises(ValueError, match="no rational transfer function"):
            plant.group_delay(2 * np.pi * f)

    def test_modify_raises(self):
        """modify raises because an FRD has no numerator or denominator."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        with pytest.raises(ValueError, match="no rational transfer function"):
            plant.modify([1.0])

    def test_extrapolate_tf_raises(self):
        """extrapolate_tf raises for a frequency-response component."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        with pytest.raises(ValueError, match="no rational transfer function"):
            plant.extrapolate_tf(f_trans=10.0)


def _independent_discrete_response(nume, deno, f, sps):
    """Evaluate a discrete TF on the unit circle without Component.TF."""
    z = np.exp(1j * 2.0 * np.pi * np.asarray(f, dtype=float) / sps)
    return np.polyval(nume, z) / np.polyval(deno, z)


class TestFRDAgainstAnalyticComponent:
    """Compare an FRD built from analytic samples with an independent reference."""

    def test_frd_reproduces_analytic_samples_exactly(self):
        """An FRD built from analytic samples returns those samples exactly."""
        sps = SPS
        f = np.array([10.0, 100.0, 1.0e3, 1.0e4, 1.0e5])
        plant = Component("Plant", sps, tf="0.2/(1 - 0.8*z**-1)", domain="z")
        h_ref = _independent_discrete_response(plant.nume, plant.deno, f, sps)

        frd = FRDComponent("PlantFRD", sps=sps, f=f, response=plant.TF(f=f))
        np.testing.assert_array_equal(frd.response, plant.TF(f=f))
        np.testing.assert_array_equal(frd.TF(f=f), frd.response)
        np.testing.assert_array_equal(frd.TF(f=f), h_ref)
        np.testing.assert_array_equal(plant.TF(f=f), h_ref)

    def test_loop_with_frd_matches_analytic_loop(self):
        """LOOP products with an FRD plant match an analytic plant at the samples."""
        sps = SPS
        f = np.array([10.0, 100.0, 1.0e3, 1.0e4, 1.0e5])
        plant = Component("Plant", sps, tf="0.2/(1 - 0.8*z**-1)", domain="z")
        ctrl = PIControllerComponent(
            "Controller", sps=sps, Kp=2.0, Ki=0.3, gain_scale="linear"
        )
        h_plant = _independent_discrete_response(plant.nume, plant.deno, f, sps)
        h_ctrl = _independent_discrete_response(ctrl.nume, ctrl.deno, f, sps)
        g_ref = h_plant * h_ctrl

        frd = FRDComponent("Plant", sps=sps, f=f, response=plant.TF(f=f))
        loop_frd = LOOP(sps, [frd, ctrl])
        loop_analytic = LOOP(
            sps,
            [
                Component("Plant", sps, tf="0.2/(1 - 0.8*z**-1)", domain="z"),
                PIControllerComponent(
                    "Controller", sps=sps, Kp=2.0, Ki=0.3, gain_scale="linear"
                ),
            ],
        )

        np.testing.assert_array_equal(frd.TF(f=f), h_plant)
        np.testing.assert_allclose(loop_frd.Gf(f=f), g_ref, rtol=0.0, atol=0.0)
        np.testing.assert_allclose(
            loop_frd.Hf(f=f), g_ref / (1.0 + g_ref), rtol=0.0, atol=0.0
        )
        np.testing.assert_allclose(
            loop_frd.Ef(f=f), 1.0 / (1.0 + g_ref), rtol=0.0, atol=0.0
        )
        np.testing.assert_allclose(
            loop_frd.Gf(f=f), loop_analytic.Gf(f=f), rtol=0.0, atol=0.0
        )
        np.testing.assert_allclose(
            loop_frd.Hf(f=f), loop_analytic.Hf(f=f), rtol=0.0, atol=0.0
        )
        np.testing.assert_allclose(
            loop_frd.Ef(f=f), loop_analytic.Ef(f=f), rtol=0.0, atol=0.0
        )


class TestFRDLogInterpolation:
    """Tests for log-frequency interpolation of magnitude and phase."""

    def test_exact_samples_still_return_exactly(self):
        """Queries at the stored frequencies return the stored samples."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response, interp="log")
        np.testing.assert_array_equal(plant.TF(f=f), response)
        np.testing.assert_array_equal(plant.TF(f=f[::-1]), response[::-1])
        assert plant.TF(f=f[2]) == response[2]

    def test_interpolates_log_magnitude_and_unwrapped_phase(self):
        """A log-frequency midpoint is the geometric mean of magnitude and phase."""
        f = np.array([1.0, 100.0])
        mag = np.array([1.0, 0.01])
        phase = np.deg2rad(np.array([170.0, -170.0]))
        response = mag * np.exp(1j * phase)
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response, interp="log")

        h_mid = plant.TF(f=10.0)
        expected_mag = 0.1
        expected_phase = np.deg2rad(180.0)
        np.testing.assert_allclose(np.abs(h_mid), expected_mag, rtol=1e-12, atol=0.0)
        np.testing.assert_allclose(
            np.unwrap([phase[0], np.angle(h_mid)])[1],
            expected_phase,
            rtol=0.0,
            atol=1e-12,
        )

    def test_interpolates_a_mixed_query_in_stored_order(self):
        """Exact samples and interior frequencies can be requested together."""
        f = np.array([1.0, 10.0, 100.0])
        response = np.array([1.0 + 0.0j, 0.5 - 0.5j, 0.1 - 0.1j])
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        query = np.array([100.0, np.sqrt(10.0), 1.0])
        values = plant.TF(f=query)
        np.testing.assert_array_equal(values[0], response[2])
        np.testing.assert_array_equal(values[2], response[0])
        interior = plant.TF(f=np.sqrt(10.0))
        np.testing.assert_allclose(values[1], interior)

    def test_out_of_band_query_raises_when_extrapolation_is_off(self):
        """A frequency outside the measured band raises ValueError."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        with pytest.raises(ValueError, match="outside that band"):
            plant.TF(f=np.array([0.5]))
        with pytest.raises(ValueError, match="Extrapolation is off"):
            plant.TF(f=np.array([2.0e3]))

    def test_rejects_unknown_interp(self):
        """interp must be 'log' or None."""
        f, response = _samples()
        with pytest.raises(ValueError, match="interp must be"):
            FRDComponent("Plant", sps=SPS, f=f, response=response, interp="linear")

    def test_deepcopy_keeps_interp(self):
        """A deep copy keeps the interpolation mode."""
        f, response = _samples()
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response, interp="log")
        copied = copy.deepcopy(plant)
        assert copied.interp == "log"
        np.testing.assert_allclose(copied.TF(f=3.0), plant.TF(f=3.0))


def _integrator_samples(f):
    """Analytic integrator response 1/(j 2π f) at `f`."""
    return 1.0 / (1j * 2.0 * np.pi * np.asarray(f, dtype=float))


class TestFRDPowerExtrapolation:
    """Tests for power-law extrapolation outside the measured band."""

    def test_exact_samples_still_return_exactly(self):
        """Extrapolation does not change the stored sample values."""
        f = np.array([10.0, 100.0, 1.0e3])
        response = _integrator_samples(f)
        plant = FRDComponent(
            "Plant",
            sps=SPS,
            f=f,
            response=response,
            interp="log",
            extrapolate="power",
            power=-1.0,
        )
        np.testing.assert_array_equal(plant.TF(f=f), response)
        assert plant.TF(f=f[1]) == response[1]

    def test_extrapolates_an_integrator_below_and_above_the_band(self):
        """A power=-1 tail continues 1/(j 2π f) outside the samples."""
        f = np.array([10.0, 100.0, 1.0e3])
        plant = FRDComponent(
            "Plant",
            sps=SPS,
            f=f,
            response=_integrator_samples(f),
            interp="log",
            extrapolate="power",
            power=-1.0,
        )
        query = np.array([1.0, 5.0, 2.0e3, 1.0e4])
        np.testing.assert_allclose(
            plant.TF(f=query),
            _integrator_samples(query),
            rtol=1e-12,
            atol=0.0,
        )

    def test_extrapolation_off_raises_outside_the_band(self):
        """Without extrapolate='power', an out-of-band query raises ValueError."""
        f, response = _samples()
        plant = FRDComponent(
            "Plant", sps=SPS, f=f, response=response, interp="log", extrapolate=None
        )
        with pytest.raises(ValueError, match="Extrapolation is off"):
            plant.TF(f=0.5)
        with pytest.raises(ValueError, match="extrapolate='power'"):
            plant.TF(f=2.0e3)

    def test_loop_evaluates_outside_the_measured_band(self):
        """A LOOP with an extrapolated FRD accepts a grid beyond the samples."""
        f = np.array([10.0, 100.0, 1.0e3])
        plant = FRDComponent(
            "Plant",
            sps=SPS,
            f=f,
            response=_integrator_samples(f),
            interp="log",
            extrapolate="power",
            power=-1.0,
        )
        ctrl = PIControllerComponent(
            "Controller", sps=SPS, Kp=2.0, Ki=0.3, gain_scale="linear"
        )
        loop = LOOP(SPS, [plant, ctrl])
        query = np.geomspace(1.0, 1.0e4, 11)
        g = loop.Gf(f=query)
        expected = plant.TF(f=query) * ctrl.TF(f=query)
        np.testing.assert_allclose(g, expected)
        np.testing.assert_allclose(loop.Hf(f=query), expected / (1.0 + expected))
        np.testing.assert_allclose(loop.Ef(f=query), 1.0 / (1.0 + expected))

    def test_rejects_unknown_extrapolate(self):
        """extrapolate must be 'power' or None."""
        f, response = _samples()
        with pytest.raises(ValueError, match="extrapolate must be"):
            FRDComponent(
                "Plant",
                sps=SPS,
                f=f,
                response=response,
                extrapolate="linear",
            )

    def test_deepcopy_keeps_extrapolate_and_power(self):
        """A deep copy keeps the extrapolation mode and the power."""
        f = np.array([10.0, 100.0, 1.0e3])
        plant = FRDComponent(
            "Plant",
            sps=SPS,
            f=f,
            response=_integrator_samples(f),
            extrapolate="power",
            power=-1.0,
        )
        copied = copy.deepcopy(plant)
        assert copied.extrapolate == "power"
        assert copied.power == -1.0
        np.testing.assert_allclose(copied.TF(f=1.0), plant.TF(f=1.0))


def _analytic_one_pole(f, fc=100.0):
    """Continuous one-pole response 1 / (1 + j f / fc)."""
    freq = np.asarray(f, dtype=float)
    return 1.0 / (1.0 + 1j * freq / fc)


class TestFRDInterpolationAndExtrapolationError:
    """Measure interpolation and extrapolation error against analytic responses."""

    def test_error_against_analytic_response(self):
        """Print interpolation and extrapolation error and check tolerances."""
        interp_abs_tol = 0.04
        interp_rel_tol = 0.05
        extrap_abs_tol = 1.0e-12
        extrap_rel_tol = 1.0e-12

        f_samples = np.geomspace(10.0, 1.0e4, 9)
        plant = FRDComponent(
            "Plant",
            sps=SPS,
            f=f_samples,
            response=_analytic_one_pole(f_samples),
            interp="log",
        )
        f_interp = np.sqrt(f_samples[:-1] * f_samples[1:])
        h_interp = plant.TF(f=f_interp)
        h_interp_ref = _analytic_one_pole(f_interp)
        interp_abs = float(np.max(np.abs(h_interp - h_interp_ref)))
        interp_rel = float(
            np.max(np.abs(h_interp - h_interp_ref) / np.abs(h_interp_ref))
        )
        print(f"interpolation max abs error: {interp_abs:.6e}")
        print(f"interpolation max rel error: {interp_rel:.6e}")
        assert interp_abs < interp_abs_tol
        assert interp_rel < interp_rel_tol

        f_band = np.geomspace(10.0, 1.0e3, 7)
        extrapolated = FRDComponent(
            "Plant",
            sps=SPS,
            f=f_band,
            response=_integrator_samples(f_band),
            interp="log",
            extrapolate="power",
            power=-1.0,
        )
        f_extrap = np.array([1.0, 3.0, 3.0e3, 1.0e4])
        h_extrap = extrapolated.TF(f=f_extrap)
        h_extrap_ref = _integrator_samples(f_extrap)
        extrap_abs = float(np.max(np.abs(h_extrap - h_extrap_ref)))
        extrap_rel = float(
            np.max(np.abs(h_extrap - h_extrap_ref) / np.abs(h_extrap_ref))
        )
        print(f"extrapolation max abs error: {extrap_abs:.6e}")
        print(f"extrapolation max rel error: {extrap_rel:.6e}")
        assert extrap_abs < extrap_abs_tol
        assert extrap_rel < extrap_rel_tol
        np.testing.assert_array_equal(
            extrapolated.TF(f=f_band), extrapolated.response
        )


class TestFRDToRational:
    """Tests for fitting a rational model to FRD samples."""

    def test_returns_component_and_fit_error(self):
        """to_rational returns a rational Component and the sample error."""
        f = np.geomspace(10.0, 1.0e5, 80)
        s = 1j * 2.0 * np.pi * f
        response = 1.0 / (1.0 + s / (2.0 * np.pi * 1.0e3))
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        fit = plant.to_rational(order=6)
        assert isinstance(fit, RationalFit)
        assert isinstance(fit.component, Component)
        assert fit.component.TE is not None
        assert fit.component.nume is not None
        assert fit.component.deno is not None
        assert fit.rms_error >= 0.0
        assert fit.max_rel_error >= 0.0
        fitted = fit.component.TF(f=f)
        delta = fitted - response
        np.testing.assert_allclose(
            fit.rms_error, float(np.sqrt(np.mean(np.abs(delta) ** 2)))
        )

    def test_recover_known_rational_response(self):
        """Poles, residues, and the response of a known model are recovered."""
        poles_true = np.array([-5.0, -100.0 + 500.0j, -100.0 - 500.0j])
        residues_true = np.array([2.0, 30.0 + 40.0j, 30.0 - 40.0j])
        d_true = 0.5
        f = np.geomspace(1.0, 1.0e4, 120)
        s = 1j * 2.0 * np.pi * f
        response = d_true + np.sum(
            residues_true[:, None] / (s - poles_true[:, None]),
            axis=0,
        )
        plant = FRDComponent("Plant", sps=SPS, f=f, response=response)
        fit = plant.to_rational(order=6)
        fitted = np.asarray(fit.component.TF(f=f), dtype=complex)
        rel = np.abs(fitted - response) / np.abs(response)
        max_rel = float(np.max(rel))
        rms_rel = float(np.sqrt(np.mean(rel ** 2)))
        print(f"rational fit max rel error: {max_rel:.6e}")
        print(f"rational fit rms rel error: {rms_rel:.6e}")
        print(f"rational fit rms abs error: {fit.rms_error:.6e}")
        print(f"rational fit reported max rel error: {fit.max_rel_error:.6e}")

        pole_tol = 1e-6
        residue_tol = 1e-6
        response_rtol = 1e-6
        recovered_poles = np.sort_complex(fit.component._fit_poles)
        expected_poles = np.sort_complex(poles_true)
        np.testing.assert_allclose(
            recovered_poles, expected_poles, rtol=pole_tol, atol=pole_tol
        )
        recovered_residues = []
        for pole in poles_true:
            index = int(np.argmin(np.abs(fit.component._fit_poles - pole)))
            recovered_residues.append(fit.component._fit_residues[index])
        np.testing.assert_allclose(
            recovered_residues,
            residues_true,
            rtol=residue_tol,
            atol=residue_tol,
        )
        np.testing.assert_allclose(fitted, response, rtol=response_rtol, atol=1e-8)
        assert max_rel < response_rtol
        assert fit.max_rel_error < response_rtol
