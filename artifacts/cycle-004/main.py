#!/usr/bin/env python3
"""Lissajous Curve Generator

This script generates a deterministic SVG image named ``output.svg`` (or a
user‑specified file) that showcases a small gallery of Lissajous curves.
It runs with no required arguments – simply ``python main.py`` – and
produces the same picture every time.

The implementation is deliberately kept small and readable:
* a tiny data structure describes the curves,
* a helper computes a nice SVG view box,
* axes with tick marks are drawn,
* each curve is rendered as a coloured ``<polyline>``,
* a legend explains the parameters.

All maths uses the standard library only (``math`` and ``random`` for a
fixed colour palette).  The public entry point ``generate_svg`` is also
importable so the test suite can exercise the core logic without touching
the file system.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import List, Tuple, Dict

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

CurveSpec = Tuple[float, float, int, int, float]
# (A, B, a, b, delta) – amplitudes, integer frequencies and phase offset.

DEFAULT_CURVES: List[CurveSpec] = [
    # A, B, a, b, delta (radians)
    (1.0, 1.0, 3, 2, 0.0),
    (1.0, 1.0, 5, 4, math.pi / 2),
    (1.0, 1.0, 2, 1, math.pi / 4),
]

# A small, deterministic colour palette – the order is fixed.
PALETTE = [
    "#e41a1c",
    "#377eb8",
    "#4daf4a",
    "#984ea3",
    "#ff7f00",
    "#ffff33",
    "#a65628",
    "#f781bf",
    "#999999",
]

# ---------------------------------------------------------------------------
# Core SVG generation logic
# ---------------------------------------------------------------------------

def _sample_curve(spec: CurveSpec, n: int = 1000) -> List[Tuple[float, float]]:
    """Return *n* (x, y) samples for a Lissajous curve.

    Parameters
    ----------
    spec:
        ``(A, B, a, b, delta)`` as defined above.
    n:
        Number of uniformly spaced points in the interval ``[0, 2π]``.
    """
    A, B, a, b, delta = spec
    points: List[Tuple[float, float]] = []
    for i in range(n):
        t = 2 * math.pi * i / (n - 1)
        x = A * math.sin(a * t + delta)
        y = B * math.sin(b * t)
        points.append((x, y))
    return points


def _compute_bounds(all_points: List[List[Tuple[float, float]]]) -> Tuple[float, float, float, float]:
    """Return the global ``(xmin, xmax, ymin, ymax)`` for a collection of point lists."""
    xs = (x for pts in all_points for x, _ in pts)
    ys = (y for pts in all_points for _, y in pts)
    try:
        xmin = min(xs)
        xmax = max(xs)
        ymin = min(ys)
        ymax = max(ys)
    except ValueError:
        # Empty collection – fall back to a unit square centred at the origin.
        return -1.0, 1.0, -1.0, 1.0
    # Guard against zero range (all points identical).
    if xmin == xmax:
        xmin, xmax = xmin - 1, xmax + 1
    if ymin == ymax:
        ymin, ymax = ymin - 1, ymax + 1
    return xmin, xmax, ymin, ymax


def _nice_tick_interval(lo: float, hi: float, target: int = 5) -> float:
    """Return a round tick spacing that yields roughly *target* ticks.

    The algorithm chooses a power‑of‑10 base and then selects 1, 2 or 5 times
    that base, which is a common approach for axis tick generation.
    """
    raw = (hi - lo) / max(target, 1)
    if raw == 0:
        return 1.0
    magnitude = 10 ** math.floor(math.log10(raw))
    for factor in (1, 2, 5, 10):
        step = factor * magnitude
        if (hi - lo) / step <= target * 1.5:
            return step
    return 10 * magnitude


def _format_number(v: float) -> str:
    """Format a tick label – drop trailing ``.0`` when possible."""
    if abs(v) < 1e-9:
        v = 0.0
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return s


def generate_svg(
    curves: List[CurveSpec] | None = None,
    width: int = 800,
    height: int = 600,
    margin_frac: float = 0.1,
    n_samples: int = 1000,
) -> str:
    """Return an SVG document visualising the supplied *curves*.

    The function is deterministic – the same input always yields the same
    SVG string – which makes it easy to test.
    """
    if curves is None:
        curves = DEFAULT_CURVES

    # -------------------------------------------------------------------
    # 1. Sample all curves and compute global bounds.
    # -------------------------------------------------------------------
    curve_points: List[List[Tuple[float, float]]] = [_sample_curve(c, n_samples) for c in curves]
    xmin, xmax, ymin, ymax = _compute_bounds(curve_points)

    # -------------------------------------------------------------------
    # 2. Determine scaling that respects the requested margin.
    # -------------------------------------------------------------------
    margin_px_x = width * margin_frac
    margin_px_y = height * margin_frac
    usable_w = width - 2 * margin_px_x
    usable_h = height - 2 * margin_px_y
    scale_x = usable_w / (xmax - xmin)
    scale_y = usable_h / (ymax - ymin)
    scale = min(scale_x, scale_y)
    # Center the drawing if one dimension leaves extra space.
    offset_x = margin_px_x + (usable_w - scale * (xmax - xmin)) / 2 - xmin * scale
    offset_y = margin_px_y + (usable_h - scale * (ymax - ymin)) / 2 - ymin * scale

    def map_pt(x: float, y: float) -> Tuple[float, float]:
        """Map a data point to SVG pixel coordinates (origin top‑left)."""
        px = x * scale + offset_x
        py = height - (y * scale + offset_y)  # invert y for SVG
        return px, py

    # -------------------------------------------------------------------
    # 3. Build SVG elements.
    # -------------------------------------------------------------------
    parts: List[str] = []
    parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">')
    # Title
    parts.append(f'<text x="{width/2}" y="30" text-anchor="middle" font-family="sans-serif" font-size="24" fill="black">Lissajous Curve Gallery</text>')

    # Axes
    # X axis
    x0, y0 = map_pt(xmin, 0)
    x1, y1 = map_pt(xmax, 0)
    parts.append(f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" stroke="black" stroke-width="1"/>')
    # Y axis
    x0y, y0y = map_pt(0, ymin)
    x1y, y1y = map_pt(0, ymax)
    parts.append(f'<line x1="{x0y:.2f}" y1="{y0y:.2f}" x2="{x1y:.2f}" y2="{y1y:.2f}" stroke="black" stroke-width="1"/>')

    # Tick marks and labels – X axis
    x_step = _nice_tick_interval(xmin, xmax)
    x_tick = math.ceil(xmin / x_step) * x_step
    while x_tick <= xmax:
        if abs(x_tick) < 1e-9:
            x_tick = 0.0  # avoid -0
        px, py = map_pt(x_tick, 0)
        parts.append(f'<line x1="{px:.2f}" y1="{py-5:.2f}" x2="{px:.2f}" y2="{py+5:.2f}" stroke="black"/>')
        parts.append(f'<text x="{px:.2f}" y="{py+20:.2f}" text-anchor="middle" font-family="sans-serif" font-size="10" fill="black">{_format_number(x_tick)}</text>')
        x_tick += x_step

    # Tick marks – Y axis
    y_step = _nice_tick_interval(ymin, ymax)
    y_tick = math.ceil(ymin / y_step) * y_step
    while y_tick <= ymax:
        if abs(y_tick) < 1e-9:
            y_tick = 0.0
        px, py = map_pt(0, y_tick)
        parts.append(f'<line x1="{px-5:.2f}" y1="{py:.2f}" x2="{px+5:.2f}" y2="{py:.2f}" stroke="black"/>')
        parts.append(f'<text x="{px-10:.2f}" y="{py+3:.2f}" text-anchor="end" font-family="sans-serif" font-size="10" fill="black">{_format_number(y_tick)}</text>')
        y_tick += y_step

    # -------------------------------------------------------------------
    # 4. Draw each curve.
    # -------------------------------------------------------------------
    for idx, (spec, pts) in enumerate(zip(curves, curve_points)):
        colour = PALETTE[idx % len(PALETTE)]
        poly_points = " ".join(f"{map_pt(x, y)[0]:.2f},{map_pt(x, y)[1]:.2f}" for x, y in pts)
        parts.append(f'<polyline points="{poly_points}" fill="none" stroke="{colour}" stroke-width="2"/>')

    # -------------------------------------------------------------------
    # 5. Legend – placed in the top‑right corner.
    # -------------------------------------------------------------------
    legend_x = width - margin_px_x - 150
    legend_y = margin_px_y + 20
    for idx, spec in enumerate(curves):
        colour = PALETTE[idx % len(PALETTE)]
        line_y = legend_y + idx * 20
        parts.append(f'<line x1="{legend_x}" y1="{line_y}" x2="{legend_x+30}" y2="{line_y}" stroke="{colour}" stroke-width="3"/>')
        A, B, a, b, delta = spec
        label = f"a={a}, b={b}, δ={_format_number(delta)}"
        parts.append(f'<text x="{legend_x+35}" y="{line_y+4}" font-family="sans-serif" font-size="10" fill="black">{label}</text>')

    parts.append('</svg>')
    return "\n".join(parts)


def _parse_args(argv: List[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a deterministic SVG of Lissajous curves.")
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("output.svg"),
        help="Path of the SVG file to write (default: output.svg)",
    )
    return parser.parse_args(argv)


def main() -> int:
    args = _parse_args()
    try:
        svg = generate_svg()
        args.output.write_text(svg, encoding="utf-8")
    except Exception as exc:  # pragma: no cover – defensive, should never happen.
        sys.stderr.write(f"Error: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
