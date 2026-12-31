"""Tests for NPROLaserLock noise propagation."""

import warnings

import numpy as np
import pytest

from loopkit.loops import NPROLaserLock, PLL


SPS = 1e6


@pytest.fixture
def npro_lock():
    """Small NPRO lock used for noise-path deprecation tests."""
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


def test_npro_noise_path_arguments_warn_and_keep_result(npro_lock):
    """Passing _from or _to warns and still ignores the path."""
    f = np.logspace(0, 4, 50)
    asd = np.full(f.shape, 1e-3)
    baseline = npro_lock.noise_propagation_asd(f, asd)

    with pytest.warns(DeprecationWarning, match="currently ignores _from and _to"):
        with_from = npro_lock.noise_propagation_asd(f, asd, _from="Fpll")
    with pytest.warns(DeprecationWarning, match="LoopKit 2.0 will honor"):
        with_to = npro_lock.noise_propagation_asd(f, asd, _to="DSP")
    with pytest.warns(DeprecationWarning, match="_from and _to"):
        with_both = npro_lock.noise_propagation_asd(
            f, asd, _from="Fpll", _to="DSP"
        )

    np.testing.assert_allclose(with_from[0], baseline[0])
    np.testing.assert_allclose(with_to[0], baseline[0])
    np.testing.assert_allclose(with_both[0], baseline[0])
    assert with_both[3] == pytest.approx(baseline[3])


def test_npro_noise_without_path_arguments_raises_no_warning(npro_lock):
    """Omitting _from and _to does not warn."""
    f = np.logspace(0, 4, 20)
    asd = np.full(f.shape, 1e-3)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        npro_lock.noise_propagation_asd(f, asd)
    messages = [
        str(item.message)
        for item in caught
        if issubclass(item.category, DeprecationWarning)
    ]
    assert not any("currently ignores _from and _to" in message for message in messages)
