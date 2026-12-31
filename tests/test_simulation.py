"""Tests for loopkit.simulation deprecations."""

import warnings

import numpy as np
import pytest

from loopkit.component import Component
from loopkit.components import MultiplierComponent
from loopkit.dimension import Dimension
from loopkit.loop import LOOP
from loopkit.simulation import old_parameter_sweep_1d, parameter_sweep_1d


SPS = 1000.0


def _sweep_loop():
    plant = Component("Plant", SPS, tf="1/(s + 1)", domain="s")
    gain = MultiplierComponent("Gain", SPS, 1.0, Dimension(dimensionless=True))
    loop = LOOP(SPS, [plant, gain], name="Sweep")
    loop.register_component_properties()
    return loop


def test_old_parameter_sweep_1d_warns_and_keeps_result():
    """old_parameter_sweep_1d warns that it will be removed."""
    loop = _sweep_loop()
    frfr = np.logspace(-1, 2, 16)
    noise = np.full(frfr.shape, 1e-3)
    space = [0.5, 1.0]

    with pytest.warns(
        DeprecationWarning,
        match="old_parameter_sweep_1d is deprecated and will be removed",
    ):
        ugf, margin, rms, asd = old_parameter_sweep_1d(
            loop, frfr, noise, "Gain", "gain", space, "Plant", "Gain"
        )

    with pytest.warns(DeprecationWarning, match="Use parameter_sweep_1d"):
        ugf_again, margin_again, rms_again, asd_again = old_parameter_sweep_1d(
            loop, frfr, noise, "Gain", "gain", space, "Plant", "Gain"
        )

    np.testing.assert_allclose(ugf, ugf_again)
    np.testing.assert_allclose(margin, margin_again)
    np.testing.assert_allclose(rms, rms_again)
    np.testing.assert_allclose(asd, asd_again)
    assert asd.shape == (len(frfr), len(space))
    assert loop.Gain_gain == pytest.approx(1.0)


def test_parameter_sweep_1d_raises_no_old_sweep_warning():
    """The replacement sweep does not emit the old_parameter_sweep_1d warning."""
    loop = _sweep_loop()
    frfr = np.logspace(-1, 2, 16)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        parameter_sweep_1d(loop, "Gain_gain", [0.5, 1.0], frfr)
    messages = [
        str(item.message)
        for item in caught
        if issubclass(item.category, DeprecationWarning)
    ]
    assert not any("old_parameter_sweep_1d" in message for message in messages)
