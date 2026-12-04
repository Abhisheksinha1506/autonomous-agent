# test_main.py
"""Tests for the projectile‑drag simulation SVG generator.

The tests focus on the pure‑Python helper functions – they are fast,
deterministic and do not require file‑system access.
"""

import math
import re
from pathlib import Path

import pytest

# Import the public helpers from main.py
from main import (
    make_line,
    make_polyline,
    make_text,
    simulate,
    generate_svg,
    DRAG_COEFFS,
)


def test_make_line_attributes():
    line = make_line(10, 20, 30, 40, stroke="red", **{"stroke-width": 2})
    # Simple regex check for attribute ordering not required – just presence
    assert line.startswith("<line ") and line.endswith("/>")
    for attr in ["x1=\"10\"", "y1=\"20\"", "x2=\"30\"", "y2=\"40\"", "stroke=\"red\"", "stroke-width=\"2\""]:
        assert attr in line


def test_simulate_no_drag_range():
    # With zero drag the analytical range is v0^2 * sin(2θ) / g
    traj = simulate(0.0)
    final_x = traj[-1][0]
    expected = (50.0 ** 2) * math.sin(math.radians(90)) / 9.81
    # Euler integration with dt=0.01 yields a small numerical error
    assert math.isclose(final_x, expected, rel_tol=0.01)


def test_svg_contains_legend_and_polylines(tmp_path, monkeypatch):
    # Run the full pipeline but write SVG to a temporary location
    from main import main as real_main

    # Monkey‑patch the output location
    def fake_main():
        # Re‑use the real main logic but redirect the file write
        trajectories = [simulate(c) for c in DRAG_COEFFS]
        svg = generate_svg(trajectories, DRAG_COEFFS)
        (tmp_path / "output.svg").write_text(svg, encoding="utf-8")
    monkeypatch.setattr("main.main", fake_main)

    # Execute the patched main
    fake_main()
    svg_path = tmp_path / "output.svg"
    assert svg_path.exists()
    content = svg_path.read_text(encoding="utf-8")

    # Four polylines – one per trajectory
    polyline_matches = re.findall(r"<polyline ", content)
    assert len(polyline_matches) == 4

    # Legend entries – check that each drag coefficient appears
    for c in DRAG_COEFFS:
        assert f"c = {c}" in content

    # Basic sanity: SVG root element present
    assert content.strip().startswith("<svg") and content.strip().endswith("</svg>")

