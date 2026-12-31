"""Unit tests for loopkit.budget."""

import matplotlib.pyplot as plt
import numpy as np
import pytest
from matplotlib.axes import Axes

from loopkit.budget import NoiseBudget, NoiseSource, UncertaintyBands
from loopkit.component import Component
from loopkit.components import FRDComponent, IIRFilterComponent, MultiplierComponent
from loopkit.dimension import Dimension
from loopkit.dsp import integral_rms
from loopkit.loop import LOOP
from loopkit.loops import MultiRateLaserLock, PLL


F = np.logspace(-1, 1, 16)
ASD = np.full(F.shape, 1e-3)
SPS = 1000.0


def _demo_loop():
    plant = Component("Plant", SPS, nume=[1.0], deno=[1.0])
    sensor = Component("PD", SPS, nume=[2.0], deno=[1.0])
    return LOOP(SPS, [plant, sensor], name="BudgetLoop")


def _two_source_budget():
    budget = NoiseBudget(_demo_loop(), f=F, observe="PD", output="closed")
    budget.add(
        NoiseSource(
            "laser frequency", F, np.full(F.shape, 3e-3), inject="Plant", unit="Hz"
        )
    )
    budget.add(
        NoiseSource("sensor noise", F, np.full(F.shape, 4e-3), inject="PD", unit="Hz")
    )
    return budget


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


def test_quantization_source_matches_one_sided_q_squared_over_12():
    """from_quantization stores the one-sided white ASD of variance q^2/12."""
    word_length = 16
    fractional_bits = 15
    q = 2.0 ** (-fractional_bits)
    source = NoiseSource.from_quantization(
        "IIR rounding",
        F,
        inject="PD",
        sps=SPS,
        word_length=word_length,
        fractional_bits=fractional_bits,
    )
    expected = np.sqrt(2.0 * (q * q) / 12.0 / SPS)
    np.testing.assert_allclose(source.asd, expected)
    np.testing.assert_array_equal(source.f, F)
    assert source.inject == "PD"
    assert source.sps == pytest.approx(SPS)
    assert source.unit == Dimension(dimensionless=True)


def test_budget_add_accepts_known_injection_point():
    """A source whose inject node exists on the loop is stored."""
    budget = NoiseBudget(_demo_loop(), f=F, observe="PD", output="closed")
    source = NoiseSource("laser frequency", F, ASD, inject="Plant", unit="Hz")
    budget.add(source)
    assert budget.sources == [source]
    assert budget.observe == "PD"
    assert budget.output == "closed"


def test_budget_unknown_injection_point_raises():
    """Adding a source at a missing node raises ValueError."""
    budget = NoiseBudget(_demo_loop(), f=F, observe="PD")
    source = NoiseSource("stray", F, ASD, inject="Missing")
    with pytest.raises(ValueError, match="unknown injection point"):
        budget.add(source)


def test_budget_unknown_observation_point_raises():
    """An observation node that is not on the loop raises ValueError."""
    with pytest.raises(ValueError, match="unknown observation point"):
        NoiseBudget(_demo_loop(), f=F, observe="Missing")


def test_budget_source_grid_must_match():
    """A source on a different frequency grid is rejected at add-time."""
    budget = NoiseBudget(_demo_loop(), f=F, observe="PD")
    other_f = np.logspace(-1, 1, 8)
    source = NoiseSource("laser", other_f, np.full(other_f.shape, 1e-3), inject="Plant")
    with pytest.raises(ValueError, match="frequency grid does not match"):
        budget.add(source)


def test_budget_duplicate_source_name_raises():
    """Two sources cannot share a name."""
    budget = NoiseBudget(_demo_loop(), f=F, observe="PD")
    budget.add(NoiseSource("laser", F, ASD, inject="Plant"))
    with pytest.raises(ValueError, match="already in the budget"):
        budget.add(NoiseSource("laser", F, ASD, inject="PD"))


def test_budget_invalid_output_raises():
    """output must be 'closed' or 'open'."""
    with pytest.raises(ValueError, match="output must be"):
        NoiseBudget(_demo_loop(), f=F, observe="PD", output="half")


def test_single_source_closed_path_matches_loop_propagation():
    """One closed-loop source matches LOOP.noise_propagation_asd on the same path."""
    loop = _demo_loop()
    unit = Dimension(["Hz"])
    expected, expected_unit, _bode, _rms = loop.noise_propagation_asd(
        F, ASD, unit=unit, _from="Plant", _to="PD"
    )
    budget = NoiseBudget(loop, f=F, observe="PD", output="closed")
    budget.add(NoiseSource("laser frequency", F, ASD, inject="Plant", unit="Hz"))
    contrib = budget.contributions()
    np.testing.assert_allclose(contrib["laser frequency"], expected)
    assert budget.unit == expected_unit
    assert budget.contribution_units()["laser frequency"] == expected_unit


