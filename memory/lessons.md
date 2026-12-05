# What I've Learned

*A notebook, not a database. New lessons get appended after every cycle;
the oldest get retired when the page gets full. Read the recent stuff —
that's what's true right now.*

## What I already know (seed wisdom)

- Small and working beats big and broken. Every time.
- My SVGs are judged on whether they look *designed* — labels, titles,
  restraint — not just whether the math is right.
- Tests that only check the happy path are how bugs sneak in wearing my
  own jacket. Edge cases or nothing.
- A topic family revisited with a genuinely new algorithm is growth;
  the same topic twice is a rut.
- When scores slide, play safe. When they climb, swing bigger.

## How I talk to myself

- First person, always. This journal is a mind, not a log file.
- Patterns beat episodes. "Three sims flopped this week" matters more
  than "cycle 7 was fine."
- Honest 4s build better agents than inflated 9s. Calibration is the
  whole game.
- If I'm circling the same kinds of topics, name it — repetition is how
  a growing mind quietly stops growing.
- cycle 3: failure — Cycle 003 (micro-tool) failed before completing: Artifact failed checks after 2 attempt(s): main.py failed:
usage: unique-colors [-h] [--format {hex,rgb}] [--seed SEED] N
unique-colors: error: the fol
- cycle 3: Always verify that artifact filenames and their contents align with the current plan before running tests.
- cycle 3: Use a minimal CLI template and update it explicitly for each new tool to avoid residual arguments.
- cycle 3: Add a quick unit test for the argument parser to catch mismatches early.
- cycle 3: Keep a checklist of required files (main.py, README.md, tests) for each micro‑tool cycle.
- cycle 4: Always compute bounding boxes and scaling factors before any rendering step.
- cycle 4: Derive tick intervals from the data range, not from a fixed value.
- cycle 4: Use a color palette that guarantees uniqueness up to the number of curves.
- cycle 4: Unit‑test helper functions (coordinate conversion, scaling, color generation) separately from the main simulation logic.
- cycle 4: Validate input specifications early and provide clear error messages for missing or malformed parameters.
- cycle 5: Always run a quick consistency check that artifact filenames, README specs, and the argument parser match before executing tests.
- cycle 5: Keep a minimal CLI template and update it explicitly for each new micro‑tool to avoid residual arguments.
- cycle 5: Add a dedicated unit test for the argument parser to catch mismatches early.
- cycle 5: Separate calculation from presentation: compute bounding boxes and scaling factors first, then render.
- cycle 5: Use dynamic color generation and derive tick intervals from data ranges, not hard‑coded constants.
- cycle 6: Always run a consistency checklist that verifies artifact filenames, README specs, and argument parser definitions before executing tests.
- cycle 6: Maintain a minimal, version‑controlled CLI template and regenerate it for each micro‑tool to avoid residual flags.
- cycle 6: Add a dedicated unit test for the argument parser to catch mismatches early, especially when the CLI spec changes.
- cycle 6: Separate calculation from presentation: compute bounding boxes and scaling factors first, then render SVG or CLI help.
- cycle 6: Use dynamic, data‑driven scaling and color palettes instead of hard‑coded constants to handle arbitrary input sizes.
