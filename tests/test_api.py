"""Tests for the public loopkit package exports."""

import loopkit
from loopkit.component import Component as ComponentModule
from loopkit.loop import LOOP as LOOPModule


def test_component_and_loop_import_from_package():
    """from loopkit import Component, LOOP works and matches the submodules."""
    from loopkit import Component, LOOP

    assert Component is ComponentModule
    assert LOOP is LOOPModule
    assert loopkit.Component is ComponentModule
    assert loopkit.LOOP is LOOPModule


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