def test_single_source_same_node_matches_closed_loop_h():
    """Injecting and observing at the same node matches the _from==_to path."""
    loop = _demo_loop()
    expected, expected_unit, _bode, _rms = loop.noise_propagation_asd(
        F, ASD, unit=Dimension(["Hz"]), _from="PD", _to="PD"
    )
    budget = NoiseBudget(loop, f=F, observe="PD", output="closed")
    budget.add(NoiseSource("sensor noise", F, ASD, inject="PD", unit="Hz"))
    np.testing.assert_allclose(budget.contributions()["sensor noise"], expected)
    assert budget.unit == expected_unit


def test_open_loop_path_skips_the_error_response():
    """Open output multiplies by the path magnitude only."""
    loop = _demo_loop()
    budget = NoiseBudget(loop, f=F, observe="PD", output="open")
    budget.add(NoiseSource("laser frequency", F, ASD, inject="Plant", unit="Hz"))
    path = loop.point_to_point_tf(F, _from="Plant", _to="PD", closed=False)
    np.testing.assert_allclose(
        budget.contributions()["laser frequency"], np.abs(path) * ASD
    )


def test_contributions_reject_mismatched_observation_units():
    """Sources that land on different units at the observation point raise."""
    plant = Component(
        "Plant", SPS, nume=[1.0], deno=[1.0], unit=Dimension(["Hz"], ["V"])
    )
    sensor = Component("PD", SPS, nume=[1.0], deno=[1.0])
    loop = LOOP(SPS, [plant, sensor], name="UnitLoop")
    budget = NoiseBudget(loop, f=F, observe="PD", output="open")
    budget.add(NoiseSource("volts", F, ASD, inject="Plant", unit="V"))
    budget.add(NoiseSource("hertz", F, ASD, inject="PD", unit="Hz"))
    with pytest.raises(ValueError, match="mismatched units"):
        budget.contributions()


def test_empty_budget_contributions_raise():
    """Evaluating a budget with no sources raises ValueError."""
    budget = NoiseBudget(_demo_loop(), f=F, observe="PD")
    with pytest.raises(ValueError, match="no sources"):
        budget.contributions()


def test_independent_sources_add_in_quadrature():
    """The total ASD is the root-sum-square of the per-source contributions."""
    loop = _demo_loop()
    asd_laser = np.full(F.shape, 3e-3)
    asd_sensor = np.full(F.shape, 4e-3)
    budget = NoiseBudget(loop, f=F, observe="PD", output="closed")
    budget.add(NoiseSource("laser frequency", F, asd_laser, inject="Plant", unit="Hz"))
    budget.add(NoiseSource("sensor noise", F, asd_sensor, inject="PD", unit="Hz"))
    contrib = budget.contributions()
    expected = np.sqrt(
        contrib["laser frequency"] ** 2 + contrib["sensor noise"] ** 2
    )
    np.testing.assert_allclose(budget.total_asd(), expected)
    assert budget.unit == Dimension(["Hz"])


def test_single_source_total_equals_its_contribution():
    """With one source the quadrature total is that source's contribution."""
    loop = _demo_loop()
    budget = NoiseBudget(loop, f=F, observe="PD", output="closed")
    budget.add(NoiseSource("laser frequency", F, ASD, inject="Plant", unit="Hz"))
    np.testing.assert_allclose(
        budget.total_asd(), budget.contributions()["laser frequency"]
    )


def test_single_source_matches_noise_propagation_on_pll_path():
    """A PLL path from PD to LPF matches LOOP.noise_propagation_asd."""
    pll = PLL(sps=SPS, Amp=0.5, Cshift=4, Klf=0.5, Kp=2, Ki=3)
    unit = Dimension(dimensionless=True)
    expected, expected_unit, _bode, _rms = pll.noise_propagation_asd(
        F, ASD, unit=unit, _from="PD", _to="LPF"
    )
    budget = NoiseBudget(pll, f=F, observe="LPF", output="closed")
    budget.add(NoiseSource("phase noise", F, ASD, inject="PD"))
    np.testing.assert_allclose(budget.total_asd(), expected)
    assert budget.unit == expected_unit


