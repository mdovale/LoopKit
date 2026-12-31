# Changelog

All notable changes to LoopKit are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [2.0.0] - 2026-12-31

LoopKit 2.0.0 is the measured-response and noise-budget release. The breaking changes from 1.x, with before-and-after snippets, are in [docs/migration.md](docs/migration.md).

### Breaking changes

- Controller `gain_scale` defaults to `"linear"` on `PIControllerComponent`, `DoubleIntegratorComponent`, and `PIIControllerComponent`. A constructor argument is now the gain itself. In 1.x an omitted `gain_scale` treated that argument as a log2 exponent, so a gain `g` meant a linear gain of `2**g`. Pass `gain_scale="log2"` to keep the 1.x interpretation. `PLL`, `NPROLaserLock`, and the README example already pass the scale they need. See [docs/migration.md](docs/migration.md).
- `LOOP.noise_propagation_asd` and `LOOP.noise_propagation_t` start at the first component when `_from` is omitted. In 1.x the omitted start node was `"PD"`. Pass `_from="PD"` to keep that start on a loop that has a `"PD"` node. An empty loop raises `ValueError`. See [docs/migration.md](docs/migration.md).
- `NPROLaserLock.noise_propagation_asd` honors `_from` and `_to`. A path whose nodes sit on the PZT loop or the temperature loop matches `LOOP.noise_propagation_asd` on that loop. Nodes that exist on both loops follow the PZT loop. Omitting both arguments still returns the combined closed-loop sensitivity `1/(1+G)`. In 1.x those arguments were ignored. See [docs/migration.md](docs/migration.md).
- `old_parameter_sweep_1d` is removed. Accessing `loopkit.simulation.old_parameter_sweep_1d` raises `AttributeError`. Use `parameter_sweep_1d`. See [docs/migration.md](docs/migration.md).

### Deprecations

- The 1.1 warnings for `gain_scale`, the `"PD"` noise start, ignored NPRO path arguments, and `old_parameter_sweep_1d` are finished. Those calls no longer warn. The 2.0 behavior is listed under Breaking changes.
- The module aliases `loopkit.pll`, `loopkit.mokulaserlock`, and `loopkit.nprolaserlock` stay in place. Each name is the matching module under `loopkit.loops`. Submodule imports such as `from loopkit.loops import PLL` still work.
- `gain_scale="log2"` remains available on `PIControllerComponent`, `DoubleIntegratorComponent`, and `PIIControllerComponent`.

### Added

- `FRDComponent` stores a measured frequency response. A query on a stored sample returns that sample. With the default `interp="log"`, magnitude and unwrapped phase are interpolated against log frequency. `extrapolate="power"` continues the response outside the measured band as `a (j 2π f)**p`, anchored on the first or last sample. The default power is `-2`.
- `FRDComponent.to_rational` fits the stored samples with relaxed vector fitting and returns a `RationalFit`: a discrete rational `Component`, the RMS residual, and the largest relative residual on the samples. The continuous fit is discretized with the bilinear transform.
- `loopkit.vectfit3` is an independent implementation of Gustavsen and Semlyen, "Rational approximation of frequency domain responses by Vector Fitting", IEEE Trans. Power Delivery, 1999, with the relaxed non-triviality condition of Gustavsen, "Improving the pole relocating properties of vector fitting", IEEE Trans. Power Delivery, 2006.
- `NoiseSource` holds one amplitude spectral density, its frequency grid, injection node, and unit. `NoiseBudget` binds a loop, a grid, and an observation node. `contributions()` returns the per-source ASD at that node. `total_asd()` adds those contributions in quadrature. `plot()` draws the sources and the total. `rms_table()` integrates each contribution and reports the share of RMS power. On a multi-rate loop, each block on the injection-to-observation path is evaluated at its own sample rate, including a `RateTransition`.
- `quantize_sos` rounds second-order-section coefficients onto a signed fixed-point word. `IIRFilterComponent.from_quantized_sos` builds a loop block from those taps. `sos_quantization_error` reports the magnitude and phase change against the float filter. Overflow raises `ValueError`.
- `IIRFilterComponent.set_rounding_noise` stores the white arithmetic rounding model for one digital output word. `NoiseSource.from_quantization` builds the matching one-sided ASD `sqrt(2 * (q**2/12) / sps)` and injects it at a named node.
- `NoiseBudget.bands_from_responses` forms percentile bands by replacing one `FRDComponent` with each repeated response. `NoiseBudget.bands_from_sweep` rebuilds the budget at each value of a registered loop parameter. The default percentiles are 16, 50, and 84. `plot(bands=...)` shades those bands.
- `NPROLaserLock.noise_propagation_asd` evaluates the combined closed-loop sensitivity, and a chosen inner-loop path, through `NoiseBudget`.
- Public classes are exported from the top-level `loopkit` package, including `PLL`, `NPROLaserLock`, `PIControllerComponent`, `FRDComponent`, `NoiseBudget`, `NoiseSource`, and `Dimension`. `loopkit.__version__` is `"2.0.0"`.
- Tutorial pages cover a measured response, a laser-lock noise budget, the PLL demo, the laser lock, and a rate transition. [docs/migration.md](docs/migration.md) records each breaking change from 1.x to 2.0. Reference pages cover frequency-response data, the noise budget, SOS quantization, and vector fitting.
- `paper.md` and `paper.bib` draft the JOSS paper. `CITATION.cff` records the software citation for 2.0.0.
- `conda-recipe/` holds a conda-forge recipe draft for the PyPI sdist.

