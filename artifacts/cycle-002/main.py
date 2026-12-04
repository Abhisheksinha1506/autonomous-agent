# main.py
"""Projectile trajectory simulation with quadratic drag.

Running this module creates an SVG file ``output.svg`` visualising four
trajectories with drag coefficients 0.0, 0.1, 0.5 and 1.0.

The implementation is deliberately deterministic and relies only on the
Python standard library.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List, Tuple, Iterable

# ---------------------------------------------------------------------------
# Configuration constants (all SI units)
# ---------------------------------------------------------------------------
DT = 0.01  # time step, seconds
G = 9.81  # gravity, m/s^2
MASS = 1.0  # projectile mass, kg
V0 = 50.0  # launch speed, m/s
ANGLE_DEG = 45.0  # launch angle, degrees
DRAG_COEFFS = [0.0, 0.1, 0.5, 1.0]

# SVG layout constants
SVG_WIDTH = 800
SVG_HEIGHT = 600
MARGIN = 50
AXIS_TICK_SPACING_M = 10  # metres between tick marks

# Colours for the four trajectories (distinct, colour‑blind friendly)
COLOURS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728"]

# ---------------------------------------------------------------------------
# Helper functions for SVG generation – unit‑testable
# ---------------------------------------------------------------------------

def _attr_str(attrs: dict) -> str:
    """Convert a dictionary of attributes to a string for an SVG tag.

    Example
    -------
    >>> _attr_str({"stroke": "red", "stroke-width": 2})
    'stroke="red" stroke-width="2"'
    """
    return " ".join(f"{k}=\"{v}\"" for k, v in attrs.items())


def make_line(x1: float, y1: float, x2: float, y2: float, **attrs) -> str:
    """Return an SVG ``<line>`` element.

    Parameters
    ----------
    x1, y1, x2, y2:
        End‑point coordinates in the SVG coordinate system.
    **attrs:
        Additional SVG attributes such as ``stroke`` or ``stroke-width``.
    """
    attrs_str = _attr_str({"x1": x1, "y1": y1, "x2": x2, "y2": y2, **attrs})
    return f"<line {attrs_str} />"


def make_polyline(points: Iterable[Tuple[float, float]], **attrs) -> str:
    """Return an SVG ``<polyline>`` element.

    ``points`` is an iterable of ``(x, y)`` tuples in SVG coordinates.
    """
    points_str = " ".join(f"{x},{y}" for x, y in points)
    attrs_str = _attr_str(attrs)
    return f"<polyline points=\"{points_str}\" {attrs_str} />"


def make_text(x: float, y: float, text: str, **attrs) -> str:
    """Return an SVG ``<text>`` element positioned at ``(x, y)``.
    """
    attrs_str = _attr_str({"x": x, "y": y, **attrs})
    return f"<text {attrs_str}>{text}</text>"

# ---------------------------------------------------------------------------
# Physics – Euler integration with quadratic drag
# ---------------------------------------------------------------------------

def simulate(c: float) -> List[Tuple[float, float]]:
    """Simulate a single projectile trajectory.

    Parameters
    ----------
    c:
        Quadratic drag coefficient (kg/m).

    Returns
    -------
    List of ``(x, y)`` positions in metres, starting at the origin and
    ending when the projectile hits the ground (``y <= 0``).
    """
    theta = math.radians(ANGLE_DEG)
    vx = V0 * math.cos(theta)
    vy = V0 * math.sin(theta)
    x, y = 0.0, 0.0
    trajectory: List[Tuple[float, float]] = [(x, y)]

    while y >= 0.0:
        speed = math.hypot(vx, vy)
        # Quadratic drag force magnitude: c * speed^2
        drag_factor = (c / MASS) * speed
        # Components of drag acceleration (opposite to velocity direction)
        ax_drag = -drag_factor * vx
        ay_drag = -drag_factor * vy
        # Total accelerations
        ax = ax_drag
        ay = -G + ay_drag
        # Euler update
        vx += ax * DT
        vy += ay * DT
        x += vx * DT
        y += vy * DT
        trajectory.append((x, y))
        # Guard against infinite loops in pathological cases
        if len(trajectory) > 100_000:
            raise RuntimeError("Simulation did not terminate after many steps")
    return trajectory

# ---------------------------------------------------------------------------
# SVG geometry utilities
# ---------------------------------------------------------------------------

def _compute_bounds(trajectories: List[List[Tuple[float, float]]]) -> Tuple[float, float]:
    """Return the maximal ``x`` and ``y`` values across all trajectories.
    """
    max_x = max(point[0] for traj in trajectories for point in traj)
    max_y = max(point[1] for traj in trajectories for point in traj)
    # Add a small margin so the curves do not touch the axes directly
    return max_x * 1.05, max_y * 1.05


def _scale_point(
    x: float,
    y: float,
    max_x: float,
    max_y: float,
    width: int = SVG_WIDTH,
    height: int = SVG_HEIGHT,
    margin: int = MARGIN,
) -> Tuple[float, float]:
    """Scale a physical point ``(x, y)`` to SVG pixel coordinates.

    The SVG origin (0,0) is the top‑left corner.  The function maps the
    physical origin to the bottom‑left corner of the drawable area.
    """
    drawable_w = width - 2 * margin
    drawable_h = height - 2 * margin
    sx = margin + (x / max_x) * drawable_w
    # SVG y grows downwards – invert the physical y coordinate
    sy = height - margin - (y / max_y) * drawable_h
    return sx, sy

# ---------------------------------------------------------------------------
# SVG assembly
# ---------------------------------------------------------------------------

def generate_svg(trajectories: List[List[Tuple[float, float]]], coeffs: List[float]) -> str:
    """Create the full SVG document as a string.
    """
    max_x, max_y = _compute_bounds(trajectories)

    # Header
    parts: List[str] = [
        f"<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"{SVG_WIDTH}\" height=\"{SVG_HEIGHT}\" viewBox=\"0 0 {SVG_WIDTH} {SVG_HEIGHT}\">",
        "<style> .axis {stroke:#000;stroke-width:2} .grid {stroke:#ccc;stroke-width:1} .legend {font-family:Arial,sans-serif;font-size:12px} </style>",
    ]

    # Title
    title = "Projectile trajectories for varying drag coefficients"
    parts.append(
        make_text(
            SVG_WIDTH / 2,
            MARGIN / 2,
            title,
            **{"text-anchor": "middle", "font-size": 20, "font-family": "Arial"},
        )
    )

    # Axes
    # X axis
    parts.append(
        make_line(
            MARGIN,
            SVG_HEIGHT - MARGIN,
            SVG_WIDTH - MARGIN,
            SVG_HEIGHT - MARGIN,
            **{"class": "axis"},
        )
    )
    # Y axis
    parts.append(
        make_line(
            MARGIN,
            SVG_HEIGHT - MARGIN,
            MARGIN,
            MARGIN,
            **{"class": "axis"},
        )
    )

    # Tick marks and numeric labels (every 10 m)
    num_xticks = int(math.ceil(max_x / AXIS_TICK_SPACING_M))
    num_yticks = int(math.ceil(max_y / AXIS_TICK_SPACING_M))
    for i in range(num_xticks + 1):
        phys_x = i * AXIS_TICK_SPACING_M
        sx, sy = _scale_point(phys_x, 0, max_x, max_y)
        # tick
        parts.append(make_line(sx, SVG_HEIGHT - MARGIN, sx, SVG_HEIGHT - MARGIN + 5, **{"stroke": "#000"}))
        # label
        parts.append(
            make_text(
                sx,
                SVG_HEIGHT - MARGIN + 20,
                f"{phys_x:.0f}",
                **{"text-anchor": "middle", "font-size": 10},
            )
        )
    for i in range(num_yticks + 1):
        phys_y = i * AXIS_TICK_SPACING_M
        sx, sy = _scale_point(0, phys_y, max_x, max_y)
        # tick
        parts.append(make_line(MARGIN - 5, sy, MARGIN, sy, **{"stroke": "#000"}))
        # label
        parts.append(
            make_text(
                MARGIN - 10,
                sy + 3,
                f"{phys_y:.0f}",
                **{"text-anchor": "end", "font-size": 10},
            )
        )

    # Plot each trajectory
    for traj, c, colour in zip(trajectories, coeffs, COLOURS):
        scaled = [_scale_point(x, y, max_x, max_y) for x, y in traj]
        parts.append(
            make_polyline(
                scaled,
                **{"stroke": colour, "stroke-width": 2, "fill": "none"},
            )
        )

    # Legend – placed in the top‑right margin area
    legend_x = SVG_WIDTH - MARGIN + 10
    legend_y = MARGIN
    for idx, (c, colour) in enumerate(zip(coeffs, COLOURS)):
        y_offset = legend_y + idx * 20
        # short line sample
        parts.append(
            make_line(
                legend_x,
                y_offset,
                legend_x + 30,
                y_offset,
                **{"stroke": colour, "stroke-width": 2},
            )
        )
        parts.append(
            make_text(
                legend_x + 35,
                y_offset + 4,
                f"c = {c}",
                **{"font-size": 12, "dominant-baseline": "middle"},
            )
        )

    # Close SVG
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    """Run the simulation and write ``output.svg``.
    """
    trajectories = [simulate(c) for c in DRAG_COEFFS]
    svg_content = generate_svg(trajectories, DRAG_COEFFS)
    out_path = Path(__file__).with_name("output.svg")
    out_path.write_text(svg_content, encoding="utf-8")
    print(f"SVG written to {out_path}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
