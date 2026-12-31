---
# Use plain text in the title; do not use backticks for code formatting.
title: 'LoopKit: closed-loop noise budgets for digital and mixed-rate metrology loops'
tags:
  - Python
  - control systems
  - noise budget
  - frequency response
  - laser locking
  - phase-locked loop
  - mixed-rate systems
authors:
  - name: Miguel Dovale
    corresponding: true
    affiliation: 1
    # PLACEHOLDER: replace 0000-0000-0000-0000 with Miguel Dovale's ORCID before submission.
    orcid: 0000-0000-0000-0000
affiliations:
  # PLACEHOLDER: replace this affiliation with Miguel Dovale's institution before submission.
  - name: Independent Researcher
    index: 1
date: 31 December 2026
bibliography: paper.bib
---

# Summary

A precision measurement often sits inside a feedback loop. A laser frequency lock, a digital phase-locked loop, and an interferometric readout all compare a sensor signal with a reference, filter the error, and drive an actuator. The residual noise at a chosen point in that loop is the closed-loop noise. A noise budget lists each independent source, propagates it to that point, and adds the contributions so a designer can see which term dominates.

LoopKit is a Python library that builds such a loop as an ordered chain of blocks and turns the chain into a closed-loop noise budget. A block may be a rational transfer function, a digital filter, a controller, a delay, a rate change, or a measured frequency response. Frequencies are in hertz. With unity feedback the open-loop gain is the product of the blocks, the closed-loop gain is $G/(1+G)$, and the error response is $1/(1+G)$. The same objects cover a single-rate digital loop and a path whose analog-to-digital converter, servo, and actuator run at different sample rates.

The intended users are researchers and instrument builders who already have plant models, measured responses, and noise spectra, and who need a reproducible budget for a digital or mixed-rate metrology loop.

# Statement of need

Laser locks, phase-locked loops, interferometric readout, and gravitational-wave instrumentation share one analysis problem. The loop is assembled from mixed pieces: a modeled actuator, a measured plant, a digital filter whose coefficients will be quantized, and noise that enters at different nodes. The closed-loop spectrum at the sensor, the actuator, or an intermediate tap is a product of those pieces. Several independent amplitude spectral densities then add in quadrature. The useful result is the per-source contribution, the total, an integrated RMS, and a statement of how far the total moves when a measured response or a gain is uncertain.

General linear-system libraries already evaluate transfer functions and frequency responses. They do not, by themselves, produce that budget. Instrument noise calculators already produce budgets for specific detectors. They do not model a mixed measured and modeled digital loop with rate changes, fixed-point filters, and rounding noise. LoopKit is the Python tool that fills that gap: it turns measured and modeled block responses into a closed-loop noise budget for digital and mixed-rate metrology loops.

# State of the field

The Python Control Systems Library (`python-control`) implements transfer functions, state-space models, frequency response, and interconnection for linear time-invariant systems [@fuller2021]. SciPy's `scipy.signal` module supplies continuous and discrete LTI objects, filter design, and frequency-response evaluation [@virtanen2020; @scipysignal]. Both are the right tools for modeling an LTI plant or a compensator. Neither package is a noise-budget calculator. A user who starts from `python-control` or `scipy.signal` still has to interpolate a measured plant onto the analysis grid, carry units through a named injection path, evaluate each block at its own sample rate, add independent spectra in quadrature, quantize second-order-section coefficients, inject arithmetic rounding noise, and form uncertainty bands from repeated measurements or a parameter sweep.

`pygwinc` computes and plots noise budgets for ground-based gravitational-wave detectors [@rollins2020]. Its primary content is a set of analytic noise models for those instruments, including quantum noise, coating and substrate thermal noise, suspension thermal noise, and residual gas noise. It also exposes a more general budget interface that can combine measured or calculated traces. That interface is still a detector-budget calculator. It does not represent a digital servo as a chain of named blocks, mix a measured plant with a modeled controller, evaluate a multi-rate path, or quantize a fixed-point second-order-section filter and inject the associated rounding noise.

LoopKit was written as a loop library rather than as an extension of those packages. The research object is the closed metrology loop: named nodes, mixed block types, digital sample rates, and a budget observed at one node. Building that object on top of a general LTI toolbox would still leave the budget, the mixed-rate path, the fixed-point filter, and the uncertainty band as user code. Building it inside an instrument-specific calculator would tie the analysis to one detector model. The library therefore owns the loop and the budget, and it uses NumPy, SciPy, Matplotlib, and `python-control` for arrays, filter algebra, figures, and transfer-function conversion [@harris2020; @virtanen2020; @hunter2007; @fuller2021].

# Functionality

LoopKit 2.0 provides the following capabilities.

