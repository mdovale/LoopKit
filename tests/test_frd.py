"""Unit tests for FRDComponent construction and validation."""

import numpy as np
import pytest

from loopkit.components import FRDComponent
from loopkit.dimension import Dimension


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
