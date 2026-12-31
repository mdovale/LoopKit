# BSD 3-Clause License

# Copyright (c) 2025, Miguel Dovale

# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:

# 1. Redistributions of source code must retain the above copyright notice, this
#    list of conditions and the following disclaimer.

# 2. Redistributions in binary form must reproduce the above copyright notice,
#    this list of conditions and the following disclaimer in the documentation
#    and/or other materials provided with the distribution.

# 3. Neither the name of the copyright holder nor the names of its
#    contributors may be used to endorse or promote products derived from
#    this software without specific prior written permission.

# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

# This software may be subject to U.S. export control laws. By accepting this
# software, the user agrees to comply with all applicable U.S. export laws and
# regulations. User has the responsibility to obtain export licenses, or other
# export authority as may be required before exporting such information to
# foreign countries or providing access to foreign persons.
#
"""Noise sources and multi-source noise budgets on a LOOP."""

from __future__ import annotations

import copy
from typing import (
    TYPE_CHECKING,
    Any,
    Dict,
    List,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    Tuple,
    Union,
)

import numpy as np
from numpy.typing import ArrayLike, NDArray

from loopkit.dimension import Dimension
from loopkit.dsp import integral_rms

if TYPE_CHECKING:
    from matplotlib.axes import Axes

UnitLike = Union[Dimension, str, None]
PassBand = Optional[Union[tuple[float, float], list[float]]]


class RmsContribution(NamedTuple):
    """Integrated RMS of one source and its share of the total RMS power."""

    name: str
    rms: float
    share: float


class RmsTable:
    """Readable RMS budget: one row per source, plus the quadrature total.

    ``rows`` holds the structured records. ``str(table)`` is a plain-text
    table with the source name, RMS, and share of total RMS power.
    """

    def __init__(
        self,
        rows: tuple[RmsContribution, ...],
        total_rms: float,
        unit: Dimension,
        pass_band: Optional[tuple[float, float]] = None,
    ) -> None:
        self.rows = rows
        self.total_rms = float(total_rms)
        self.unit = unit
        self.pass_band = pass_band

    def __iter__(self):
        return iter(self.rows)

    def __len__(self) -> int:
        return len(self.rows)

    def __repr__(self) -> str:
        return (
            f"RmsTable(n_sources={len(self.rows)}, "
            f"total_rms={self.total_rms:.6e})"
        )

    def __str__(self) -> str:
        unit = self.unit.unit_string() or "1"
        name_width = max(
            [len("Source"), len("total"), *(len(row.name) for row in self.rows)]
        )
        header = f"{'Source':<{name_width}}  {'RMS (' + unit + ')':>16}  {'Share':>8}"
        rule = "-" * len(header)
        lines = [header, rule]
        for row in self.rows:
            lines.append(
                f"{row.name:<{name_width}}  {row.rms:16.6e}  {row.share:8.4f}"
            )
        lines.append(rule)
        total_share = 1.0 if self.total_rms > 0.0 else 0.0
        lines.append(
            f"{'total':<{name_width}}  {self.total_rms:16.6e}  {total_share:8.4f}"
        )
        return "\n".join(lines)


class AsdPercentiles(NamedTuple):
    """Lower, median, and upper ASD arrays at the chosen percentiles."""

    lower: NDArray[np.floating]
    median: NDArray[np.floating]
    upper: NDArray[np.floating]


