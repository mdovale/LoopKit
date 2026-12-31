"""Unit tests for loopkit controller components."""

import copy
import inspect
import warnings

import numpy as np
import pytest

from loopkit.components import (
    DoubleIntegratorComponent,
    PIControllerComponent,
    PIIControllerComponent,
)
from loopkit.loops import MultiRateLaserLock, NPROLaserLock, PLL


# -----------------------------------------------------------------------------
# Fixtures
# -----------------------------------------------------------------------------

SPS = 20e6  # Sample rate (Hz) - Simulink PLL fLoop


# -----------------------------------------------------------------------------
# PIControllerComponent gain_scale tests
# -----------------------------------------------------------------------------


class TestPIControllerGainScale:
    """Tests for PIControllerComponent gain_scale (log2 vs linear)."""

    def test_pi_controller_linear_gains(self):
        """Kp=5000, Ki=4000 with gain_scale='linear' produces correct TF."""
        pi = PIControllerComponent(
            "PI",
            sps=SPS,
            Kp=5000.0,
            Ki=4000.0,
            gain_scale="linear",
        )
        assert pi.Kp == pytest.approx(5000.0)
        assert pi.Ki == pytest.approx(4000.0)
        assert pi.gain_scale == "linear"
        # PI TF from control.parallel: (Kp - (Kp-Ki)*z^-1)/(1-z^-1)
        expected_nume = np.array([5000.0, -1000.0])
        expected_deno = np.array([1.0, -1.0])
        np.testing.assert_array_almost_equal(pi.nume, expected_nume)
        np.testing.assert_array_almost_equal(pi.deno, expected_deno)

    def test_pi_controller_log2_gains_unchanged(self):
        """Explicit gain_scale='log2' preserves the log2 interpretation."""
        # log2(5000) ≈ 12.29, log2(4000) ≈ 11.97
        pi = PIControllerComponent(
            "PI",
            sps=SPS,
            Kp=np.log2(5000),
            Ki=np.log2(4000),
            gain_scale="log2",
        )
        assert pi.Kp == pytest.approx(5000.0, rel=1e-10)
        assert pi.Ki == pytest.approx(4000.0, rel=1e-10)
        assert pi.gain_scale == "log2"
        expected_nume = np.array([5000.0, -1000.0])
        expected_deno = np.array([1.0, -1.0])
        np.testing.assert_array_almost_equal(pi.nume, expected_nume)
        np.testing.assert_array_almost_equal(pi.deno, expected_deno)

    def test_pi_controller_linear_equals_log2_same_effective_gains(self):
        """Linear and log2 produce identical TF when effective gains match."""
        pi_linear = PIControllerComponent(
            "PI", sps=SPS, Kp=5000, Ki=4000, gain_scale="linear"
        )
        pi_log2 = PIControllerComponent(
            "PI", sps=SPS, Kp=np.log2(5000), Ki=np.log2(4000), gain_scale="log2"
        )
        np.testing.assert_array_almost_equal(pi_linear.nume, pi_log2.nume)
        np.testing.assert_array_almost_equal(pi_linear.deno, pi_log2.deno)

    def test_pi_controller_linear_setter(self):
        """Kp/Ki setters with gain_scale='linear' accept direct values."""
        pi = PIControllerComponent(
            "PI", sps=SPS, Kp=100, Ki=50, gain_scale="linear"
        )
        pi.Kp = 200
        pi.Ki = 100
        assert pi.Kp == pytest.approx(200.0)
        assert pi.Ki == pytest.approx(100.0)
        # PI TF: (Kp - (Kp-Ki)*z^-1)/(1-z^-1) -> [200, -100]
        expected_nume = np.array([200.0, -100.0])
        np.testing.assert_array_almost_equal(pi.nume, expected_nume)

    def test_pi_controller_log2_setter(self):
        """Kp/Ki setters with gain_scale='log2' accept log2 exponents."""
        # 2^4=16, 2^2=4
        pi = PIControllerComponent(
            "PI", sps=SPS, Kp=4, Ki=2, gain_scale="log2"
        )
        pi.Kp = 5  # 2^5 = 32
        pi.Ki = 3  # 2^3 = 8
        assert pi.Kp == pytest.approx(32.0)
        assert pi.Ki == pytest.approx(8.0)

    def test_pi_controller_gain_scale_invalid_raises(self):
        """Invalid gain_scale raises ValueError."""
        with pytest.raises(ValueError, match="gain_scale must be"):
            PIControllerComponent(
                "PI", sps=SPS, Kp=1, Ki=1, gain_scale="invalid"
            )

    def test_pi_controller_deepcopy_preserves_gain_scale(self):
        """Deep copy preserves gain_scale and effective gains."""
        pi = PIControllerComponent(
            "PI", sps=SPS, Kp=5000, Ki=4000, gain_scale="linear"
        )
        pi_copy = copy.deepcopy(pi)
        assert pi_copy.gain_scale == "linear"
        assert pi_copy.Kp == pytest.approx(5000.0)
        assert pi_copy.Ki == pytest.approx(4000.0)
        np.testing.assert_array_almost_equal(pi.nume, pi_copy.nume)
        np.testing.assert_array_almost_equal(pi.deno, pi_copy.deno)