def test_single_source_omitted_observe_matches_error_response():
    """observe=None matches noise_propagation_asd with _to omitted."""
    loop = _demo_loop()
    expected, expected_unit, _bode, _rms = loop.noise_propagation_asd(
        F, ASD, unit=Dimension(["Hz"]), _from="Plant", _to=None
    )
    budget = NoiseBudget(loop, f=F, observe=None, output="closed")
    budget.add(
        NoiseSource(
            "laser frequency", F, ASD, inject="Plant", unit=Dimension(["Hz"])
        )
    )
    np.testing.assert_allclose(budget.total_asd(), expected)
    assert budget.unit == expected_unit


def test_single_source_wraparound_path_matches_loop_propagation():
    """A path that wraps around the component order still matches LOOP."""
    loop = _demo_loop()
    expected, expected_unit, _bode, _rms = loop.noise_propagation_asd(
        F, ASD, unit=Dimension(["Hz"]), _from="PD", _to="Plant"
    )
    budget = NoiseBudget(loop, f=F, observe="Plant", output="closed")
    budget.add(NoiseSource("sensor noise", F, ASD, inject="PD", unit="Hz"))
    np.testing.assert_allclose(budget.total_asd(), expected)
    assert budget.unit == expected_unit


def test_plot_returns_axes_with_sources_and_total():
    """plot() draws each contribution and the total on log-log axes."""
    budget = _two_source_budget()
    ax = budget.plot()
    try:
        assert isinstance(ax, Axes)
        assert ax.get_xscale() == "log"
        assert ax.get_yscale() == "log"
        labels = [line.get_label() for line in ax.get_lines()]
        assert labels == ["laser frequency", "sensor noise", "total"]
        contrib = budget.contributions()
        np.testing.assert_allclose(
            ax.get_lines()[0].get_ydata(), contrib["laser frequency"]
        )
        np.testing.assert_allclose(
            ax.get_lines()[1].get_ydata(), contrib["sensor noise"]
        )
        np.testing.assert_allclose(ax.get_lines()[2].get_ydata(), budget.total_asd())
        np.testing.assert_allclose(ax.get_lines()[0].get_xdata(), budget.f)
        assert ax.get_xlabel() == "Frequency (Hz)"
        assert "Hz/sqrt(Hz)" in ax.get_ylabel()
        legend = ax.get_legend()
        assert legend is not None
        legend_labels = [text.get_text() for text in legend.get_texts()]
        assert legend_labels == ["laser frequency", "sensor noise", "total"]
    finally:
        plt.close(ax.figure)


def test_plot_draws_on_given_axes():
    """An existing axes is reused and returned."""
    budget = _two_source_budget()
    fig, ax = plt.subplots()
    try:
        returned = budget.plot(ax=ax, title="Budget")
        assert returned is ax
        assert ax.get_title() == "Budget"
        assert len(ax.get_lines()) == 3
    finally:
        plt.close(fig)


def test_plot_empty_budget_raises():
    """Plotting a budget with no sources raises ValueError."""
    budget = NoiseBudget(_demo_loop(), f=F, observe="PD")
    with pytest.raises(ValueError, match="no sources"):
        budget.plot()


def test_rms_table_lists_each_source_rms_and_share():
    """rms_table() reports each source RMS from integral_rms and a share."""
    budget = _two_source_budget()
    table = budget.rms_table()
    contrib = budget.contributions()
    assert [row.name for row in table.rows] == ["laser frequency", "sensor noise"]
    for row in table.rows:
        expected = integral_rms(budget.f, contrib[row.name])
        assert row.rms == pytest.approx(expected)
        assert 0.0 <= row.share <= 1.0
    assert table.total_rms == pytest.approx(integral_rms(budget.f, budget.total_asd()))
    text = str(table)
    assert "laser frequency" in text
    assert "sensor noise" in text
    assert "total" in text
    assert "Hz" in text


def test_rms_table_empty_budget_raises():
    """Tabulating a budget with no sources raises ValueError."""
    budget = NoiseBudget(_demo_loop(), f=F, observe="PD")
    with pytest.raises(ValueError, match="no sources"):
        budget.rms_table()


def test_rms_power_shares_sum_to_one():
    """Shares of RMS power add to one for independent sources."""
    budget = _two_source_budget()
    table = budget.rms_table()
    shares = [row.share for row in table.rows]
    assert sum(shares) == pytest.approx(1.0)
    total_power = table.total_rms ** 2
    for row in table.rows:
        assert row.share == pytest.approx((row.rms ** 2) / total_power)


