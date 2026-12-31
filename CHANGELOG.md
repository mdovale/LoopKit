# Changelog

All notable changes to LoopKit are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

LoopKit 2.0.0 is in development. The breaking changes from 1.x are listed in [docs/migration.md](docs/migration.md).

### Changed

- Controller `gain_scale` defaults to `"linear"` on `PIControllerComponent`, `DoubleIntegratorComponent`, and `PIIControllerComponent`. Pass `gain_scale="log2"` to keep the 1.x interpretation, where a gain `g` means a linear gain of `2**g`. See [docs/migration.md](docs/migration.md).
- `LOOP.noise_propagation_asd` and `LOOP.noise_propagation_t` start at the first component when `_from` is omitted. Pass `_from="PD"` to keep the 1.x start node on a loop that has one. See [docs/migration.md](docs/migration.md).
- `NPROLaserLock.noise_propagation_asd` honors `_from` and `_to`. Omitting both arguments still returns the combined closed-loop sensitivity `1/(1+G)`. See [docs/migration.md](docs/migration.md).
- `old_parameter_sweep_1d` is removed. Use `parameter_sweep_1d`. See [docs/migration.md](docs/migration.md).
- The source distribution ships `CHANGELOG.md` and no longer grafts a missing `examples` directory.

### Added

- Public loops and component classes are exported from the top-level `loopkit` package, including `PLL`, `NPROLaserLock`, `PIControllerComponent`, and `Dimension`. Submodule imports and the old `loopkit.pll`, `loopkit.mokulaserlock`, and `loopkit.nprolaserlock` aliases still work.
- [docs/migration.md](docs/migration.md) records each breaking change from 1.x to 2.0.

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

[Unreleased]: https://github.com/mdovale/LoopKit/compare/1.1.0...HEAD
[1.1.0]: https://github.com/mdovale/LoopKit/compare/1.0.1...HEAD
[1.0.2]: https://github.com/mdovale/LoopKit/commit/8eacf70a82f73b821d6f03d0360906aefbd959d2
[1.0.1]: https://github.com/mdovale/LoopKit/releases/tag/1.0.1
[1.0.0]: https://github.com/mdovale/LoopKit/releases/tag/1.0.0
