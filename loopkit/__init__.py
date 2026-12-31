"""loopkit: control loop modeling and analysis."""

from __future__ import annotations

__version__ = "2.0.0"

import importlib
import importlib.abc
import importlib.machinery
import sys
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import loopkit.components as components
    import loopkit.loops as loops
    from loopkit.component import Component as Component
    from loopkit.components import (
        ActuatorComponent as ActuatorComponent,
        ButterworthLPFComponent as ButterworthLPFComponent,
        DoubleIntegratorComponent as DoubleIntegratorComponent,
        DownsampleComponent as DownsampleComponent,
        DSPDelayComponent as DSPDelayComponent,
        IIRFilterComponent as IIRFilterComponent,
        SOSQuantization as SOSQuantization,
        SOSResponseError as SOSResponseError,
        ImplicitAccumulatorComponent as ImplicitAccumulatorComponent,
        LeadLagComponent as LeadLagComponent,
        LPFComponent as LPFComponent,
        LUTComponent as LUTComponent,
        MokuPIDController as MokuPIDController,
        MokuPIDSymbolicController as MokuPIDSymbolicController,
        MultiplierComponent as MultiplierComponent,
        OpAmp_dict as OpAmp_dict,
        PAComponent as PAComponent,
        PDComponent as PDComponent,
        PIControllerComponent as PIControllerComponent,
        PIIControllerComponent as PIIControllerComponent,
        RateTransitionComponent as RateTransitionComponent,
        RightBitShiftComponent as RightBitShiftComponent,
        TwoStageLPFComponent as TwoStageLPFComponent,
        FRDComponent as FRDComponent,
        iir_from_sos as iir_from_sos,
        quantize_sos as quantize_sos,
        sos_quantization_error as sos_quantization_error,
        set_opamp_parameters as set_opamp_parameters,
    )
    from loopkit.budget import NoiseBudget as NoiseBudget
    from loopkit.budget import NoiseSource as NoiseSource
    from loopkit.dimension import Dimension as Dimension
    from loopkit.loop import LOOP as LOOP
    from loopkit.loops import (
        LaserLock as LaserLock,
        LaserLockPZT as LaserLockPZT,
        LaserLockTemp as LaserLockTemp,
        MokuLaserLock as MokuLaserLock,
        MultiRateLaserLock as MultiRateLaserLock,
        NPROLaserLock as NPROLaserLock,
        PLL as PLL,
    )

