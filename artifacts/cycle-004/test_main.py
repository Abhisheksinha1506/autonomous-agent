import os
import pathlib
import subprocess
import sys
from typing import List

import pytest

# Import the public function directly for unit‑style testing.
from main import generate_svg, DEFAULT_CURVES, CurveSpec


def test_generate_svg_contains_curves():
    """A basic sanity check – the SVG must contain a <polyline> for each curve."""
    svg = generate_svg(curves=DEFAULT_CURVES[:2])  # two curves only
    # There should be exactly two <polyline> elements.
    assert svg.count("<polyline") == 2
    # The title must be present.
    assert "Lissajous Curve Gallery" in svg


def test_generate_svg_empty_curves():
    """Edge case – no curves supplied should still produce a valid SVG with axes only."""
    svg = generate_svg(curves=[])
    # No polyline elements.
    assert "<polyline" not in svg
    # Axes lines are still there (two <line> for axes + ticks, but at least two).
    assert svg.count("<line") >= 2
    # The viewBox must be correctly set.
    assert "viewBox=\"0 0 800 600\"" in svg


def test_cli_writes_file(tmp_path: pathlib.Path):
    """Run the module as a script and verify that the SVG file is written.

    The test invokes the interpreter via ``subprocess`` to exercise the
    ``if __name__ == '__main__'`` guard.
    """
    output_file = tmp_path / "my_output.svg"
    # Use the same Python executable that is running the tests.
    result = subprocess.run(
        [sys.executable, "main.py", "--output", str(output_file)],
        cwd=os.getcwd(),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"CLI failed: {result.stderr}"
    assert output_file.is_file(), "SVG file was not created"
    content = output_file.read_text(encoding="utf-8")
    # The generated file should contain the legend entry for the first default curve.
    first_curve = DEFAULT_CURVES[0]
    assert f"a={first_curve[2]}, b={first_curve[3]}, δ=" in content

# Additional deterministic test – ensure that repeated calls give identical output.
def test_generate_svg_is_deterministic():
    first = generate_svg()
    second = generate_svg()
    assert first == second