### Changed

- `import loopkit` loads public objects on first access and leaves Matplotlib, SciPy, and the loop packages unloaded.
- A loop that contains an `FRDComponent` builds frequency-domain `Gc`, `Hc`, and `Ec` blocks. `Component.modify`, `Component.update`, `Component.group_delay`, `Component.extrapolate_tf`, and `LOOP.noise_propagation_t` raise `ValueError` on a block with no rational transfer function.
- `loopkit.vectfit3` keeps the 1.x call names `vectfit`, `opts`, and the helper steps, and is now the independent paper implementation named above.
- Built-in loops pass `gain_scale` explicitly. The quickstart, PID notebooks, and README example pass `gain_scale="log2"` so their log2 exponents keep the 1.x meaning.
- The source distribution ships `CHANGELOG.md` and no longer grafts a missing `examples` directory.

### Fixed

- `NPROLaserLock.noise_propagation_asd` uses `_from` and `_to` when they are passed, instead of ignoring them.
- The unlicensed vector-fitting port is gone from the source distribution. The replacement module is the independent implementation described under Added.

## [1.1.0] - 2026-12-31

### Added

- Public classes and helpers are exported from the top-level `loopkit` package, including `Component`, `LOOP`, `Dimension`, the ready-made loops, and the component classes. Submodule imports and the old `loopkit.pll`, `loopkit.mokulaserlock`, and `loopkit.nprolaserlock` aliases still work.
- GitHub Actions runs the test suite on Python 3.9, 3.10, 3.12, and 3.13. The Python 3.9 job uses Ubuntu 24.04.
- GitHub Actions runs `ruff check` on each push and pull request.
- This changelog.

### Deprecated

Each item below raises `DeprecationWarning`. The 1.0 result is unchanged. Pass the explicit form to silence the warning. Details and replacements are in [docs/deprecations.md](docs/deprecations.md).

- Controller `gain_scale`: `PIControllerComponent`, `DoubleIntegratorComponent`, and `PIIControllerComponent` warn when `gain_scale` is omitted. Gains are still treated as log2 exponents. Pass `gain_scale="log2"` to keep that interpretation, or `gain_scale="linear"` for direct gains. LoopKit 2.0 will default `gain_scale` to `"linear"`. See [docs/deprecations.md](docs/deprecations.md).
- Noise start node: `LOOP.noise_propagation_asd` and `LOOP.noise_propagation_t` warn when `_from` is omitted. The start node is still `"PD"`. Pass `_from` explicitly. LoopKit 2.0 will start at the first component. See [docs/deprecations.md](docs/deprecations.md).
- `NPROLaserLock.noise_propagation_asd` path arguments: passing `_from` or `_to` warns. Those arguments are still ignored. Omit them for the current closed-loop sensitivity result. LoopKit 2.0 will honor the path arguments. See [docs/deprecations.md](docs/deprecations.md).
- `old_parameter_sweep_1d` warns and will be removed. Use `parameter_sweep_1d`. See [docs/deprecations.md](docs/deprecations.md).

### Fixed

- The GitHub Pages deploy no longer cancels an in-progress publish, and a transient deploy failure is retried.
- `LICENSE` is the plain BSD 3-Clause text. The export-control paragraph is gone.
- The README describes the loop as an ordered chain, lists the transfer-function inputs `Component` actually accepts, and drops claims the code does not support.

## [1.0.2] - 2026-03-03

This tree set the package version to 1.0.2. It was never tagged and never uploaded to PyPI. The last published release is 1.0.1.

### Added

- `LOOP.nyquist_plot` can draw the `|L| = 1` circle and a sensitivity keep-out disk.
- `MultiRateLaserLock` accepts `vco_sps == sps_loop` and skips the upsampler in that case.
- Notebook `0.9_loop-stability.ipynb` shows the Nyquist overlays.

## [1.0.1] - 2026-03-03

### Added

- `IIRFilterComponent` and `iir_from_sos` for arbitrary second-order-section IIR filters.
- `gain_scale="linear"` on `PIControllerComponent`, so `Kp` and `Ki` can be direct gains. The default stayed `"log2"`.
- `DownsampleComponent`, `RateTransitionComponent`, and `MultiRateLaserLock`.
- Zero-order-hold upsampling on `RateTransitionComponent`, and `vco_sps` on `MultiRateLaserLock`.
- README installation instructions, including the `pytikz` git install for block diagrams.

### Changed

- `point_to_point_component` and `point_to_point_tf` take `closed` in place of `suppression`.
- `Component.bode` and `Component.bode_plot` snap magnitude near 1 and phase near ±180° to avoid log and wrap-boundary glitches.

## [1.0.0] - 2026-03-02

First PyPI release of `loopkit`, after the rebrand from `looptools`.

[Unreleased]: https://github.com/mdovale/LoopKit/compare/2.0.0...HEAD
[2.0.0]: https://github.com/mdovale/LoopKit/compare/1.1.0...HEAD
[1.1.0]: https://github.com/mdovale/LoopKit/compare/1.0.1...HEAD
[1.0.2]: https://github.com/mdovale/LoopKit/commit/8eacf70a82f73b821d6f03d0360906aefbd959d2
[1.0.1]: https://github.com/mdovale/LoopKit/releases/tag/1.0.1
[1.0.0]: https://github.com/mdovale/LoopKit/releases/tag/1.0.0
