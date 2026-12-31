"""Unit tests for loopkit.budget."""

import numpy as np
import pytest

from loopkit.budget import NoiseSource
from loopkit.dimension import Dimension


F = np.logspace(-1, 1, 16)
ASD = np.full(F.shape, 1e-3)


def test_noise_source_stores_fields():
    """NoiseSource keeps name, grid, ASD, injection point, and unit."""
    source = NoiseSource(
        "laser frequency", F, ASD, inject="Plant", unit="Hz"
    )
    assert source.name == "laser frequency"
    np.testing.assert_array_equal(source.f, F)
    np.testing.assert_array_equal(source.asd, ASD)
    assert source.inject == "Plant"
    assert source.unit == Dimension(["Hz"])
    assert source.sps is None


def test_noise_source_accepts_dimension_and_default_unit():
    """A Dimension is stored as given; omitted unit is dimensionless."""
    hz = Dimension(["Hz"])
    with_dim = NoiseSource("laser", F, ASD, inject="Plant", unit=hz)
    assert with_dim.unit is hz
    default = NoiseSource("sensor", F, ASD, inject="PD")
    assert default.unit == Dimension(dimensionless=True)


def test_noise_source_copies_arrays():
    """Later edits to the caller arrays do not change the stored source."""
    f = F.copy()
    asd = ASD.copy()
    source = NoiseSource("laser", f, asd, inject="Plant", unit="Hz")
    f[0] = 99.0
    asd[0] = 9.0
    assert source.f[0] == pytest.approx(F[0])
    assert source.asd[0] == pytest.approx(ASD[0])
