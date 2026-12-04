# Projectile Trajectory Simulator with Drag Variation

## Overview

This repository contains a **stand‑alone** Python script that simulates the 2‑D motion of a projectile under **quadratic air‑drag** for four different drag coefficients.  When executed, it produces an SVG file named `output.svg` that visualises the four trajectories on a common set of axes, complete with a title, tick marks, and a legend.

The implementation uses **only the Python standard library** (Python 3.11+).  No external dependencies, network access, or random numbers are involved – the simulation is fully deterministic.

---

## How to run

```bash
python main.py
```

Running the command creates (or overwrites) `output.svg` in the same directory.  The script prints a short confirmation line, e.g.:

```
SVG written to /path/to/output.svg
```

---

## Core concepts

### Physics model

The projectile is launched from the origin with:

- initial speed `V₀ = 50 m s⁻¹`
- launch angle `θ = 45°`
- mass `m = 1 kg`

The motion obeys the following differential equations (Euler integration, time step `Δt = 0.01 s`):

$$
\begin{aligned}
\frac{dv_x}{dt} &= -\frac{c}{m}\,v\,v_x,\\[4pt]
\frac{dv_y}{dt} &= -g - \frac{c}{m}\,v\,v_y,\\[4pt]
\frac{dx}{dt} &= v_x,\\[4pt]
\frac{dy}{dt} &= v_y,
\end{aligned}
$$

where:
- `v = \sqrt{v_x^2 + v_y^2}` is the instantaneous speed,
- `c` is the quadratic drag coefficient (kg m⁻¹),
- `g = 9.81 m s⁻²` is the gravitational acceleration.

The simulation stops when the vertical coordinate becomes non‑positive (`y ≤ 0`).

### SVG generation

The SVG canvas is **800 px × 600 px** with a **50 px margin** on each side.  Physical coordinates are linearly mapped to the drawable area, preserving aspect ratio.  The following helper functions are deliberately kept pure and are unit‑tested:

- `make_line(x1, y1, x2, y2, **attrs)` → `<line … />`
- `make_polyline(points, **attrs)` → `<polyline … />`
- `make_text(x, y, text, **attrs)` → `<text …>…</text>`

Axes are drawn with tick marks every **10 m** (scaled to fit the data).  A legend in the top‑right corner links each colour to its drag coefficient.

---

## Files

| File | Purpose |
|------|---------|
| `main.py` | Simulation engine, SVG creation, CLI entry point |
| `test_main.py` | `pytest` suite covering SVG helpers, physics sanity, and output validation |
| `meta.json` | Metadata required by the evaluation harness |
| `README.md` | This documentation |

---

## Example output

Below is a preview of the generated SVG (the actual file is written to `output.svg`).

![output](./output.svg)

---

## Testing

The test suite can be run with:

```bash
pytest -q
```

The tests verify:
1. Correct attribute rendering of the SVG helper functions.
2. Physical sanity – the range with **zero drag** matches the analytical formula within 1 %.
3. The final SVG contains exactly four `<polyline>` elements and legend entries for each drag coefficient.

All tests are deterministic and complete in well under a second.

---

## Design notes

- **Determinism** – No randomness; the same parameters always yield the same SVG.
- **Standard library only** – All functionality (math, file I/O, string handling) comes from the built‑in modules.
- **Modular helpers** – SVG element creators are pure functions, making them easy to test and reuse.
- **Error handling** – The `main` guard catches unexpected exceptions, prints a helpful message, and exits with a non‑zero status code.

Feel free to modify the constants at the top of `main.py` (e.g., launch speed, angle, or additional drag coefficients) – the rest of the pipeline adapts automatically.
