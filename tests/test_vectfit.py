"""Tests for the public vector-fitting interface."""

import numpy as np

from loopkit.vectfit3 import dim_errorCheck, opts, opts_errorCheck, vectfit


def _quiet_opts(**overrides):
    local = dict(opts)
    local["spy1"] = False
    local["spy2"] = False
    local["errplot"] = False
    local.update(overrides)
    return local


def test_docs_example_fits_a_one_pole_low_pass():
    """The documented one-pole example returns the published shapes."""
    f = np.logspace(1, 5, 200)
    s = 1j * 2 * np.pi * f
    w0 = 2 * np.pi * 1e3
    response = 1 / (1 + s / w0)
    poles0 = np.array([-2 * np.pi * 1e2, -2 * np.pi * 1e4], dtype=complex)
    weights = np.ones(f.size)
    ser, poles, rmserr, fit = vectfit(
        response, s, poles0, weights, opts=_quiet_opts()
    )
    assert poles.shape == (2,)
    assert fit.shape == (1, 200)
    assert float(rmserr) < 1e-10
    assert set(ser) >= {"A", "B", "C", "D", "E"}


def test_recovers_known_poles_and_residues():
    """Iterated relocation recovers a known three-pole rational response."""
    poles_true = np.array([-5.0, -100 + 500j, -100 - 500j])
    residues_true = np.array([2.0, 30 + 40j, 30 - 40j])
    f = np.logspace(0, 4, 101)
    s = 2j * np.pi * f
    response = 0.5 + np.sum(
        residues_true[:, None] / (s - poles_true[:, None]), axis=0
    )
    poles = -2 * np.pi * np.logspace(0, 4, 3, dtype=np.complex128)
    weights = np.ones(f.size)
    local = _quiet_opts(asymp=2)
    ser = None
    rmserr = None
    for _ in range(6):
        ser, poles, rmserr, fit = vectfit(
            response, s, poles, weights, opts=local
        )
    recovered = np.sort_complex(poles)
    expected = np.sort_complex(poles_true)
    np.testing.assert_allclose(recovered, expected, rtol=1e-8, atol=1e-6)
    np.testing.assert_allclose(ser["C"].reshape(-1), residues_true, rtol=1e-8, atol=1e-6)
    np.testing.assert_allclose(ser["D"], [0.5], rtol=1e-8, atol=1e-8)
    assert float(rmserr) < 1e-10
    np.testing.assert_allclose(fit.reshape(-1), response, rtol=1e-8, atol=1e-8)


def test_illegal_options_and_shapes_return_false():
    """Failed option or dimension checks print a message and return False."""
    f = np.array([1.0, 2.0, 3.0])
    s = 1j * 2 * np.pi * f
    response = np.ones_like(s)
    poles = np.array([-1.0, -10.0])
    weights = np.ones(f.size)
    bad = _quiet_opts()
    bad["asymp"] = 4
    assert opts_errorCheck(bad) is True
    assert vectfit(response, s, poles, weights, opts=bad) is False
    assert dim_errorCheck(response, s[:-1], poles, weights) is True
    assert vectfit(response, s[:-1], poles, weights, opts=_quiet_opts()) is False
