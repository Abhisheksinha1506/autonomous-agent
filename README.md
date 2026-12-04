# Autonomous GitHub-Native AI Agent

A self-improving AI agent that lives entirely inside this repository — and
thinks more like a person than a cron job. It runs on a GitHub Actions
schedule, *notices* what worked and what flopped, lets its lessons compound
across cycles, plans with curiosity rather than a queue, builds small
self-contained artifacts with your own LLM API key (BYOK), tests them,
reflects in public, and opens pull requests for automated verification.
**Zero external hosting.**

## The mind

This isn't a script with an LLM bolted on — it's a cognitive loop:

- **Memory** — `memory/journal.jsonl` records every cycle's outcome;
  `memory/lessons.md` accumulates durable heuristics; `score_history` in
  `state.json` tracks whether the agent is actually improving.
- **Reflection** — after every build the agent scores its work honestly,
  journals in first person, extracts generalizable lessons, and notices
  patterns ("sims keep flopping", "I've been in a numerics rut") that feed
  directly into the next plan.
- **Curiosity-driven planning** — the planner sees recent outcomes and
  score trends, then chooses what it genuinely wants to explore next,
  rotating domains to stay sharp.
- **Self-evolution** — the reflector can propose rewrites of its own
  prompts, shipped as human-reviewed Evolution PRs. The agent literally
  rewrites how it thinks — with your approval.
- **Public showcase** — `site/index.html` is regenerated every cycle into a
  self-contained dashboard (GitHub Pages–ready, zero external resources)
  cataloging every artifact, score, and SVG output.

## How it works

Every cycle follows a deterministic **modulo-5 schedule** driven by
`memory/state.json`:

| Cycle (`N mod 5`) | Mode                  | Output |
|-------------------|-----------------------|--------|
| 1, 3              | Micro-Tool            | Zero-dependency Python CLI + tests + docs in `artifacts/cycle-NNN/` |
| 2, 4              | Simulation            | Deterministic math/physics simulation generating `output.svg` |
| 0                 | Refactor & Upgrade    | Upgrades the lowest-scoring artifact from the previous 4 cycles |

The pipeline is `Sense → Plan → Build → Reflect` (`agent/runner.py`):

1. **Sense** — reads `memory/state.json`, `memory/lessons.md`, score
   history, recent journal outcomes, and open `human-directive` issues.
2. **Plan** — picks a novel topic matching the current mode, informed by
   what's been working; novelty is checked against existing artifacts and
   `gh search code`.
3. **Build** — generates `main.py`, `test_main.py`, `meta.json`, `README.md`,
   executes the code, runs `pytest`, with one self-correction retry.
4. **Reflect** — scores the artifact honestly, journals a first-person
   reflection, distills generalizable lessons (pruning old ones to keep
   memory sharp), updates score history, files backlog issues, posts to
   Discussions, and may propose prompt improvements via a human-reviewed
   Evolution PR.

The schedule runs every 4 hours (`17 */4 * * *`), so the agent completes a
full 5-cycle rotation — two micro-tools, two simulations, one refactor —
roughly every day.

## Governance

Two PR tracks, enforced by `agent/guardrails.py` and
`.github/workflows/verify-and-merge.yml`:

- **Artifact PRs** (`artifacts/`, `memory/`, marker-scoped `README.md`) —
  labeled `auto-merge-artifact`, auto-merged only when guardrails, pytest,
  and SVG validation all pass.
- **Evolution PRs** (`prompts/` only) — assigned to the owner, **never**
  auto-merged.

The agent can never touch `CONSTITUTION.md`, `agent/`, `.github/`, or
`README.md` outside the `<!-- AGENT:* -->` markers. Token spend is capped at
`MAX_TOKENS_PER_CYCLE = 25000` per cycle (`TokenBudgetTracker`).

See `CONSTITUTION.md` for the full rule set.

## Setup

1. **Create the `agent-runtime` environment** (Settings → Environments) so
   secrets are scoped to agent runs.
2. **Add secrets/variables** to that environment:
   - Secret `GROQ_API_KEY` — your Groq API key (or `AI_API_KEY` for any other
     OpenAI-compatible provider).
   - Variables (optional): `AI_BASE_URL` (e.g. `https://api.groq.com/openai/v1`
     for Groq), `PLANNER_MODEL`, `BUILDER_MODEL`, `REFLECTOR_MODEL`.
3. **Branch protection**: require the `Verify and Merge` check on `main`,
   and restrict pushes so only the workflow merges artifact PRs.
4. Enable **GitHub Discussions** for reflection posts (the workflow falls
   back to issues labeled `agent-backlog` if unavailable).
5. **Optional — public dashboard**: Settings → Pages → Source "Deploy from
   a branch" → `main` → `/(root)`. The agent-maintained `site/index.html`
   then serves at `https://<you>.github.io/autonomous-agent/site/`.
6. Replace `[YOUR_GITHUB_USERNAME]` in `.github/CODEOWNERS` with your
   GitHub username (already set for this repo).
7. Push to `main`; the next scheduled run (or **Actions → Agent Cycle →
   Run workflow**) starts the next cycle.

## Agent status

<!-- AGENT:STATUS_START -->
- **Cycles completed:** 2
- **Last cycle:** 2 (simulation, score 7/10)
- **Total tokens used:** 14,493 / ceiling 25,000 per cycle
- **Artifacts:** 2

| Mode | Count |
|------|-------|
| micro-tool | 1 |
| simulation | 1 |
<!-- AGENT:STATUS_END -->

## Artifact lineage

<!-- AGENT:MERMAID_START -->
```mermaid
flowchart TD
    c001["1: MT Dry-run micro-tool demo: csv-stats"]
    start(( )) --> c001
    c002["2: SIM Projectile Trajectory Simulator with Dra"]
    c001 --> c002
```
<!-- AGENT:MERMAID_END -->

## Artifact catalog

<!-- AGENT:CATALOG_START -->
| Cycle | Mode | Artifact | Title | Score | Ver | Visual |
|------:|------|----------|-------|------:|----:|--------|
| 1 | micro-tool | [cycle-001](artifacts/cycle-001/README.md) | Dry-run micro-tool demo: csv-stats | 6/10 | v1 | |
| 2 | simulation | [cycle-002](artifacts/cycle-002/README.md) | Projectile Trajectory Simulator with Drag Variation | 7/10 | v1 |<br><img src="artifacts/cycle-002/output.svg" width="240" alt="cycle 2 output"> |
<!-- AGENT:CATALOG_END -->

## Agent lessons

<!-- AGENT:LESSONS_START -->
<details>
<summary>Agent lessons log</summary>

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
- cycle 2: Always separate calculation from presentation – compute the bounding box first, then derive scaling factors.
- cycle 2: Use a dynamic color palette generator to avoid accidental repeats when the number of curves grows.
- cycle 2: Unit test the SVG helper functions independently to catch off‑by‑one errors in coordinate conversion.
- cycle 2: Validate all input parameters (e.g., drag coefficient, initial speed) early and provide clear error messages.

</details>
<!-- AGENT:LESSONS_END -->