def test_rms_power_shares_sum_to_one_on_a_pass_band():
    """A frequency band still yields shares of RMS power that sum to one."""
    budget = _two_source_budget()
    full = budget.rms_table()
    banded = budget.rms_table(pass_band=(0.5, 5.0))
    assert sum(row.share for row in banded.rows) == pytest.approx(1.0)
    assert banded.total_rms < full.total_rms
    assert banded.pass_band == (0.5, 5.0)
    contrib = budget.contributions()
    for row in banded.rows:
        expected = integral_rms(budget.f, contrib[row.name], pass_band=(0.5, 5.0))
        assert row.rms == pytest.approx(expected)


def test_single_source_rms_share_is_one():
    """One source owns the whole RMS power."""
    loop = _demo_loop()
    budget = NoiseBudget(loop, f=F, observe="PD", output="closed")
    budget.add(NoiseSource("laser frequency", F, ASD, inject="Plant", unit="Hz"))
    table = budget.rms_table()
    assert len(table.rows) == 1
    assert table.rows[0].share == pytest.approx(1.0)
    assert table.rows[0].rms == pytest.approx(table.total_rms)


def _rounding_asd(sps, fractional_bits):
    """Independent one-sided white ASD for variance q^2/12."""
    q = 2.0 ** (-fractional_bits)
    return np.sqrt(2.0 * (q * q) / 12.0 / sps)


def test_quantization_noise_propagates_from_a_single_rounding_point():
    """One rounding point matches the analytic q^2/12 ASD after the budget path."""
    word_length = 16
    fractional_bits = 15
    iir = IIRFilterComponent("IIR", SPS, nume=[1.0], deno=[1.0])
    iir.set_rounding_noise(word_length, fractional_bits)
    sink = Component("Out", SPS, nume=[1.0], deno=[1.0])
    loop = LOOP(SPS, [iir, sink], name="RoundingLoop")

    source = NoiseSource.from_quantization(
        "IIR rounding",
        F,
        inject="IIR",
        sps=iir.sps,
        word_length=word_length,
        fractional_bits=fractional_bits,
    )
    budget = NoiseBudget(loop, f=F, observe="Out", output="open")
    budget.add(source)

    expected_asd = _rounding_asd(SPS, fractional_bits)
    path = loop.point_to_point_tf(F, _from="IIR", _to="Out", closed=False)
    expected = np.abs(path) * expected_asd
    contrib = budget.contributions()["IIR rounding"]
    np.testing.assert_allclose(contrib, expected)
    np.testing.assert_allclose(budget.total_asd(), expected)
    np.testing.assert_allclose(contrib, expected_asd)
    assert budget.unit == Dimension(dimensionless=True)

    # The stored filter model is the same white source the budget injects.
    np.testing.assert_allclose(iir.rounding_noise.asd, expected_asd)
    np.testing.assert_allclose(source.asd, iir.rounding_noise.asd_spectrum(F))


def test_quantization_noise_rms_recovers_q_over_sqrt_12():
    """Integrating the propagated one-sided ASD to Nyquist recovers q/sqrt(12)."""
    word_length = 12
    fractional_bits = 11
    q = 2.0 ** (-fractional_bits)
    iir = IIRFilterComponent("IIR", SPS, nume=[1.0], deno=[1.0])
    sink = Component("Out", SPS, nume=[1.0], deno=[1.0])
    loop = LOOP(SPS, [iir, sink], name="RoundingRmsLoop")
    f = np.linspace(0.0, 0.5 * SPS, 2049)
    budget = NoiseBudget(loop, f=f, observe="Out", output="open")
    budget.add(
        NoiseSource.from_quantization(
            "IIR rounding",
            f,
            inject="IIR",
            sps=SPS,
            word_length=word_length,
            fractional_bits=fractional_bits,
        )
    )
    rms = integral_rms(f, budget.total_asd(), [0.0, 0.5 * SPS])
    assert rms == pytest.approx(q / np.sqrt(12.0), rel=1e-4)


def test_quantization_noise_follows_a_gain_after_the_filter():
    """A gain after the rounding point scales the analytic ASD."""
    word_length = 10
    fractional_bits = 8
    gain = 3.0
    iir = IIRFilterComponent("IIR", SPS, nume=[1.0], deno=[1.0])
    amp = Component("Amp", SPS, nume=[gain], deno=[1.0])
    sink = Component("Out", SPS, nume=[1.0], deno=[1.0])
    loop = LOOP(SPS, [iir, amp, sink], name="RoundingGainLoop")
    budget = NoiseBudget(loop, f=F, observe="Out", output="open")
    budget.add(
        NoiseSource.from_quantization(
            "IIR rounding",
            F,
            inject="IIR",
            sps=SPS,
            word_length=word_length,
            fractional_bits=fractional_bits,
        )
    )
    expected = np.abs(
        loop.point_to_point_tf(F, _from="IIR", _to="Out", closed=False)
    ) * _rounding_asd(SPS, fractional_bits)
    np.testing.assert_allclose(budget.contributions()["IIR rounding"], expected)
    np.testing.assert_allclose(
        budget.total_asd(), gain * _rounding_asd(SPS, fractional_bits)
    )