def _gain_scale_warnings(caught):
    return [
        item
        for item in caught
        if issubclass(item.category, DeprecationWarning)
        and "gain_scale" in str(item.message)
    ]


class TestGainScaleDefault:
    """Omitting gain_scale uses linear gains and raises no warning."""

    def test_pi_omitted_gain_scale_is_linear(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            pi = PIControllerComponent("PI", sps=SPS, Kp=4, Ki=2)
        assert _gain_scale_warnings(caught) == []
        assert pi.gain_scale == "linear"
        assert pi.Kp == pytest.approx(4.0)
        assert pi.Ki == pytest.approx(2.0)

    def test_explicit_log2_still_works(self):
        pi = PIControllerComponent(
            "PI", sps=SPS, Kp=4, Ki=2, gain_scale="log2"
        )
        ii = DoubleIntegratorComponent(
            "II", SPS, Ki=3, Kii=1, extrapolate=(False, 1e2), gain_scale="log2"
        )
        pii = PIIControllerComponent(
            "PII", SPS, Kp=3, Ki=1, Kii=0, gain_scale="log2"
        )
        assert pi.gain_scale == "log2"
        assert pi.Kp == pytest.approx(16.0)
        assert pi.Ki == pytest.approx(4.0)
        assert ii.Ki == pytest.approx(8.0)
        assert ii.Kii == pytest.approx(2.0)
        assert pii.Kp == pytest.approx(8.0)
        assert pii.Ki == pytest.approx(2.0)
        assert pii.Kii == pytest.approx(1.0)

    def test_explicit_gain_scale_raises_no_warning(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            PIControllerComponent(
                "PI", sps=SPS, Kp=4, Ki=2, gain_scale="log2"
            )
            PIControllerComponent(
                "PI", sps=SPS, Kp=16, Ki=4, gain_scale="linear"
            )
            DoubleIntegratorComponent(
                "II", SPS, 8.0, 2.0, (False, 1e2), gain_scale="linear"
            )
            PIIControllerComponent(
                "PII", SPS, 8.0, 2.0, 1.0, gain_scale="linear"
            )
        assert _gain_scale_warnings(caught) == []

    def test_linear_double_integrator_and_pii_use_direct_gains(self):
        ii = DoubleIntegratorComponent(
            "II", SPS, Ki=8.0, Kii=2.0, extrapolate=(False, 1e2),
            gain_scale="linear",
        )
        pii = PIIControllerComponent(
            "PII", SPS, Kp=8.0, Ki=2.0, Kii=1.0, gain_scale="linear"
        )
        assert ii.Ki == pytest.approx(8.0)
        assert ii.Kii == pytest.approx(2.0)
        assert pii.Kp == pytest.approx(8.0)
        assert pii.Ki == pytest.approx(2.0)
        assert pii.Kii == pytest.approx(1.0)

    def test_deepcopy_preserves_linear_default(self):
        pi = PIControllerComponent("PI", sps=SPS, Kp=4, Ki=2)
        copied = copy.deepcopy(pi)
        assert copied.gain_scale == "linear"
        assert copied.Kp == pytest.approx(pi.Kp)
        assert copied.Ki == pytest.approx(pi.Ki)

    def test_constructor_defaults_are_linear(self):
        for cls in (
            PIControllerComponent,
            DoubleIntegratorComponent,
            PIIControllerComponent,
        ):
            default = inspect.signature(cls.__init__).parameters["gain_scale"]
            assert default.default == "linear"

    def test_omitted_gain_scale_matches_explicit_linear(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            pi = PIControllerComponent("PI", sps=SPS, Kp=5000, Ki=4000)
            ii = DoubleIntegratorComponent(
                "II", SPS, Ki=8.0, Kii=2.0, extrapolate=(False, 1e2)
            )
            pii = PIIControllerComponent("PII", SPS, Kp=8.0, Ki=2.0, Kii=1.0)
        assert _gain_scale_warnings(caught) == []
        pi_linear = PIControllerComponent(
            "PI", sps=SPS, Kp=5000, Ki=4000, gain_scale="linear"
        )
        ii_linear = DoubleIntegratorComponent(
            "II", SPS, Ki=8.0, Kii=2.0, extrapolate=(False, 1e2),
            gain_scale="linear",
        )
        pii_linear = PIIControllerComponent(
            "PII", SPS, Kp=8.0, Ki=2.0, Kii=1.0, gain_scale="linear"
        )
        assert pi.gain_scale == "linear"
        assert ii.gain_scale == "linear"
        assert pii.gain_scale == "linear"
        np.testing.assert_array_almost_equal(pi.nume, pi_linear.nume)
        np.testing.assert_array_almost_equal(pi.deno, pi_linear.deno)
        np.testing.assert_array_almost_equal(ii.nume, ii_linear.nume)
        np.testing.assert_array_almost_equal(ii.deno, ii_linear.deno)
        np.testing.assert_array_almost_equal(pii.nume, pii_linear.nume)
        np.testing.assert_array_almost_equal(pii.deno, pii_linear.deno)

    def test_omitted_gain_scale_setter_accepts_linear_values(self):
        pi = PIControllerComponent("PI", sps=SPS, Kp=100, Ki=50)
        pi.Kp = 200
        pi.Ki = 100
        assert pi.Kp == pytest.approx(200.0)
        assert pi.Ki == pytest.approx(100.0)

    def test_deepcopy_preserves_explicit_log2(self):
        pi = PIControllerComponent(
            "PI", sps=SPS, Kp=4, Ki=2, gain_scale="log2"
        )
        copied = copy.deepcopy(pi)
        assert copied.gain_scale == "log2"
        assert copied.Kp == pytest.approx(16.0)
        assert copied.Ki == pytest.approx(4.0)
        np.testing.assert_array_almost_equal(pi.nume, copied.nume)
        np.testing.assert_array_almost_equal(pi.deno, copied.deno)

    def test_builtin_loops_do_not_warn_about_gain_scale(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            pll = PLL(
                sps=SPS, Amp=0.5, Cshift=4, Klf=0.5, Kp=2, Ki=3
            )
            npro = NPROLaserLock(
                sps=SPS,
                pll=pll,
                C1=2,
                C2=3,
                Ki1=1.0,
                Kii1=1.0,
                Kp2=1.0,
                Ki2=1.0,
                Kdac=1.0,
                Kc_pzt=2.0,
                Fc_pzt=1e4,
                Ka_pzt=1e6,
                Fa_pzt=1e4,
                Kc_temp=2.0,
                Fc_temp=1.0,
                Ka_temp=1e3,
                Fa_temp=1.0,
                Nreg1=2,
            )
            multirate = MultiRateLaserLock(
                sps_loop=SPS, Amp=0.5, Kp=5000.0, Ki=4000.0
            )
        assert _gain_scale_warnings(caught) == []
        assert pll.components_dict["PI"].gain_scale == "log2"
        assert npro.pzt.components_dict["Fctrl1"].gain_scale == "log2"
        assert npro.temp.components_dict["Fctrl1"].gain_scale == "log2"
        assert npro.temp.components_dict["Fctrl2"].gain_scale == "log2"
        assert multirate.components_dict["PIII"].gain_scale == "linear"
        assert multirate.components_dict["PIII"].Kp == pytest.approx(5000.0)
        assert multirate.components_dict["PIII"].Ki == pytest.approx(4000.0)