class UncertaintyBands:
    """Percentile bands for each source contribution and for the total ASD.

    ``contributions`` maps each source name to an ``AsdPercentiles`` record.
    ``total`` is the same record for the quadrature total. ``percentiles``
    is ``(low, median, high)``. ``n_samples`` is the ensemble size.
    """

    def __init__(
        self,
        contributions: Mapping[str, AsdPercentiles],
        total: AsdPercentiles,
        percentiles: tuple[float, float, float],
        n_samples: int,
    ) -> None:
        self.contributions = {
            name: AsdPercentiles(
                lower=np.array(band.lower, dtype=float, copy=True),
                median=np.array(band.median, dtype=float, copy=True),
                upper=np.array(band.upper, dtype=float, copy=True),
            )
            for name, band in contributions.items()
        }
        self.total = AsdPercentiles(
            lower=np.array(total.lower, dtype=float, copy=True),
            median=np.array(total.median, dtype=float, copy=True),
            upper=np.array(total.upper, dtype=float, copy=True),
        )
        self.percentiles = percentiles
        self.n_samples = int(n_samples)

    def __repr__(self) -> str:
        low, mid, high = self.percentiles
        return (
            f"UncertaintyBands(n_sources={len(self.contributions)}, "
            f"n_samples={self.n_samples}, "
            f"percentiles=({low:g}, {mid:g}, {high:g}))"
        )


def as_dimension(unit: UnitLike) -> Dimension:
    """Return a Dimension from a Dimension, a unit string, or None.

    ``None`` and an empty string are dimensionless. A string uses ``*``
    between tokens and one ``/`` between numerator and denominator, matching
    ``Dimension.unit_string()``. ``Hz`` becomes ``Dimension(["Hz"])``.
    """
    if unit is None:
        return Dimension(dimensionless=True)
    if isinstance(unit, Dimension):
        return unit
    if not isinstance(unit, str):
        raise ValueError(
            f"unit must be a Dimension, a string, or None, got {type(unit).__name__}"
        )
    text = unit.strip()
    if text == "" or text == "1":
        return Dimension(dimensionless=True)
    if text.count("/") > 1:
        raise ValueError(f"unit string must contain at most one '/', got {unit!r}")
    if "/" in text:
        numerator, denominator = text.split("/", 1)
    else:
        numerator, denominator = text, ""
    numes = _unit_tokens(numerator, side="numerator", original=unit)
    denos = _unit_tokens(denominator, side="denominator", original=unit)
    if not numes and not denos:
        return Dimension(dimensionless=True)
    return Dimension(numes, denos)


def _unit_tokens(part: str, side: str, original: str) -> list[str]:
    text = part.strip()
    if text == "" or text == "1":
        return []
    tokens = [token.strip() for token in text.split("*")]
    if any(token == "" for token in tokens):
        raise ValueError(f"unit string has an empty {side} token: {original!r}")
    return tokens


def _as_1d_float(name: str, values: ArrayLike) -> NDArray[np.floating]:
    array = np.asarray(values, dtype=float)
    if array.ndim != 1:
        raise ValueError(f"{name} must be a 1-D array, got shape {array.shape}")
    if array.size == 0:
        raise ValueError(f"{name} must contain at least one sample")
    return np.array(array, dtype=float, copy=True)


def _validate_frequency(f: ArrayLike) -> NDArray[np.floating]:
    freq = _as_1d_float("f", f)
    if not np.all(np.isfinite(freq)):
        raise ValueError("f must contain only finite values")
    if freq.size > 1 and not np.all(np.diff(freq) > 0):
        raise ValueError("f must be strictly increasing")
    return freq


def _validate_asd(asd: ArrayLike, f: NDArray[np.floating]) -> NDArray[np.floating]:
    spectrum = np.asarray(asd, dtype=float)
    if spectrum.shape != f.shape:
        raise ValueError(
            f"asd shape {spectrum.shape} does not match f shape {f.shape}"
        )
    spectrum = np.array(spectrum, dtype=float, copy=True)
    if not np.all(np.isfinite(spectrum)):
        raise ValueError("asd must contain only finite values")
    if np.any(spectrum < 0):
        raise ValueError("asd must be non-negative")
    return spectrum


def _validate_name(name: str, field: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"{field} must be a non-empty string, got {name!r}")
    return name.strip()