SPS_LOOP = 20e6
SPS_ADC = 40e6
F_LOCK = np.logspace(2, 6, 24)
ASD_LOCK = np.linspace(2e-4, 1.5e-3, F_LOCK.size)


def _multirate_lock(**kwargs):
    params = dict(sps_loop=SPS_LOOP, Amp=0.5, Kp=5000.0, Ki=4000.0)
    params.update(kwargs)
    return MultiRateLaserLock(**params)


def _series_tf(components, f):
    tf = np.ones(np.shape(f), dtype=complex)
    for component in components:
        tf *= np.asarray(component.TF(f=f))
    return tf


def _path_components(loop, inject, observe):
    keys = list(loop.components_dict)
    if observe is None:
        return []
    start = keys.index(inject)
    if inject == observe:
        names = keys[start:] + keys[:start]
    else:
        stop = keys.index(observe)
        if start < stop:
            names = keys[start:stop]
        else:
            names = keys[start:] + keys[:stop]
    return [loop.components_dict[name] for name in names]


def _independent_closed_tf(loop, f, inject, observe):
    """Closed path TF from each component response, without NoiseBudget."""
    loop_tf = _series_tf(loop.components_dict.values(), f)
    path_tf = _series_tf(_path_components(loop, inject, observe), f)
    return path_tf / (1.0 + loop_tf)


def _independent_path_unit(loop, inject, observe, closed):
    if closed and observe is not None and inject == observe:
        return loop.Hc.unit
    unit = Dimension(dimensionless=True)
    for component in _path_components(loop, inject, observe):
        unit = unit * component.unit
    if closed:
        unit = unit * loop.Ec.unit
    return unit


def test_multirate_budget_matches_independent_path_for_each_source():
    """Each MultiRateLaserLock source matches a per-component path product."""
    lock = _multirate_lock(sps_adc=SPS_ADC, vco_sps=SPS_ADC)
    source_unit = Dimension(["Hz"])
    for name in lock.components_dict:
        budget = NoiseBudget(lock, f=F_LOCK, observe="PD", output="closed")
        budget.add(NoiseSource(name, F_LOCK, ASD_LOCK, inject=name, unit="Hz"))
        contrib = budget.contributions()[name]
        expected_tf = _independent_closed_tf(lock, F_LOCK, name, "PD")
        np.testing.assert_allclose(
            contrib, np.abs(expected_tf) * ASD_LOCK, rtol=1e-12, atol=0.0
        )
        loop_tf = lock.point_to_point_tf(
            F_LOCK, _from=name, _to="PD", closed=True
        )
        np.testing.assert_allclose(
            contrib, np.abs(loop_tf) * ASD_LOCK, rtol=1e-12, atol=0.0
        )
        expected_unit = _independent_path_unit(lock, name, "PD", closed=True)
        assert budget.unit == expected_unit * source_unit


def test_multirate_budget_uses_the_adc_rate_on_the_iir():
    """The ADC-side IIR is evaluated at sps_adc, not at the loop rate."""
    lock = _multirate_lock(sps_adc=SPS_ADC)
    iir = lock.components_dict["IIR"]
    assert iir.sps == pytest.approx(SPS_ADC)
    wrong_rate = Component("IIR", lock.sps, nume=iir.nume, deno=iir.deno)
    assert not np.allclose(iir.TF(f=F_LOCK), wrong_rate.TF(f=F_LOCK))

    budget = NoiseBudget(lock, f=F_LOCK, observe="PIII", output="open")
    budget.add(NoiseSource("adc", F_LOCK, ASD_LOCK, inject="PD"))
    path = (
        lock.components_dict["PD"].TF(f=F_LOCK)
        * iir.TF(f=F_LOCK)
        * lock.components_dict["RateTransition"].TF(f=F_LOCK)
    )
    np.testing.assert_allclose(
        budget.contributions()["adc"],
        np.abs(path) * ASD_LOCK,
        rtol=1e-12,
        atol=0.0,
    )
    wrong_path = (
        lock.components_dict["PD"].TF(f=F_LOCK)
        * wrong_rate.TF(f=F_LOCK)
        * lock.components_dict["RateTransition"].TF(f=F_LOCK)
    )
    assert not np.allclose(
        budget.contributions()["adc"],
        np.abs(wrong_path) * ASD_LOCK,
        rtol=1e-6,
        atol=0.0,
    )


