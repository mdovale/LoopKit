"""loopkit: control loop modeling and analysis."""

import sys

from loopkit.component import Component
from loopkit.components import (
    ActuatorComponent,
    ButterworthLPFComponent,
    DoubleIntegratorComponent,
    DownsampleComponent,
    DSPDelayComponent,
    IIRFilterComponent,
    ImplicitAccumulatorComponent,
    LeadLagComponent,
    LPFComponent,
    LUTComponent,
    MokuPIDController,
    MokuPIDSymbolicController,
    MultiplierComponent,
    OpAmp_dict,
    PAComponent,
    PDComponent,
    PIControllerComponent,
    PIIControllerComponent,
    RateTransitionComponent,
    RightBitShiftComponent,
    TwoStageLPFComponent,
    iir_from_sos,
    set_opamp_parameters,
)
from loopkit.dimension import Dimension
from loopkit.loop import LOOP
from loopkit.loops import (
    LaserLock,
    LaserLockPZT,
    LaserLockTemp,
    MokuLaserLock,
    MultiRateLaserLock,
    NPROLaserLock,
    PLL,
)

# Backward compatibility: expose loops submodules at old paths
import loopkit.loops.mokulaserlock
import loopkit.loops.nprolaserlock
import loopkit.loops.pll

sys.modules["loopkit.pll"] = loopkit.loops.pll
sys.modules["loopkit.mokulaserlock"] = loopkit.loops.mokulaserlock
sys.modules["loopkit.nprolaserlock"] = loopkit.loops.nprolaserlock

__all__ = [
    "Component",
    "LOOP",
    "Dimension",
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
    "iir_from_sos",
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
]
