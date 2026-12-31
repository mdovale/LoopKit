"""Tests for the public loopkit package exports."""

import subprocess
import sys

import loopkit
import loopkit.components as components_module
import loopkit.loops as loops_module
from loopkit.component import Component as ComponentModule
from loopkit.loop import LOOP as LOOPModule

PUBLIC_EXPORTS = [
    "Component",
    "LOOP",
    "loops",
    "components",
    "Dimension",
    "NoiseBudget",
    "NoiseSource",
    "PLL",
    "LaserLock",
    "MultiRateLaserLock",
    "MokuLaserLock",
    "NPROLaserLock",
    "LaserLockPZT",
    "LaserLockTemp",
    "set_opamp_parameters",
    "OpAmp_dict",
    "PDComponent",
    "MultiplierComponent",
    "RightBitShiftComponent",
    "LPFComponent",
    "ButterworthLPFComponent",
    "TwoStageLPFComponent",
    "IIRFilterComponent",
    "SOSQuantization",
    "SOSResponseError",
    "iir_from_sos",
    "quantize_sos",
    "sos_quantization_error",
    "PIControllerComponent",
    "DoubleIntegratorComponent",
    "PIIControllerComponent",
    "MokuPIDSymbolicController",
    "MokuPIDController",
    "DSPDelayComponent",
    "DownsampleComponent",
    "RateTransitionComponent",
    "PAComponent",
    "LUTComponent",
    "ActuatorComponent",
    "ImplicitAccumulatorComponent",
    "LeadLagComponent",
    "FRDComponent",
]


def test_package_version_is_2_0_0():
    """loopkit.__version__ is the 2.0.0 release string."""
    assert loopkit.__version__ == "2.0.0"


def test_component_and_loop_import_from_package():
    """from loopkit import Component, LOOP works and matches the submodules."""
    from loopkit import Component, LOOP

    assert Component is ComponentModule
    assert LOOP is LOOPModule
    assert loopkit.Component is ComponentModule
    assert loopkit.LOOP is LOOPModule


def test_loops_and_components_import_from_package():
    """loopkit.loops and loopkit.components are the public subpackages."""
    from loopkit import components, loops

    assert loops is loops_module
    assert components is components_module
    assert loopkit.loops is loops_module
    assert loopkit.components is components_module
    assert loops.PLL is loopkit.PLL
    assert components.PIControllerComponent is loopkit.PIControllerComponent


def test_public_all_lists_and_resolves_exports():
    """__all__ lists the public names, and each name is the defining object."""
    assert loopkit.__all__ == PUBLIC_EXPORTS
    for name in PUBLIC_EXPORTS:
        exported = getattr(loopkit, name)
        if name == "loops":
            assert exported is loops_module
        elif name == "components":
            assert exported is components_module
        elif name in loops_module.__all__:
            assert exported is getattr(loops_module, name)
        elif name in components_module.__all__:
            assert exported is getattr(components_module, name)
        elif name == "Component":
            assert exported is ComponentModule
        elif name == "LOOP":
            assert exported is LOOPModule
        elif name == "Dimension":
            from loopkit.dimension import Dimension

            assert exported is Dimension
        elif name == "NoiseBudget":
            from loopkit.budget import NoiseBudget

            assert exported is NoiseBudget
        elif name == "NoiseSource":
            from loopkit.budget import NoiseSource

            assert exported is NoiseSource
        else:
            raise AssertionError(f"unexpected public export {name!r}")


def test_star_import_includes_loops_and_components():
    """from loopkit import * binds the public exports, including the subpackages."""
    namespace = {}
    exec("from loopkit import *", namespace)

    for name in PUBLIC_EXPORTS:
        assert name in namespace
        assert namespace[name] is getattr(loopkit, name)


def test_submodule_imports_and_aliases_still_work():
    """Existing submodule imports and loopkit.pll-style aliases keep working."""
    from loopkit.component import Component
    from loopkit.components import PIControllerComponent
    from loopkit.loop import LOOP
    from loopkit.loops import PLL
    import loopkit.pll as pll_alias
    import loopkit.mokulaserlock as moku_alias
    import loopkit.nprolaserlock as npro_alias

    assert Component is loopkit.Component
    assert LOOP is loopkit.LOOP
    assert PIControllerComponent is loopkit.PIControllerComponent
    assert PLL is loopkit.PLL
    assert pll_alias is loopkit.loops.pll
    assert moku_alias is loopkit.loops.mokulaserlock
    assert npro_alias is loopkit.loops.nprolaserlock
    assert pll_alias.PLL is PLL
    assert moku_alias.MokuLaserLock is loopkit.MokuLaserLock
    assert npro_alias.NPROLaserLock is loopkit.NPROLaserLock


def test_import_loopkit_does_not_load_heavy_modules():
    """import loopkit leaves matplotlib, SciPy, and the loop packages unloaded."""
    code = """
import sys
import loopkit

heavy = [
    name
    for name in (
        "matplotlib",
        "matplotlib.pyplot",
        "scipy",
        "control",
        "loopkit.component",
        "loopkit.components",
        "loopkit.loop",
        "loopkit.loops",
        "loopkit.budget",
        "loopkit.plots",
    )
    if name in sys.modules
]
if heavy:
    raise SystemExit("imported too early: " + ", ".join(heavy))
if not hasattr(loopkit, "Component"):
    raise SystemExit("Component is not exported")
if not hasattr(loopkit, "LOOP"):
    raise SystemExit("LOOP is not exported")
if not hasattr(loopkit, "NoiseBudget"):
    raise SystemExit("NoiseBudget is not exported")
if not hasattr(loopkit, "NoiseSource"):
    raise SystemExit("NoiseSource is not exported")
if not hasattr(loopkit, "loops"):
    raise SystemExit("loops is not exported")
if not hasattr(loopkit, "components"):
    raise SystemExit("components is not exported")
"""
    subprocess.run([sys.executable, "-c", code], check=True)
