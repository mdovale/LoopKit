"""Tests for NPROLaserLock noise propagation."""

import warnings

import numpy as np
import pytest

from loopkit.loops import NPROLaserLock, PLL


SPS = 1e6


@pytest.fixture
def npro_lock():
    """Small NPRO lock used for noise-path tests."""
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
    )


def _assert_same_noise_result(actual, expected):
    np.testing.assert_allclose(actual[0], expected[0])
    assert actual[1] == expected[1]
    np.testing.assert_allclose(actual[2]["mag"], expected[2]["mag"])
    np.testing.assert_allclose(actual[2]["phase"], expected[2]["phase"])
    assert actual[3] == pytest.approx(expected[3])


def test_npro_default_noise_matches_combined_sensitivity(npro_lock):
    """Omitting _from and _to still returns the combined closed-loop sensitivity."""
    f = np.logspace(0, 4, 50)
    asd = np.full(f.shape, 1e-3)
    asd_prop, unit, bode, rms = npro_lock.noise_propagation_asd(f, asd)
    expected = np.abs(1 / (1 + npro_lock.Gf(f=f))) * asd
    np.testing.assert_allclose(asd_prop, expected)
    np.testing.assert_allclose(bode["mag"], np.abs(1 / (1 + npro_lock.Gf(f=f))))
    assert unit.unit_string() == ""
    assert rms >= 0


def test_npro_noise_path_matches_pzt_loop(npro_lock):
    """A PZT path matches LOOP.noise_propagation_asd on the PZT loop."""
    f = np.logspace(0, 4, 50)
    asd = np.full(f.shape, 1e-3)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        npro_result = npro_lock.noise_propagation_asd(
            f, asd, _from="Fpll", _to="pztFcond"
        )
    messages = [
        str(item.message)
        for item in caught
        if issubclass(item.category, DeprecationWarning)
    ]
    assert not any("currently ignores _from and _to" in message for message in messages)
    loop_result = npro_lock.pzt.noise_propagation_asd(
        f, asd, _from="Fpll", _to="pztFcond"
    )
    _assert_same_noise_result(npro_result, loop_result)


def test_npro_noise_path_matches_temp_loop(npro_lock):
    """A temperature path matches LOOP.noise_propagation_asd on the temp loop."""
    f = np.logspace(0, 4, 50)
    asd = np.full(f.shape, 1e-3)
    npro_result = npro_lock.noise_propagation_asd(
        f, asd, _from="Fpll", _to="tempFcond"
    )
    loop_result = npro_lock.temp.noise_propagation_asd(
        f, asd, _from="Fpll", _to="tempFcond"
    )
    _assert_same_noise_result(npro_result, loop_result)


def test_npro_noise_to_only_matches_inner_loop(npro_lock):
    """Passing only _to uses the inner loop that owns that node."""
    f = np.logspace(0, 4, 40)
    asd = np.full(f.shape, 1e-3)
    npro_pzt = npro_lock.noise_propagation_asd(f, asd, _to="pztFcond")
    loop_pzt = npro_lock.pzt.noise_propagation_asd(f, asd, _to="pztFcond")
    _assert_same_noise_result(npro_pzt, loop_pzt)

    npro_temp = npro_lock.noise_propagation_asd(f, asd, _to="tempFcond")
    loop_temp = npro_lock.temp.noise_propagation_asd(f, asd, _to="tempFcond")
    _assert_same_noise_result(npro_temp, loop_temp)


def test_npro_shared_path_matches_pzt_loop(npro_lock):
    """A path whose nodes exist on both loops follows the PZT loop."""
    f = np.logspace(0, 4, 40)
    asd = np.full(f.shape, 1e-3)
    npro_result = npro_lock.noise_propagation_asd(
        f, asd, _from="Fpll", _to="DSP"
    )
    loop_result = npro_lock.pzt.noise_propagation_asd(
        f, asd, _from="Fpll", _to="DSP"
    )
    _assert_same_noise_result(npro_result, loop_result)
    temp_result = npro_lock.temp.noise_propagation_asd(
        f, asd, _from="Fpll", _to="DSP"
    )
    assert not np.allclose(npro_result[0], temp_result[0])


def test_npro_noise_without_path_arguments_raises_no_warning(npro_lock):
    """Omitting _from and _to does not warn."""
    f = np.logspace(0, 4, 20)
    asd = np.full(f.shape, 1e-3)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        npro_lock.noise_propagation_asd(f, asd)
        npro_lock.noise_propagation_asd(f, asd, _from="Fpll", _to="DSP")
    messages = [
        str(item.message)
        for item in caught
        if issubclass(item.category, DeprecationWarning)
    ]
    assert not any("currently ignores _from and _to" in message for message in messages)
