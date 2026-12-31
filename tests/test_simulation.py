"""Tests for loopkit.simulation."""

import numpy as np
import pytest

from loopkit.component import Component
from loopkit.components import MultiplierComponent
from loopkit.dimension import Dimension
from loopkit.loop import LOOP
import loopkit.simulation as simulation
from loopkit.simulation import parameter_sweep_1d


SPS = 1000.0


def _sweep_loop():
    plant = Component("Plant", SPS, tf="1/(s + 1)", domain="s")
    gain = MultiplierComponent("Gain", SPS, 1.0, Dimension(dimensionless=True))
    loop = LOOP(SPS, [plant, gain], name="Sweep")
    loop.register_component_properties()
    return loop


def test_old_parameter_sweep_1d_raises_attribute_error():
    """Accessing the removed legacy sweep raises AttributeError."""
    with pytest.raises(AttributeError):
        simulation.old_parameter_sweep_1d


def test_parameter_sweep_1d_returns_metrics():
    """parameter_sweep_1d returns ugf and phase margin for each value."""
    loop = _sweep_loop()
    frfr = np.logspace(-1, 2, 16)
    result = parameter_sweep_1d(loop, "Gain_gain", [0.5, 1.0], frfr)

    assert result["parameter_name"] == "Gain_gain"
    np.testing.assert_array_equal(result["parameter_values"], [0.5, 1.0])
    assert result["metrics"]["ugf"].shape == (2,)
    assert result["metrics"]["phase_margin"].shape == (2,)
    assert loop.Gain_gain == pytest.approx(1.0)
