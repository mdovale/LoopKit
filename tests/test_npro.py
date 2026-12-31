"""Regression lock for NPROLaserLock noise outputs."""

import numpy as np
import pytest

from loopkit.dimension import Dimension
from loopkit.loops import NPROLaserLock, PLL


SPS = 1e6
F = np.array([1.0, 10.0, 100.0, 1.0e3, 1.0e4])
ASD = np.array([1.0e-3, 2.0e-3, 3.0e-3, 4.0e-3, 5.0e-3])
RTOL = 1e-14
ATOL = 0.0


def _npro(mode="frequency"):
    pll = PLL(sps=SPS, Amp=0.5, Cshift=2, Klf=4.0, Kp=3, Ki=1, n_reg=4)
    return NPROLaserLock(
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
        mode=mode,
    )


# Values captured from NPROLaserLock.noise_propagation_asd on main
# before the NoiseBudget refactor. Frequency grid F, input ASD, and
# the returned spectrum, Bode magnitude, Bode phase, and RMS.
LOCKED = {
    "combined": {
        "unit": "",
        "asd": np.array(
            [
                2.0879529028946247e-15,
                7.952310477813053e-12,
                1.1844644935567571e-09,
                1.593834713259434e-07,
                3.833360112188708e-05,
            ]
        ),
        "mag": np.array(
            [
                2.0879529028946247e-12,
                3.976155238906526e-09,
                3.948214978522524e-07,
                3.984586783148585e-05,
                0.007666720224377415,
            ]
        ),
        "phase": np.array(
            [
                -2.2870697720113564e-05,
                3.104580647468985,
                -3.122889664669468,
                -2.954774260658765,
                -1.6765766689311403,
            ]
        ),
        "rms": 0.0025715205877784295,
    },
    "pzt": {
        "unit": "cycle*cycle/s*rad*s*V",
        "asd": np.array(
            [
                5.000000047047436e-10,
                1.0000009409514668e-08,
                1.5001411427238655e-07,
                2.0188190194601664e-06,
                4.8454127611142e-05,
            ]
        ),
        "mag": np.array(
            [
                5.000000047047436e-07,
                5.0000047047573335e-06,
                5.0004704757462185e-05,
                0.0005047047548650416,
                0.0096908255222284,
            ]
        ),
        "phase": np.array(
            [
                1.571012034766599,
                1.5729534058312238,
                1.5923665254046886,
                1.7859099210631657,
                -2.945649290786636,
            ]
        ),
        "rms": 0.0032535052920977334,
    },
    "temp": {
        "unit": "cycle*cycle*cycle*cycle/s*rad*s*rad*s*s*rad*V",
        "asd": np.array(
            [
                9.99996858410852e-07,
                0.0010099936962681762,
                1.4997550808189608,
                2.0159034347414377,
                0.02515085447482817,
            ]
        ),
        "mag": np.array(
            [
                0.0009999968584108521,
                0.5049968481340881,
                499.91836027298694,
                503.97585868535947,
                5.030170894965634,
            ]
        ),
        "phase": np.array(
            [
                -3.1415738040352634,
                -1.7699144405500786,
                -1.5985149718681353,
                -3.109148002810181,
                -2.808453012113214,
            ]
        ),
        "rms": 145.7133242979805,
    },
    "phase": {
        "unit": "",
        "asd": np.array(
            [
                2.0894210440903054e-21,
                7.952362562557524e-17,
                1.1844641412079207e-13,
                1.5937696804683e-10,
                3.829229387149147e-07,
            ]
        ),
        "mag": np.array(
            [
                2.0894210440903053e-18,
                3.976181281278762e-14,
                3.948213804026402e-11,
                3.98442420117075e-08,
                7.658458774298294e-05,
            ]
        ),
        "phase": np.array(
            [
                1.5708014496257585,
                -1.607525631783715,
                -1.5492659138623461,
                -1.3557109617178817,
                0.16933253612614144,
            ]
        ),
        "rms": 2.5687254080737088e-05,
    },
}


def _assert_locked(result, locked):
    asd_prop, unit, bode, rms = result
    np.testing.assert_allclose(asd_prop, locked["asd"], rtol=RTOL, atol=ATOL)
    assert unit.unit_string() == locked["unit"]
    np.testing.assert_allclose(bode["mag"], locked["mag"], rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(bode["phase"], locked["phase"], rtol=RTOL, atol=ATOL)
    assert rms == pytest.approx(locked["rms"], rel=RTOL, abs=ATOL)


def test_npro_combined_noise_matches_locked_result():
    """Combined closed-loop sensitivity matches the locked spectrum."""
    result = _npro().noise_propagation_asd(F, ASD)
    _assert_locked(result, LOCKED["combined"])


def test_npro_combined_noise_keeps_input_unit():
    """A non-default input unit is returned unchanged on the combined path."""
    result = _npro().noise_propagation_asd(F, ASD, unit=Dimension(["Hz"]))
    locked = dict(LOCKED["combined"])
    locked["unit"] = "Hz"
    _assert_locked(result, locked)


def test_npro_pzt_path_matches_locked_result():
    """A PZT path matches the locked inner-loop spectrum."""
    result = _npro().noise_propagation_asd(F, ASD, _from="Fpll", _to="pztFcond")
    _assert_locked(result, LOCKED["pzt"])


def test_npro_temp_path_matches_locked_result():
    """A temperature path matches the locked inner-loop spectrum."""
    result = _npro().noise_propagation_asd(F, ASD, _from="Fpll", _to="tempFcond")
    _assert_locked(result, LOCKED["temp"])


def test_npro_phase_mode_matches_locked_result():
    """Phase-mode combined sensitivity matches the locked spectrum."""
    result = _npro(mode="phase").noise_propagation_asd(F, ASD)
    _assert_locked(result, LOCKED["phase"])
