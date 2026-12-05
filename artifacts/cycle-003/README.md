# Interval Merger – my tiny CLI for cleaning up ranges

Hey there!  I built **Interval Merger** because I love turning a chaotic list of numbers into a neat, human‑readable set of ranges.  It’s a single‑file, zero‑dependency command‑line tool that you can drop into any Python 3.11+ environment and start using right away.

---

## What it does

- **Reads** intervals from a file *or* from standard input.
- Accepts each line as either a single integer (e.g. `5`) or a hyphenated range (e.g. `3-8`).
- **Merges** overlapping **and adjacent** intervals so you get the smallest possible set of non‑overlapping ranges.
- **Prints** the result either as compact ``start‑end`` strings (default) **or** as a plain list of every integer covered.

## Quick demo

```bash
$ cat example.txt
5-7
1-3
2-6
10
9-12

$ python main.py example.txt
1-7
9-12
```

If you prefer every integer on its own line:

```bash
$ python main.py --format list example.txt
1
2
3
4
5
6
7
9
10
11
12
```

You can also pipe data straight in:

```bash
$ echo -e "3-5\n6-8\n10\n11" | python main.py --format list
3
4
5
6
7
8
10
11
```

## How it works (in plain English)

1. **Parsing** – each non‑blank line is stripped of whitespace.  If it contains a hyphen we split on the first ``-`` and convert both sides to integers; otherwise we treat the whole line as a single integer.  Bad lines raise a clear error.
2. **Sorting** – the list of ``(start, end)`` tuples is sorted by ``start`` (and ``end`` as a tie‑breaker) to make merging deterministic.
3. **Merging** – we walk the sorted list, extending the current interval whenever the next one starts **≤ current_end + 1**.  This rule folds both overlapping (e.g. ``2‑6`` and ``4‑9``) *and* adjacent intervals (e.g. ``5‑7`` and ``8‑10``) together.
4. **Formatting** –
   - *range* mode prints ``start‑end`` for multi‑value intervals and just ``start`` when they’re a single number.
   - *list* mode expands every merged interval into its constituent integers, one per line.

All of that lives in a few small, well‑named functions, each with a docstring, so the code is easy to read and test.

---

## Installation & usage

1. **Copy** the `main.py` file into a directory of your choice.
2. Run it with Python 3.11 or newer:
   ```bash
   python main.py [--format {list,range}] [FILE]
   ```
   *If `FILE` is omitted, the tool reads from standard input.*
3. Use ``--help`` for the full option list.

---

## Testing

I wrote a small pytest suite (`test_main.py`).  It checks:
- normal merging with overlapping intervals,
- adjacency handling in list mode,
- proper error handling for malformed input.

Run the tests with:
```bash
pytest -q
```
All tests should pass.

---

## Why I made this

I keep a personal collection of tiny utilities that solve a single, well‑defined problem.  Interval merging pops up in log analysis, data cleaning, and even simple game‑state calculations.  By keeping the implementation tiny and dependency‑free, I can drop it into scripts, notebooks, or even a one‑liner on the command line without any ceremony.

Enjoy cleaning up your ranges! 🎉