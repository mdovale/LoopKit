# Tutorials

These pages are worked examples. Each Python listing runs from top to bottom.

- [Measured response](measured-response.md) puts tabulated frequencies into an `FRDComponent` and fits a rational model with `to_rational`.
- [Laser-lock noise budget](laser-lock-budget.md) builds a closed-loop `LaserLock` budget with `NoiseBudget` and `NoiseSource`.
- [PLL demo](pll-demo.md) builds a digital `PLL`, reads the margins, and overlays Bode plots while one property changes.
- [Laser lock](laser-lock.md) builds a heterodyne `LaserLock` and plots the mixer, low-pass, servo, plant, and loop.
- [Rate transition](rate-transition.md) shows `RateTransitionComponent` for a 40 MHz to 20 MHz downsample and the matching upsample.

The notebooks under `notebooks/` stay in the repository. The PLL, laser-lock, and rate-transition pages are the 2.0 Markdown form of notebooks 0.1, 1.0, and 1.5.