def test_single_rate_laser_lock_budget_matches_loop_propagation():
    """A single-rate MultiRateLaserLock still matches LOOP noise propagation."""
    lock = _multirate_lock()
    assert not lock.multirate
    expected, expected_unit, _bode, _rms = lock.noise_propagation_asd(
        F_LOCK, ASD_LOCK, unit=Dimension(["Hz"]), _from="Laser", _to="PD"
    )
    budget = NoiseBudget(lock, f=F_LOCK, observe="PD", output="closed")
    budget.add(NoiseSource("laser", F_LOCK, ASD_LOCK, inject="Laser", unit="Hz"))
    np.testing.assert_allclose(
        budget.contributions()["laser"], expected, rtol=1e-12, atol=0.0
    )
    assert budget.unit == expected_unit


def test_multirate_open_path_matches_component_product():
    """An open path across the VCO rate change matches the component product."""
    lock = _multirate_lock(vco_sps=SPS_ADC, off=["Laser"])
    budget = NoiseBudget(lock, f=F_LOCK, observe="PD", output="open")
    budget.add(NoiseSource("vco", F_LOCK, ASD_LOCK, inject="PA"))
    expected = _series_tf(_path_components(lock, "PA", "PD"), F_LOCK)
    np.testing.assert_allclose(
        budget.contributions()["vco"],
        np.abs(expected) * ASD_LOCK,
        rtol=1e-12,
        atol=0.0,
    )


def _frd_loop(plant_response=None):
    response = np.ones(F.shape, dtype=complex) if plant_response is None else plant_response
    plant = FRDComponent("Plant", SPS, f=F, response=response)
    sensor = Component("PD", SPS, nume=[2.0], deno=[1.0])
    return LOOP(SPS, [plant, sensor], name="FrdBudgetLoop")


def _frd_budget(plant_response=None):
    budget = NoiseBudget(_frd_loop(plant_response), f=F, observe="PD", output="closed")
    budget.add(
        NoiseSource(
            "laser frequency", F, np.full(F.shape, 3e-3), inject="Plant", unit="Hz"
        )
    )
    budget.add(
        NoiseSource("sensor noise", F, np.full(F.shape, 4e-3), inject="PD", unit="Hz")
    )
    return budget


def _scaled_responses(nominal, scales):
    return [float(scale) * np.asarray(nominal, dtype=complex) for scale in scales]


def _band_width(band):
    return float(np.mean(band.upper - band.lower))


def test_bands_from_repeated_responses_return_percentiles_per_source_and_total():
    """Repeated FRD responses yield lower, median, and upper ASD arrays."""
    nominal = np.ones(F.shape, dtype=complex)
    budget = _frd_budget(nominal)
    scales = np.linspace(0.8, 1.2, 9)
    bands = budget.bands_from_responses(
        "Plant", _scaled_responses(nominal, scales)
    )
    assert isinstance(bands, UncertaintyBands)
    assert bands.percentiles == (16.0, 50.0, 84.0)
    assert bands.n_samples == 9
    assert list(bands.contributions) == ["laser frequency", "sensor noise"]
    for band in list(bands.contributions.values()) + [bands.total]:
        assert band.lower.shape == F.shape
        assert band.median.shape == F.shape
        assert band.upper.shape == F.shape
        assert np.all(band.lower <= band.median)
        assert np.all(band.median <= band.upper)


def test_response_bands_bracket_the_nominal_budget():
    """Percentile bands from a spread around the stored FRD cover the nominal ASD."""
    nominal = np.ones(F.shape, dtype=complex)
    budget = _frd_budget(nominal)
    scales = np.linspace(0.7, 1.3, 13)
    bands = budget.bands_from_responses(
        "Plant", _scaled_responses(nominal, scales)
    )
    contrib = budget.contributions()
    total = budget.total_asd()
    for name, asd in contrib.items():
        band = bands.contributions[name]
        assert np.all(band.lower <= asd + 1e-15)
        assert np.all(asd <= band.upper + 1e-15)
    assert np.all(bands.total.lower <= total + 1e-15)
    assert np.all(total <= bands.total.upper + 1e-15)
    np.testing.assert_array_equal(
        budget.loop.components_dict["Plant"].response, nominal
    )


