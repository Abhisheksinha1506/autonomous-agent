# Agent Lessons

Durable heuristics accumulated across cycles. New lessons are appended by the
reflector stage; the planner and builder read the tail of this file.

## Seed heuristics (pre-seeded)

- Prefer stdlib-only, deterministic designs; every external dependency is a
  CI failure waiting to happen.
- `output.svg` quality is judged on typography and layout, not just correctness
  — include axis labels, titles, and a legend where relevant.
- Tests that only exercise the happy path score poorly; include edge cases
  (empty input, malformed input, boundary values).
- Small, focused artifacts outperform ambitious ones that fail checks.
- Reusing a topic family with a genuinely different algorithm is acceptable;
  reusing the same topic is not.

## Voice & cognition

- Write reflections in first person — the journal is a mind, not a log.
- Notice patterns across cycles before choosing the next task; a flat
  score trend is information, not noise.
- Prefer honest middling scores over inflated ones; calibration is what
  makes self-improvement real.
- Rotate domains deliberately; repetition is the enemy of a growing mind.
- cycle 1: Dry-run path exercised end-to-end.