# Public objects, loaded on first access so `import loopkit` stays light.
_OBJECT_EXPORTS: dict[str, tuple[str, str]] = {
    "Component": ("loopkit.component", "Component"),
    "LOOP": ("loopkit.loop", "LOOP"),
    "Dimension": ("loopkit.dimension", "Dimension"),
    "NoiseBudget": ("loopkit.budget", "NoiseBudget"),
    "NoiseSource": ("loopkit.budget", "NoiseSource"),
    "PLL": ("loopkit.loops", "PLL"),
    "LaserLock": ("loopkit.loops", "LaserLock"),
    "MultiRateLaserLock": ("loopkit.loops", "MultiRateLaserLock"),
    "MokuLaserLock": ("loopkit.loops", "MokuLaserLock"),
    "NPROLaserLock": ("loopkit.loops", "NPROLaserLock"),
    "LaserLockPZT": ("loopkit.loops", "LaserLockPZT"),
    "LaserLockTemp": ("loopkit.loops", "LaserLockTemp"),
    "set_opamp_parameters": ("loopkit.components", "set_opamp_parameters"),
    "OpAmp_dict": ("loopkit.components", "OpAmp_dict"),
    "PDComponent": ("loopkit.components", "PDComponent"),
    "MultiplierComponent": ("loopkit.components", "MultiplierComponent"),
    "RightBitShiftComponent": ("loopkit.components", "RightBitShiftComponent"),
    "LPFComponent": ("loopkit.components", "LPFComponent"),
    "ButterworthLPFComponent": ("loopkit.components", "ButterworthLPFComponent"),
    "TwoStageLPFComponent": ("loopkit.components", "TwoStageLPFComponent"),
    "IIRFilterComponent": ("loopkit.components", "IIRFilterComponent"),
    "SOSQuantization": ("loopkit.components", "SOSQuantization"),
    "SOSResponseError": ("loopkit.components", "SOSResponseError"),
    "iir_from_sos": ("loopkit.components", "iir_from_sos"),
    "quantize_sos": ("loopkit.components", "quantize_sos"),
    "sos_quantization_error": ("loopkit.components", "sos_quantization_error"),
    "PIControllerComponent": ("loopkit.components", "PIControllerComponent"),
    "DoubleIntegratorComponent": ("loopkit.components", "DoubleIntegratorComponent"),
    "PIIControllerComponent": ("loopkit.components", "PIIControllerComponent"),
    "MokuPIDSymbolicController": ("loopkit.components", "MokuPIDSymbolicController"),
    "MokuPIDController": ("loopkit.components", "MokuPIDController"),
    "DSPDelayComponent": ("loopkit.components", "DSPDelayComponent"),
    "DownsampleComponent": ("loopkit.components", "DownsampleComponent"),
    "RateTransitionComponent": ("loopkit.components", "RateTransitionComponent"),
    "PAComponent": ("loopkit.components", "PAComponent"),
    "LUTComponent": ("loopkit.components", "LUTComponent"),
    "ActuatorComponent": ("loopkit.components", "ActuatorComponent"),
    "ImplicitAccumulatorComponent": (
        "loopkit.components",
        "ImplicitAccumulatorComponent",
    ),
    "LeadLagComponent": ("loopkit.components", "LeadLagComponent"),
    "FRDComponent": ("loopkit.components", "FRDComponent"),
}

_MODULE_EXPORTS: dict[str, str] = {
    "loops": "loopkit.loops",
    "components": "loopkit.components",
}

# Old module paths. Resolved on import so the aliases stay the real modules.
_MODULE_ALIASES: dict[str, str] = {
    "loopkit.pll": "loopkit.loops.pll",
    "loopkit.mokulaserlock": "loopkit.loops.mokulaserlock",
    "loopkit.nprolaserlock": "loopkit.loops.nprolaserlock",
}

__all__ = [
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


class _AliasLoader(importlib.abc.Loader):
    """Load an old module path as the current loops submodule."""

    def __init__(self, real_name: str) -> None:
        self.real_name = real_name

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> Any:
        module = importlib.import_module(self.real_name)
        sys.modules[spec.name] = module
        return module

    def exec_module(self, module: Any) -> None:
        return None


class _AliasFinder(importlib.abc.MetaPathFinder):
    """Resolve loopkit.pll and the other 1.0 module aliases."""

    def find_spec(
        self,
        fullname: str,
        path: Any,
        target: Any = None,
    ) -> importlib.machinery.ModuleSpec | None:
        real_name = _MODULE_ALIASES.get(fullname)
        if real_name is None:
            return None
        return importlib.machinery.ModuleSpec(fullname, _AliasLoader(real_name))


def _install_alias_finder() -> None:
    if not any(isinstance(finder, _AliasFinder) for finder in sys.meta_path):
        sys.meta_path.insert(0, _AliasFinder())


_install_alias_finder()


def __getattr__(name: str) -> Any:
    module_name = _MODULE_EXPORTS.get(name)
    if module_name is not None:
        value = importlib.import_module(module_name)
        globals()[name] = value
        return value

    target = _OBJECT_EXPORTS.get(name)
    if target is not None:
        module = importlib.import_module(target[0])
        value = getattr(module, target[1])
        globals()[name] = value
        return value

    # Keep `from loopkit import dimension` and the other submodule imports working.
    if name.isidentifier() and not name.startswith("_"):
        qualified = f"{__name__}.{name}"
        try:
            value = importlib.import_module(qualified)
        except ModuleNotFoundError as exc:
            if exc.name != qualified:
                raise
        else:
            globals()[name] = value
            return value

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted({*globals(), *__all__})
