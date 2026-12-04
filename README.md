# Autonomous GitHub-Native AI Agent

A self-improving AI agent that lives entirely inside this repository. It runs
on a GitHub Actions cron schedule, plans and builds small self-contained
artifacts with your own LLM API key (BYOK), tests them, reflects on its work,
and opens pull requests — all compute, memory, scheduling, and public
showcase stay inside the GitHub ecosystem. **Zero external hosting.**

## How it works

Every cycle follows a deterministic **modulo-5 schedule** driven by
`memory/state.json`:

| Cycle (`N mod 5`) | Mode                  | Output |
|-------------------|-----------------------|--------|
| 1, 3              | Micro-Tool            | Zero-dependency Python CLI + tests + docs in `artifacts/cycle-NNN/` |
| 2, 4              | Simulation            | Deterministic math/physics simulation generating `output.svg` |
| 0                 | Refactor & Upgrade    | Upgrades the lowest-scoring artifact from the previous 4 cycles |

The pipeline is `Sense → Plan → Build → Reflect` (`agent/runner.py`):

1. **Sense** — reads `memory/state.json`, `memory/lessons.md`, and open
   `human-directive` issues.
2. **Plan** — picks a novel topic matching the current mode; novelty is
   checked against existing artifacts and `gh search code`.
3. **Build** — generates `main.py`, `test_main.py`, `meta.json`, `README.md`,
   executes the code, runs `pytest`, with one self-correction retry.
4. **Reflect** — scores the artifact, appends to `memory/journal.jsonl`,
   updates lessons, and may propose prompt improvements via a human-reviewed
   Evolution PR.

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
5. Replace `[YOUR_GITHUB_USERNAME]` in `.github/CODEOWNERS` with your
   GitHub username.
6. Push to `main`; the next scheduled run (or **Actions → Agent Cycle →
   Run workflow**) starts cycle 1.

## Agent status

<!-- AGENT:STATUS_START -->
- **Cycles completed:** 1
- **Last cycle:** 1 (micro-tool, score 6/10)
- **Total tokens used:** 0 / ceiling 25,000 per cycle
- **Artifacts:** 1

| Mode | Count |
|------|-------|
| micro-tool | 1 |
<!-- AGENT:STATUS_END -->

## Artifact lineage

<!-- AGENT:MERMAID_START -->
```mermaid
flowchart TD
    c001["1: MT Dry-run micro-tool demo: csv-stats"]
    start(( )) --> c001
```
<!-- AGENT:MERMAID_END -->

## Artifact catalog

<!-- AGENT:CATALOG_START -->
| Cycle | Mode | Artifact | Title | Score | Ver | Visual |
|------:|------|----------|-------|------:|----:|--------|
| 1 | micro-tool | [cycle-001](artifacts/cycle-001/README.md) | Dry-run micro-tool demo: csv-stats | 6/10 | v1 | |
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
- cycle 1: Dry-run path exercised end-to-end.

</details>
<!-- AGENT:LESSONS_END -->