def _validate_percentiles(
    percentiles: Sequence[float],
) -> tuple[float, float, float]:
    try:
        values = tuple(float(value) for value in percentiles)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "percentiles must be three numbers (low, median, high)"
        ) from exc
    if len(values) != 3:
        raise ValueError(
            "percentiles must be three numbers (low, median, high), "
            f"got {len(values)}"
        )
    low, mid, high = values
    if not all(np.isfinite(values)):
        raise ValueError("percentiles must be finite")
    if not (0.0 <= low < mid < high <= 100.0):
        raise ValueError(
            "percentiles must satisfy 0 <= low < median < high <= 100, "
            f"got {values}"
        )
    return low, mid, high


def _percentile_band(
    samples: NDArray[np.floating],
    percentiles: tuple[float, float, float],
) -> AsdPercentiles:
    stacked = np.asarray(samples, dtype=float)
    if stacked.ndim != 2 or stacked.shape[0] < 2:
        raise ValueError("bands need at least two ensemble spectra")
    lower, median, upper = np.percentile(stacked, percentiles, axis=0)
    return AsdPercentiles(
        lower=np.asarray(lower, dtype=float),
        median=np.asarray(median, dtype=float),
        upper=np.asarray(upper, dtype=float),
    )


def _clone_loop(loop: Any) -> Any:
    cloned = copy.deepcopy(loop)
    components = getattr(cloned, "components_dict", None)
    if isinstance(components, dict):
        for component in components.values():
            component._loop = cloned
    update = getattr(cloned, "update", None)
    if callable(update):
        update()
    return cloned


def _require_ensemble_size(n_samples: int, kind: str) -> None:
    if n_samples < 2:
        raise ValueError(f"{kind} needs at least two samples, got {n_samples}")


class NoiseSource:
    """One amplitude spectral density injected at a named loop node.

    Parameters
    ----------
    name : str
        Label used as the key in budget contributions.
    f : array_like
        Frequency grid in hertz. Must be 1-D, finite, and strictly increasing.
    asd : array_like
        Amplitude spectral density on ``f``. Same shape as ``f``, finite, and
        non-negative. The unit excludes the ``1/sqrt(Hz)`` factor, matching
        ``LOOP.noise_propagation_asd``.
    inject : str
        Component name where the noise enters the loop. The name is checked
        against the loop when the source is added to a ``NoiseBudget``.
    unit : Dimension, str, or None, optional
        Unit of ``asd``. ``None`` is dimensionless. A string such as ``"Hz"``
        is parsed into a ``Dimension``.
    sps : float, optional
        Sample rate of this source in hertz. Stored for later multi-rate
        resampling. ``None`` means the source already sits on the budget grid.

    Attributes
    ----------
    name, f, asd, inject, unit, sps
        Validated copies of the constructor arguments.
    """

    def __init__(
        self,
        name: str,
        f: ArrayLike,
        asd: ArrayLike,
        inject: str,
        unit: UnitLike = None,
        sps: Optional[float] = None,
    ) -> None:
        self.name = _validate_name(name, "name")
        self.f = _validate_frequency(f)
        self.asd = _validate_asd(asd, self.f)
        self.inject = _validate_name(inject, "inject")
        self.unit = as_dimension(unit)
        if sps is None:
            self.sps = None
        else:
            if not isinstance(sps, (int, float)) or isinstance(sps, bool) or sps <= 0:
                raise ValueError(f"sps must be a positive number, got {sps!r}")
            self.sps = float(sps)

    def __repr__(self) -> str:
        unit = self.unit.unit_string() or "dimensionless"
        return (
            f"NoiseSource({self.name!r}, inject={self.inject!r}, "
            f"unit={unit!r}, n={self.f.size})"
        )

    @classmethod
    def from_quantization(
        cls,
        name: str,
        f: ArrayLike,
        inject: str,
        sps: float,
        word_length: int,
        fractional_bits: int,
        unit: UnitLike = None,
    ) -> "NoiseSource":
        """Build a white rounding-noise source for one digital output word.

        The source ASD is constant on ``f``. LoopKit ASDs are one-sided, so
        a rounding point with LSB ``q = 2**(-fractional_bits)`` and variance
        ``q**2/12`` has

        ``asd = sqrt(2 * (q**2/12) / sps)``.

        ``inject`` is the loop node where that rounding noise enters, using
        the same path convention as any other :class:`NoiseSource`.
        """
        from loopkit.components.filters import rounding_noise

        model = rounding_noise(sps, word_length, fractional_bits)
        freq = np.asarray(f, dtype=float)
        return cls(
            name,
            freq,
            model.asd_spectrum(freq),
            inject=inject,
            unit=unit,
            sps=model.sps,
        )


