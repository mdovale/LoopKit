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


def test_noise_source_parses_compound_unit_strings():
    """Unit strings follow Dimension.unit_string form, including a denominator."""
    source = NoiseSource("sensor", F, ASD, inject="PD", unit="Hz/V")
    assert source.unit == Dimension(["Hz"], ["V"])
    product = NoiseSource("path", F, ASD, inject="PD", unit="cycle*Hz/s")
    assert product.unit == Dimension(["cycle", "Hz"], ["s"])
    empty = NoiseSource("flat", F, ASD, inject="PD", unit="")
    assert empty.unit == Dimension(dimensionless=True)


def test_noise_source_shape_mismatch_raises():
    """ASD length must match the frequency grid."""
    with pytest.raises(ValueError, match="does not match"):
        NoiseSource("laser", F, ASD[:-1], inject="Plant")


def test_noise_source_negative_asd_raises():
    """A negative ASD sample is rejected."""
    asd = ASD.copy()
    asd[3] = -1e-6
    with pytest.raises(ValueError, match="non-negative"):
        NoiseSource("laser", F, asd, inject="Plant")


def test_noise_source_nonfinite_asd_raises():
    """NaN and Inf in the ASD are rejected."""
    asd = ASD.copy()
    asd[0] = np.nan
    with pytest.raises(ValueError, match="finite"):
        NoiseSource("laser", F, asd, inject="Plant")
    asd[0] = np.inf
    with pytest.raises(ValueError, match="finite"):
        NoiseSource("laser", F, asd, inject="Plant")


def test_noise_source_nonincreasing_f_raises():
    """The frequency grid must be strictly increasing."""
    f = np.array([1.0, 2.0, 2.0, 3.0])
    asd = np.ones_like(f)
    with pytest.raises(ValueError, match="strictly increasing"):
        NoiseSource("laser", f, asd, inject="Plant")
    f_down = np.array([3.0, 2.0, 1.0])
    with pytest.raises(ValueError, match="strictly increasing"):
        NoiseSource("laser", f_down, np.ones_like(f_down), inject="Plant")


def test_noise_source_nonfinite_f_raises():
    """Non-finite frequencies are rejected."""
    f = F.copy()
    f[2] = np.nan
    with pytest.raises(ValueError, match="finite"):
        NoiseSource("laser", f, ASD, inject="Plant")


def test_noise_source_empty_name_or_inject_raises():
    """Empty name or injection point raises ValueError."""
    with pytest.raises(ValueError, match="name must be a non-empty string"):
        NoiseSource("  ", F, ASD, inject="Plant")
    with pytest.raises(ValueError, match="inject must be a non-empty string"):
        NoiseSource("laser", F, ASD, inject="")


def test_noise_source_invalid_unit_raises():
    """A unit that is not a Dimension, string, or None raises ValueError."""
    with pytest.raises(ValueError, match="unit must be"):
        NoiseSource("laser", F, ASD, inject="Plant", unit=3)
    with pytest.raises(ValueError, match="at most one '/'"):
        NoiseSource("laser", F, ASD, inject="Plant", unit="Hz/V/s")


def test_noise_source_optional_sps():
    """A positive sample rate is stored; a non-positive rate raises."""
    source = NoiseSource("laser", F, ASD, inject="Plant", sps=1e6)
    assert source.sps == pytest.approx(1e6)
    with pytest.raises(ValueError, match="sps must be a positive number"):
        NoiseSource("laser", F, ASD, inject="Plant", sps=0)