A `Component` holds a discrete transfer function built from a string expression, a scalar gain, a `python-control` object, or numerator and denominator coefficients. A continuous-time string is discretized at the block sample rate. A `LOOP` multiplies its components in insertion order and evaluates the open-loop, closed-loop, and error responses on a frequency grid.

An `FRDComponent` stores a measured frequency response. Queries on a stored sample return that sample. Between samples, log-frequency interpolation unwraps the phase and interpolates magnitude and phase against log frequency. Outside the measured band, optional power-law extrapolation continues the response as $a\,(j 2\pi f)^{p}$, anchored on the first or last sample. `to_rational` fits the stored samples with relaxed vector fitting, following Gustavsen and Semlyen [-@gustavsen1999] with the relaxed non-triviality condition of Gustavsen [-@gustavsen2006]. The continuous fit is discretized with the bilinear transform and returned as a rational `Component`, together with the RMS residual and the largest relative residual on the samples.

`NoiseBudget` takes a loop, a frequency grid, and an observation node. Each `NoiseSource` is an amplitude spectral density injected at a named node. The path from injection to observation uses each block's own sample rate, so a rate transition on a multi-rate laser lock is another factor in the product. Contributions add in quadrature. The budget reports the per-source spectra, the total, a log-log figure, and an RMS table whose shares of RMS power sum to one. `NoiseSource.from_quantization` builds the white one-sided spectrum of uniform rounding on a fixed-point grid. Separately, `quantize_sos` rounds second-order-section coefficients onto a signed fixed-point word, and `IIRFilterComponent.from_quantized_sos` drops the quantized filter into a loop.

Uncertainty bands come from two ensembles. `bands_from_responses` replaces one measured block with each repeated response and records percentiles of the resulting contributions and of the quadrature total. `bands_from_sweep` rebuilds the budget at each value of a registered loop parameter. The default percentiles are 16, 50, and 84. The total band is the percentile of the ensemble of totals, not the quadrature of the per-source bands.

Ready-made loops include a digital phase-locked loop, a heterodyne laser lock, a multi-rate optical lock, and `NPROLaserLock`, a two-actuator lock of an Nd:YAG non-planar ring oscillator with a fast PZT path and a slow temperature path. The NPRO noise call evaluates the combined closed-loop sensitivity, and a chosen inner-loop path, through `NoiseBudget`.

# Software design

The loop is an ordered chain with unity feedback. There is no separate feedback list. That choice matches the digital servo diagrams used in the laser-lock and phase-locked-loop models: each named block is one factor, and a noise path is a contiguous segment of the same chain. Open-loop and closed-loop responses are then products and the usual $G/(1+G)$ combinations, evaluated at the frequencies the caller supplies.

Measured data stay measured until the caller asks for a fit. An `FRDComponent` has no polynomial transfer function. Interpolation and optional extrapolation make the samples usable on a budget grid that does not coincide with the measurement grid. Vector fitting is a separate conversion that returns a rational block and the fit residuals, so a later time-domain calculation can use a polynomial model without discarding the original samples.

Each block carries its own sample rate. A multi-rate loop evaluates every factor at the frequency requested by the caller, using that factor's rate. The budget follows the same rule on the injection-to-observation path. Units travel with the blocks and with each source. Two sources that land on different observation units are rejected rather than added.

Coefficient quantization and arithmetic rounding are kept distinct. Quantizing the taps changes the stored filter. Rounding noise is a white source injected at a named node. A budget can therefore show a quantized filter and a rounding term as separate contributions.

# Research impact statement

LoopKit is developed in the open at [https://github.com/mdovale/LoopKit](https://github.com/mdovale/LoopKit) and is distributed on PyPI as `loopkit`. The public history includes tagged 1.x releases, a changelog, a reference manual, and an automated test suite run on Python 3.9, 3.10, 3.12, and 3.13. Version 2.0 adds the measured-response block, the multi-source budget, multi-rate paths, fixed-point second-order sections, arithmetic rounding noise, and uncertainty bands described above.

The research application already encoded in the library is the closed-loop noise of digital metrology servos. The NPRO example combines a phase-locked-loop readout with PZT and temperature actuators and evaluates the residual spectrum through the same budget used for a single-rate loop. The multi-rate laser-lock model places an analog-to-digital converter, a second-order-section filter, a servo, and an actuator on distinct sample rates and evaluates the budget along that path. Those examples, the reference pages, and the tests are the reproducible materials a new user can run after `pip install loopkit`. External adoption beyond the repository is not claimed here.

# Acknowledgements

LoopKit is based on an initial implementation by Kohei Yamamoto. The vector-fitting algorithm follows the published methods of Bjørn Gustavsen and Adam Semlyen.

# References