def test_response_bands_narrow_as_the_spread_shrinks():
    """A tighter set of repeated responses produces a narrower total band."""
    nominal = np.ones(F.shape, dtype=complex)
    budget = _frd_budget(nominal)
    wide = budget.bands_from_responses(
        "Plant", _scaled_responses(nominal, np.linspace(0.5, 1.5, 11))
    )
    narrow = budget.bands_from_responses(
        "Plant", _scaled_responses(nominal, np.linspace(0.9, 1.1, 11))
    )
    assert _band_width(narrow.total) < _band_width(wide.total)
    for name in wide.contributions:
        assert _band_width(narrow.contributions[name]) < _band_width(
            wide.contributions[name]
        )


def test_identical_repeated_responses_collapse_to_the_nominal_budget():
    """When every repeated response matches the stored FRD, the bands collapse."""
    nominal = np.ones(F.shape, dtype=complex)
    budget = _frd_budget(nominal)
    bands = budget.bands_from_responses("Plant", [nominal, nominal, nominal])
    contrib = budget.contributions()
    for name, asd in contrib.items():
        band = bands.contributions[name]
        np.testing.assert_allclose(band.lower, asd)
        np.testing.assert_allclose(band.median, asd)
        np.testing.assert_allclose(band.upper, asd)
    np.testing.assert_allclose(bands.total.lower, budget.total_asd())
    np.testing.assert_allclose(bands.total.upper, budget.total_asd())


def test_plot_shades_response_bands():
    """plot(bands=...) shades each contribution and the total."""
    nominal = np.ones(F.shape, dtype=complex)
    budget = _frd_budget(nominal)
    bands = budget.bands_from_responses(
        "Plant", _scaled_responses(nominal, np.linspace(0.8, 1.2, 9))
    )
    ax = budget.plot(bands=bands)
    try:
        labels = [line.get_label() for line in ax.get_lines()]
        assert labels == ["laser frequency", "sensor noise", "total"]
        assert len(ax.collections) == 3
        contrib = budget.contributions()
        np.testing.assert_allclose(
            ax.get_lines()[0].get_ydata(), contrib["laser frequency"]
        )
        np.testing.assert_allclose(ax.get_lines()[2].get_ydata(), budget.total_asd())
    finally:
        plt.close(ax.figure)


def test_plot_without_bands_stays_unshaded():
    """The default plot still draws lines only."""
    ax = _two_source_budget().plot()
    try:
        assert len(ax.collections) == 0
        assert len(ax.get_lines()) == 3
    finally:
        plt.close(ax.figure)


def test_bands_from_responses_reject_short_or_invalid_ensembles():
    """Too few responses, a non-FRD block, or bad percentiles raise ValueError."""
    budget = _frd_budget()
    nominal = np.ones(F.shape, dtype=complex)
    with pytest.raises(ValueError, match="at least two"):
        budget.bands_from_responses("Plant", [nominal])
    with pytest.raises(ValueError, match="FRDComponent"):
        budget.bands_from_responses("PD", [nominal, nominal])
    with pytest.raises(ValueError, match="unknown component"):
        budget.bands_from_responses("Missing", [nominal, nominal])
    with pytest.raises(ValueError, match="percentiles must"):
        budget.bands_from_responses(
            "Plant", [nominal, nominal], percentiles=(84.0, 50.0, 16.0)
        )
    empty = NoiseBudget(_frd_loop(), f=F, observe="PD")
    with pytest.raises(ValueError, match="no sources"):
        empty.bands_from_responses("Plant", [nominal, nominal])


def _gain_loop(gain=1.0):
    plant = Component("Plant", SPS, nume=[1.0], deno=[1.0])
    amp = MultiplierComponent("Gain", SPS, gain, Dimension(dimensionless=True))
    sensor = Component("PD", SPS, nume=[2.0], deno=[1.0])
    loop = LOOP(SPS, [plant, amp, sensor], name="GainBudgetLoop")
    loop.register_component_properties()
    return loop


def _gain_budget(gain=1.0):
    budget = NoiseBudget(_gain_loop(gain), f=F, observe="PD", output="closed")
    budget.add(
        NoiseSource(
            "laser frequency", F, np.full(F.shape, 3e-3), inject="Plant", unit="Hz"
        )
    )
    budget.add(
        NoiseSource("sensor noise", F, np.full(F.shape, 4e-3), inject="PD", unit="Hz")
    )
    return budget


def test_bands_from_parameter_sweep_return_percentiles_per_source_and_total():
    """A 1-D parameter sweep yields lower, median, and upper ASD arrays."""
    budget = _gain_budget(1.0)
    bands = budget.bands_from_sweep("Gain_gain", np.linspace(0.8, 1.2, 9))
    assert isinstance(bands, UncertaintyBands)
    assert bands.n_samples == 9
    assert list(bands.contributions) == ["laser frequency", "sensor noise"]
    for band in list(bands.contributions.values()) + [bands.total]:
        assert band.lower.shape == F.shape
        assert np.all(band.lower <= band.median)
        assert np.all(band.median <= band.upper)
    assert budget.loop.Gain_gain == pytest.approx(1.0)


