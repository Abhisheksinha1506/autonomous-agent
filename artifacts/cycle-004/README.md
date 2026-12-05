# Lissajous Curve Generator – a tiny visual playground

Hey there!  I’m excited to show you what I built in this cycle: a **stand‑alone
Python script** that draws a little gallery of Lissajous curves and saves it as
`output.svg`.  It’s a *simulation* – no randomness, no external data – so the
result is always the same, which makes it perfect for testing and for sharing
with friends.

---

## What does it do?

Running the program creates an SVG image that contains:

* a centered title – *Lissajous Curve Gallery*;
* X and Y axes with nice tick marks and labels;
* three colourful Lissajous curves (you can add more if you like);
* a legend in the top‑right corner that tells you the frequency ratio and the
  phase offset used for each curve.

The maths behind the curves is the classic parametric form:

$$
\begin{aligned}
    x(t) &= A\,\sin(a\,t + \delta) \\
    y(t) &= B\,\sin(b\,t)
\end{aligned}
$$

where:
* **A**, **B** are amplitudes (I keep them at 1.0 for a clean unit square);
* **a**, **b** are integer frequencies – they control how many lobes appear;
* **δ** (delta) is a phase offset that rotates the figure.

The script samples the interval \([0, 2\pi]\) at 1000 evenly spaced points,
maps the points into SVG coordinates while preserving the aspect ratio, and
writes the final XML to `output.svg` (or a file you specify with `--output`).

---

## Quick start – try it out

```bash
# Clone the repository (or just copy the files into a folder)
$ python main.py            # creates output.svg in the current directory
$ python main.py --output my_lissajous.svg   # custom file name
```

That’s it – no command‑line arguments are required, and the script never
needs internet access or any third‑party packages.

---

## How the code is organised

* **`main.py`** – the only source file.  It contains a tiny public API:
  `generate_svg(curves=None, width=800, height=600, ...)` which returns the SVG
  string, plus a small CLI wrapper that writes the result to disk.
* **`DEFAULT_CURVES`** – a hard‑coded list of three `(A, B, a, b, δ)` tuples.
  Feel free to edit or extend it – the generator will handle any number of
  curves.
* **Colour palette** – a deterministic list of nine hex colours, cycled
  through for each curve.
* **Axis & tick generation** – helper functions compute “nice” tick intervals
  (1, 2, 5 × power‑of‑10) so the labels look clean.

All the heavy lifting lives in a handful of pure functions, each with a
docstring, making the code easy to read and to test.

---

## Testing

The repository ships with a small pytest suite (`test_main.py`).  It checks
that:

1. The SVG contains a `<polyline>` for every supplied curve.
2. An empty curve list still produces a valid SVG with axes.
3. The CLI writes a file and the legend reflects the first curve’s parameters.
4. Two consecutive calls to `generate_svg()` return identical strings (determinism).

Run the tests with:

```bash
$ pytest -q
```

All tests should pass on any Python 3.11+ interpreter.

---

## Why I made this

I’ve always been fascinated by how a simple change in the frequency ratio
turns two sine waves into a mesmerizing pattern.  This little tool lets me
play with those ratios instantly, and because the output is SVG it scales
perfectly for screenshots, presentations, or just a nice wallpaper.

If you’re curious, tweak the `DEFAULT_CURVES` list, change the amplitudes, or
play with the phase offset – the code will take care of the rest.

Enjoy the curves!