_OUTPUTS = ("closed", "open")


def _loop_nodes(loop: Any) -> List[str]:
    components = getattr(loop, "components_dict", None)
    if not isinstance(components, dict):
        raise ValueError("loop must provide a components_dict of named nodes")
    return list(components)


def _require_node(loop: Any, name: Optional[str], field: str) -> Optional[str]:
    if name is None:
        return None
    node = _validate_name(name, field)
    nodes = _loop_nodes(loop)
    if node not in nodes:
        raise ValueError(f"unknown {field} point: {node!r}")
    return node


def _grids_match(left: NDArray[np.floating], right: NDArray[np.floating]) -> bool:
    return left.shape == right.shape and np.array_equal(left, right)


def _component_unit(component: Any) -> Dimension:
    unit = getattr(component, "unit", None)
    if unit is None:
        return Dimension(dimensionless=True)
    return unit


def _series_unit(components: list) -> Dimension:
    unit = Dimension(dimensionless=True)
    for component in components:
        unit = unit * _component_unit(component)
    return unit


class NoiseBudget:
    """Collect independent noise sources and evaluate them at one loop node.

    Parameters
    ----------
    loop : LOOP
        Loop whose named components are the injection and observation nodes.
        The loop must already contain those components. ``update()`` is called
        when the closed-loop responses are still unset.
    f : array_like
        Frequency grid in hertz used for every contribution.
    observe : str or None
        Observation node. The path runs from each injection point up to, but
        not including, this node, matching ``LOOP.noise_propagation_asd``.
        ``None`` leaves the stop node unset, which applies the closed-loop
        error response when ``output="closed"``.
    output : {"closed", "open"}, optional
        ``"closed"`` multiplies by the error response ``E``. ``"open"`` uses
        the open path only. Default is ``"closed"``.

    Attributes
    ----------
    loop, f, observe, output
        Constructor arguments after validation.
    sources : list of NoiseSource
        Sources in the order they were added.

    Notes
    -----
    Each source keeps its own optional ``sps``. Propagation evaluates every
    component on the path at that component's own sample rate, so a path can
    cross a rate transition. Every source grid must still match ``f``.
    ``plot()`` draws each contribution and the total. ``rms_table()``
    integrates those spectra with ``integral_rms``.
    ``bands_from_responses()`` and ``bands_from_sweep()`` return percentile
    bands of those spectra.
    """

    def __init__(
        self,
        loop: Any,
        f: ArrayLike,
        observe: Optional[str],
        output: str = "closed",
    ) -> None:
        _loop_nodes(loop)
        if output not in _OUTPUTS:
            raise ValueError(
                f"output must be 'closed' or 'open', got {output!r}"
            )
        self.loop = loop
        self.f = _validate_frequency(f)
        self.observe = _require_node(loop, observe, "observation")
        self.output = output
        self.sources: List[NoiseSource] = []
        self._ensure_loop_ready()

    def add(self, source: NoiseSource) -> None:
        """Add one source. Unknown injection points raise ``ValueError``."""
        if not isinstance(source, NoiseSource):
            raise ValueError(
                f"source must be a NoiseSource, got {type(source).__name__}"
            )
        if any(existing.name == source.name for existing in self.sources):
            raise ValueError(f"source {source.name!r} is already in the budget")
        _require_node(self.loop, source.inject, "injection")
        if not _grids_match(source.f, self.f):
            raise ValueError(
                f"source {source.name!r} frequency grid does not match the budget grid"
            )
        self.sources.append(source)

    def total_asd(self) -> NDArray[np.floating]:
        """Return the quadrature sum of independent source contributions.

        ``total[k] = sqrt(sum_i contrib_i[k]**2)``. The result has the same
        length as ``f`` and the observation-point unit of the contributions.
        """
        contrib = self.contributions()
        stacked = np.vstack([contrib[name] for name in contrib])
        return np.sqrt(np.sum(stacked * stacked, axis=0))

    def plot(
        self,
        ax: Optional[Any] = None,
        *,
        figsize: tuple[float, float] = (5.0, 4.0),
        title: Optional[str] = None,
        legend: bool = True,
        bands: Optional[UncertaintyBands] = None,
    ) -> Axes:
        """Plot each source contribution and the quadrature total.

        The axes are log-log. Each line is labelled with the source name, and
        the total is labelled ``total``. The y-axis label carries the
        observation-point unit and the ``1/sqrt(Hz)`` factor of an amplitude
        spectral density.

        Parameters
        ----------
        ax : matplotlib.axes.Axes, optional
            Axes to draw on. ``None`` creates a new figure.
        figsize : tuple of float, optional
            Figure size used when ``ax`` is omitted. Default is ``(5, 4)``.
        title : str, optional
            Axes title. ``None`` names the observation node.
        legend : bool, optional
            Draw a legend. Default is True.
        bands : UncertaintyBands, optional
            Percentile bands to shade under each contribution and the total.
            ``None`` draws the nominal lines only.

        Returns
        -------
        matplotlib.axes.Axes
            The axes that hold the plot.
        """
        import matplotlib.pyplot as plt

        from loopkit.plots import default_rc

        contrib = self.contributions()
        total = self.total_asd()
        if bands is not None:
            self._require_plot_bands(bands, contrib)
        unit_text = self.unit.unit_string()
        asd_unit = f"{unit_text}/sqrt(Hz)" if unit_text else "1/sqrt(Hz)"

        with plt.rc_context(default_rc):
            if ax is None:
                _fig, ax = plt.subplots(figsize=figsize)
            for name, asd in contrib.items():
                (line,) = ax.loglog(self.f, asd, label=name)
                if bands is not None:
                    band = bands.contributions[name]
                    ax.fill_between(
                        self.f,
                        band.lower,
                        band.upper,
                        color=line.get_color(),
                        alpha=0.25,
                        linewidth=0,
                    )
            (total_line,) = ax.loglog(self.f, total, label="total")
            if bands is not None:
                ax.fill_between(
                    self.f,
                    bands.total.lower,
                    bands.total.upper,
                    color=total_line.get_color(),
                    alpha=0.25,
                    linewidth=0,
                )
            ax.set_xlabel("Frequency (Hz)")
            ax.set_ylabel(f"ASD ({asd_unit})")
            if title is None:
                node = self.observe if self.observe is not None else "error"
                title = f"Noise budget at {node}"
            ax.set_title(title)
            if legend:
                ax.legend()
            ax.grid(True, which="both")
        return ax

    def rms_table(self, pass_band: PassBand = None) -> RmsTable:
        """Return each source RMS and its share of the total RMS power.

        Each spectrum is integrated with ``loopkit.dsp.integral_rms``.
        ``pass_band`` is ``(f_min, f_max)`` in hertz and is forwarded to that
        helper. ``None`` uses the whole budget grid.

        The share of source ``i`` is ``rms_i**2 / total_rms**2``. Independent
        sources add in quadrature, so the shares of RMS power sum to one when
        the total RMS is positive. A zero total gives every source a share of
        zero.

        Returns
        -------
        RmsTable
            Rows in source insertion order. ``str(table)`` is a text table.
        """
        contrib = self.contributions()
        total = self.total_asd()
        total_rms = integral_rms(self.f, total, pass_band=pass_band)
        total_power = total_rms * total_rms
        rows = []
        for name, asd in contrib.items():
            rms = integral_rms(self.f, asd, pass_band=pass_band)
            share = 0.0 if total_power == 0.0 else (rms * rms) / total_power
            rows.append(RmsContribution(name=name, rms=rms, share=share))
        stored_band = None
        if pass_band is not None:
            stored_band = (float(pass_band[0]), float(pass_band[1]))
        return RmsTable(
            rows=tuple(rows),
            total_rms=total_rms,
            unit=self.unit,
            pass_band=stored_band,
        )

    def bands_from_responses(
        self,
        component: str,
        responses: Sequence[ArrayLike],
        *,
        f: Optional[ArrayLike] = None,
        percentiles: Sequence[float] = (16.0, 50.0, 84.0),
    ) -> UncertaintyBands:
        """Return percentile bands from repeated measured responses.

        ``component`` names an ``FRDComponent`` on the budget loop.
        ``responses`` is a sequence of complex response arrays for that
        block. Each array is evaluated on ``f`` when that grid is given,
        otherwise on the component's stored sample frequencies. The loop
        on this budget is not modified.

        At each frequency the lower, median, and upper values are the
        requested percentiles of the ensemble of propagated ASDs. The
        total band is the same percentile of the ensemble of quadrature
        totals.

        Parameters
        ----------
        component : str
            Name of the FRD block whose response is replaced.
        responses : sequence of array_like
            Repeated complex responses. At least two arrays are required.
        f : array_like, optional
            Sample frequencies of ``responses``. ``None`` uses the FRD
            sample grid already stored on ``component``.
        percentiles : sequence of float, optional
            ``(low, median, high)`` in percent. Default is
            ``(16, 50, 84)``.

        Returns
        -------
        UncertaintyBands
            Bands for each source and for the total.
        """
        from loopkit.components.frd import FRDComponent, validate_frd_arrays

        if not self.sources:
            raise ValueError("noise budget has no sources")
        chosen = _validate_percentiles(percentiles)
        name = _require_node(self.loop, component, "component")
        block = self.loop.components_dict[name]
        if not isinstance(block, FRDComponent):
            raise ValueError(
                f"component {name!r} must be an FRDComponent, "
                f"got {type(block).__name__}"
            )
        try:
            n_responses = len(responses)
        except TypeError as exc:
            raise ValueError("responses must be a sequence of arrays") from exc
        _require_ensemble_size(n_responses, "responses")
        sample_f = block.f if f is None else f

        contrib_samples: Dict[str, List[NDArray[np.floating]]] = {
            source.name: [] for source in self.sources
        }
        total_samples: List[NDArray[np.floating]] = []
        for response in responses:
            freq, values = validate_frd_arrays(sample_f, response)
            trial = _clone_loop(self.loop)
            current = trial.components_dict[name]
            replacement = FRDComponent(
                current.name,
                current.sps,
                f=freq,
                response=values,
                unit=current.unit,
                interp=current.interp,
                extrapolate=current.extrapolate,
                power=current.power,
            )
            trial.replace_component(name, replacement, loop_update=True)
            replacement._loop = trial
            contrib, total = self._spectra_on_loop(trial)
            for source_name, asd in contrib.items():
                contrib_samples[source_name].append(asd)
            total_samples.append(total)

        return self._bands_from_samples(contrib_samples, total_samples, chosen)

    def bands_from_sweep(
        self,
        prop_name: str,
        values: Sequence,
        *,
        percentiles: Sequence[float] = (16.0, 50.0, 84.0),
    ) -> UncertaintyBands:
        """Return percentile bands from a one-dimensional parameter sweep.

        The sweep is ``parameter_sweep_1d`` on this budget's loop. Each
        swept value is applied to a copy of that loop, the budget is
        propagated again, and the lower, median, and upper ASDs are the
        requested percentiles of that ensemble. The original loop is not
        modified.

        ``prop_name`` must already exist on the loop, which
        ``register_component_properties()`` provides for names such as
        ``Gain_gain``. The sweep uses the positive frequencies of the
        budget grid.

        Parameters
        ----------
        prop_name : str
            Loop property to sweep.
        values : sequence
            Values assigned to ``prop_name``. At least two values are
            required.
        percentiles : sequence of float, optional
            ``(low, median, high)`` in percent. Default is
            ``(16, 50, 84)``.

        Returns
        -------
        UncertaintyBands
            Bands for each source and for the total.
        """
        from loopkit.simulation import parameter_sweep_1d

        if not self.sources:
            raise ValueError("noise budget has no sources")
        chosen = _validate_percentiles(percentiles)
        try:
            n_values = len(values)
        except TypeError as exc:
            raise ValueError("values must be a sequence") from exc
        _require_ensemble_size(n_values, "values")
        sweep_f = self.f[self.f > 0.0]
        if sweep_f.size == 0:
            raise ValueError(
                "bands_from_sweep needs at least one positive frequency"
            )
        sweep = parameter_sweep_1d(self.loop, prop_name, values, sweep_f)

        contrib_samples: Dict[str, List[NDArray[np.floating]]] = {
            source.name: [] for source in self.sources
        }
        total_samples: List[NDArray[np.floating]] = []
        for value in sweep["parameter_values"]:
            trial = _clone_loop(self.loop)
            setattr(trial, prop_name, value.item() if hasattr(value, "item") else value)
            update = getattr(trial, "update", None)
            if callable(update):
                update()
            contrib, total = self._spectra_on_loop(trial)
            for source_name, asd in contrib.items():
                contrib_samples[source_name].append(asd)
            total_samples.append(total)

        return self._bands_from_samples(contrib_samples, total_samples, chosen)

    def contributions(self) -> Dict[str, NDArray[np.floating]]:
        """Return each source ASD after propagation to the observation point.

        Keys are source names, in insertion order. Every contribution uses
        the same observation unit; a mismatch raises ``ValueError``.
        """
        propagated = self._propagated()
        return {name: asd for name, (asd, _unit) in propagated.items()}

    def contribution_units(self) -> Dict[str, Dimension]:
        """Return the observation-point unit of each source contribution."""
        propagated = self._propagated()
        return {name: unit for name, (_asd, unit) in propagated.items()}

    @property
    def unit(self) -> Dimension:
        """Unit of the contributions at the observation point."""
        units = self.contribution_units()
        if not units:
            raise ValueError("noise budget has no sources")
        return next(iter(units.values()))

    def _propagated(self) -> Dict[str, tuple]:
        if not self.sources:
            raise ValueError("noise budget has no sources")
        self._ensure_loop_ready()
        propagated: Dict[str, tuple] = {}
        for source in self.sources:
            propagated[source.name] = self._propagate_source(source)
        self._require_matching_units(propagated)
        return propagated

    def _propagate_source(
        self, source: NoiseSource
    ) -> tuple:
        tf = self._path_tf(source.inject)
        asd_prop = np.abs(tf) * source.asd
        unit_prop = self._path_unit(source.inject) * source.unit
        return asd_prop, unit_prop

    def _path_tf(self, inject: str) -> NDArray[np.complexfloating]:
        closed = self.output == "closed"
        if not closed and self.observe is None:
            return np.ones(self.f.shape, dtype=complex)
        path_tf = self._series_tf(self._path_components(inject))
        if not closed:
            return path_tf
        loop_tf = self._series_tf(list(self.loop.components_dict.values()))
        return path_tf / (1 + loop_tf)

    def _path_unit(self, inject: str) -> Dimension:
        closed = self.output == "closed"
        if self.observe is None and not closed:
            return Dimension(dimensionless=True)
        if closed and self.observe is not None and inject == self.observe:
            return _component_unit(getattr(self.loop, "Hc", None))
        unit = _series_unit(self._path_components(inject))
        if closed:
            unit = unit * _component_unit(getattr(self.loop, "Ec", None))
        return unit

    def _path_components(self, inject: str) -> list:
        components, _path = self.loop.collect_components(inject, self.observe)
        return list(components)

    def _series_tf(self, components: list) -> NDArray[np.complexfloating]:
        tf = np.ones(self.f.shape, dtype=complex)
        for component in components:
            tf *= np.asarray(component.TF(f=self.f))
        return tf

    def _require_matching_units(self, propagated: Dict[str, tuple]) -> None:
        units = [unit for _asd, unit in propagated.values()]
        reference = units[0]
        for name, (_asd, unit) in propagated.items():
            if unit != reference:
                raise ValueError(
                    "mismatched units at the observation point: "
                    f"{name!r} is {unit.unit_string() or 'dimensionless'!r}, "
                    f"expected {reference.unit_string() or 'dimensionless'!r}"
                )

    def _spectra_on_loop(
        self, loop: Any
    ) -> Tuple[Dict[str, NDArray[np.floating]], NDArray[np.floating]]:
        trial = NoiseBudget(
            loop, f=self.f, observe=self.observe, output=self.output
        )
        for source in self.sources:
            trial.add(source)
        return trial.contributions(), trial.total_asd()

    def _bands_from_samples(
        self,
        contrib_samples: Mapping[str, Sequence[NDArray[np.floating]]],
        total_samples: Sequence[NDArray[np.floating]],
        percentiles: tuple[float, float, float],
    ) -> UncertaintyBands:
        contributions = {
            name: _percentile_band(np.vstack(samples), percentiles)
            for name, samples in contrib_samples.items()
        }
        total = _percentile_band(np.vstack(list(total_samples)), percentiles)
        n_samples = len(total_samples)
        return UncertaintyBands(contributions, total, percentiles, n_samples)

    def _require_plot_bands(
        self,
        bands: UncertaintyBands,
        contrib: Mapping[str, NDArray[np.floating]],
    ) -> None:
        if not isinstance(bands, UncertaintyBands):
            raise ValueError(
                "bands must be an UncertaintyBands, "
                f"got {type(bands).__name__}"
            )
        missing = [name for name in contrib if name not in bands.contributions]
        if missing:
            raise ValueError(
                "bands are missing contributions for "
                + ", ".join(repr(name) for name in missing)
            )
        for name, asd in contrib.items():
            band = bands.contributions[name]
            for field, values in (
                ("lower", band.lower),
                ("median", band.median),
                ("upper", band.upper),
            ):
                if np.shape(values) != asd.shape:
                    raise ValueError(
                        f"bands.{name} {field} shape {np.shape(values)} "
                        f"does not match the budget grid {asd.shape}"
                    )
        for field, values in (
            ("lower", bands.total.lower),
            ("median", bands.total.median),
            ("upper", bands.total.upper),
        ):
            if np.shape(values) != self.f.shape:
                raise ValueError(
                    f"bands.total {field} shape {np.shape(values)} "
                    f"does not match the budget grid {self.f.shape}"
                )

    def _ensure_loop_ready(self) -> None:
        if getattr(self.loop, "Gf", None) is None:
            update = getattr(self.loop, "update", None)
            if not callable(update):
                raise ValueError("loop must be updated before building a noise budget")
            if not self.loop.components_dict:
                raise ValueError(
                    "noise budget requires at least one component in the loop"
                )
            update()

    def __repr__(self) -> str:
        return (
            f"NoiseBudget(observe={self.observe!r}, output={self.output!r}, "
            f"n_sources={len(self.sources)})"
        )
