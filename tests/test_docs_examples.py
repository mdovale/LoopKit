"""Execute the Python examples published in the documentation."""

import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
PYTHON_BLOCK = re.compile(r"```python\n(.*?)```", re.DOTALL)


def _run_python_blocks(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    blocks = PYTHON_BLOCK.findall(text)
    assert blocks, f"{path} has no python example"
    namespace = {"__name__": "__doc_example__"}
    for block in blocks:
        exec(block, namespace, namespace)


def test_measured_response_example_runs():
    """The measured-response tutorial runs from its published listing."""
    _run_python_blocks(DOCS / "tutorials" / "measured-response.md")


def test_laser_lock_budget_example_runs():
    """The laser-lock noise budget tutorial runs from its published listing."""
    _run_python_blocks(DOCS / "tutorials" / "laser-lock-budget.md")


def test_pll_demo_example_runs():
    """The PLL tutorial runs from its published listing."""
    _run_python_blocks(DOCS / "tutorials" / "pll-demo.md")


def test_laser_lock_example_runs():
    """The laser-lock tutorial runs from its published listing."""
    _run_python_blocks(DOCS / "tutorials" / "laser-lock.md")


def test_rate_transition_example_runs():
    """The rate-transition tutorial runs from its published listing."""
    _run_python_blocks(DOCS / "tutorials" / "rate-transition.md")