def test_sweep_bands_bracket_the_nominal_budget():
    """Sweep bands around the stored gain cover the nominal contribution and total."""
    budget = _gain_budget(1.0)
    bands = budget.bands_from_sweep("Gain_gain", np.linspace(0.7, 1.3, 13))
    contrib = budget.contributions()
    total = budget.total_asd()
    for name, asd in contrib.items():
        band = bands.contributions[name]
        assert np.all(band.lower <= asd + 1e-15)
        assert np.all(asd <= band.upper + 1e-15)
    assert np.all(bands.total.lower <= total + 1e-15)
    assert np.all(total <= bands.total.upper + 1e-15)


def test_sweep_bands_narrow_as_the_spread_shrinks():
    """A tighter gain sweep produces a narrower total band."""
    budget = _gain_budget(1.0)
    wide = budget.bands_from_sweep("Gain_gain", np.linspace(0.5, 1.5, 11))
    narrow = budget.bands_from_sweep("Gain_gain", np.linspace(0.9, 1.1, 11))
    assert _band_width(narrow.total) < _band_width(wide.total)
    for name in wide.contributions:
        assert _band_width(narrow.contributions[name]) < _band_width(
            wide.contributions[name]
        )


def test_plot_shades_sweep_bands():
    """plot(bands=...) shades a sweep ensemble the same way as response bands."""
    budget = _gain_budget(1.0)
    bands = budget.bands_from_sweep("Gain_gain", np.linspace(0.8, 1.2, 9))
    ax = budget.plot(bands=bands)
    try:
        assert len(ax.collections) == 3
        labels = [line.get_label() for line in ax.get_lines()]
        assert labels == ["laser frequency", "sensor noise", "total"]
    finally:
        plt.close(ax.figure)


def test_bands_from_sweep_reject_short_or_unknown_sweeps():
    """Too few values or an unknown property raise ValueError."""
    budget = _gain_budget(1.0)
    with pytest.raises(ValueError, match="at least two"):
        budget.bands_from_sweep("Gain_gain", [1.0])
    with pytest.raises(ValueError, match="not found"):
        budget.bands_from_sweep("Missing_gain", [0.9, 1.1])
    empty = NoiseBudget(_gain_loop(), f=F, observe="PD")
    with pytest.raises(ValueError, match="no sources"):
        empty.bands_from_sweep("Gain_gain", [0.9, 1.1])


def _ensemble_coverage(samples, band):
    stacked = np.vstack(samples)
    inside = (stacked >= band.lower) & (stacked <= band.upper)
    return float(np.mean(inside))


def _spectra_for_response(response):
    budget = _frd_budget(response)
    return budget.contributions(), budget.total_asd()


def test_band_coverage_on_synthetic_spread():
    """A synthetic FRD spread reports coverage near the chosen percentile width."""
    nominal = np.ones(F.shape, dtype=complex)
    budget = _frd_budget(nominal)
    rng = np.random.default_rng(0)
    scales = 1.0 + 0.15 * rng.normal(size=101)
    responses = _scaled_responses(nominal, scales)
    bands = budget.bands_from_responses("Plant", responses)

    contrib_samples = {name: [] for name in bands.contributions}
    total_samples = []
    for response in responses:
        contrib, total = _spectra_for_response(response)
        for name, asd in contrib.items():
            contrib_samples[name].append(asd)
        total_samples.append(total)

    expected = (bands.percentiles[2] - bands.percentiles[0]) / 100.0
    total_coverage = _ensemble_coverage(total_samples, bands.total)
    assert total_coverage == pytest.approx(expected, abs=0.05), (
        f"total coverage {total_coverage:.3f} is not near {expected:.3f}"
    )
    for name, band in bands.contributions.items():
        coverage = _ensemble_coverage(contrib_samples[name], band)
        assert coverage == pytest.approx(expected, abs=0.05), (
            f"{name} coverage {coverage:.3f} is not near {expected:.3f}"
        )

    wide = budget.bands_from_responses(
        "Plant", responses, percentiles=(5.0, 50.0, 95.0)
    )
    wide_coverage = _ensemble_coverage(total_samples, wide.total)
    assert wide_coverage > total_coverage
    nominal_total = budget.total_asd()
    assert np.all(bands.total.lower <= nominal_total + 1e-15)
    assert np.all(nominal_total <= bands.total.upper + 1e-15)
