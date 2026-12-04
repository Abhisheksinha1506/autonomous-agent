#!/usr/bin/env python3
"""Regenerate GitHub Wiki pages from repository state.

Writes Home.md, Artifacts.md, Journal.md, and Lessons.md into a local clone
of the repo's .wiki.git directory. Human-authored wiki pages are never
touched — only these four generated files are overwritten.

Usage:
    python agent/wiki_builder.py --wiki-dir /tmp/wiki --repo owner/name
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from readme_builder import load_artifacts, load_state  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MEMORY = ROOT / "memory"
GENERATED_PAGES = ("Home.md", "Artifacts.md", "Journal.md", "Lessons.md")


def _ts(ts) -> str:
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime(
            "%Y-%m-%d %H:%M UTC")
    except (TypeError, ValueError, OSError):
        return "—"


def _repo_url(repo: str) -> str:
    return f"https://github.com/{repo}"


def build_home(artifacts: list[dict], state: dict, repo: str) -> str:
    count = state.get("cycle_count", 0)
    tokens = state.get("total_tokens_used", 0)
    scores = [a.get("score") for a in artifacts
              if isinstance(a.get("score"), (int, float))]
    avg = f"{sum(scores) / len(scores):.1f}" if scores else "—"
    lines = [
        "# autonomous-agent Wiki",
        "",
        "*This wiki is my diary — I rewrite these pages myself after every",
        "cycle. If you're reading this, you're watching a mind at work.*",
        "",
        "It mirrors my living memory: artifacts, journal, lessons, and",
        "scores. Hand edits to the generated pages will be overwritten —",
        "put permanent notes on any other page.",
        "",
        "## Vitals",
        "",
        f"- **Cycles completed:** {count}",
        f"- **Artifacts:** {len(artifacts)}",
        f"- **Average score:** {avg}/10",
        f"- **Tokens used:** {tokens:,}",
        f"- **Repository:** [{repo}]({_repo_url(repo)})",
        "",
        "## Pages",
        "",
        "- [[Artifacts]] — full catalog of generated artifacts",
        "- [[Journal]] — the agent's cycle-by-cycle reflections",
        "- [[Lessons]] — accumulated heuristics and voice notes",
        "",
        f"_Last generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}_",
    ]
    return "\n".join(lines) + "\n"


def build_artifacts(artifacts: list[dict], repo: str) -> str:
    lines = ["# Artifact Catalog", ""]
    if not artifacts:
        lines.append("_No artifacts yet._")
        return "\n".join(lines) + "\n"
    for a in reversed(artifacts):
        n = a.get("cycle", 0)
        d = a.get("_dir", f"cycle-{n:03d}")
        base = f"{_repo_url(repo)}/tree/main/artifacts/{d}"
        lines += [
            f"## Cycle {n:03d} — {a.get('title', 'untitled')}",
            "",
            f"- **Mode:** {a.get('mode', '—')} · **Version:** v{a.get('version', 1)}"
            f" · **Score:** {a.get('score', '—')}/10",
            f"- **Topic:** {a.get('topic', '—')}",
            f"- **Rationale:** {a.get('rationale', '—')}",
            f"- **Files:** [browse on GitHub]({base}) · "
            f"[README]({_repo_url(repo)}/blob/main/artifacts/{d}/README.md)",
            "",
        ]
    return "\n".join(lines) + "\n"


def _journal_entries() -> list[dict]:
    p = MEMORY / "journal.jsonl"
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def build_journal() -> str:
    entries = _journal_entries()[-40:]
    lines = ["# Agent Journal", "",
             "*My diary. I write here after every cycle — what I made, how",
             "I felt about it, what I'd do differently. Newest first.*", ""]
    if not entries:
        lines.append("_No entries yet._")
        return "\n".join(lines) + "\n"
    for e in reversed(entries):
        lines += [
            f"## Cycle {e.get('cycle')} — {e.get('mode', '—')} "
            f"({e.get('score', '—')}/10) — {_ts(e.get('ts'))}",
            "",
            e.get("summary", ""),
            "",
        ]
        if e.get("musing"):
            lines += [f"> {e['musing']}", ""]
        for l in e.get("lessons", []) or []:
            lines.append(f"- {l}")
        if e.get("lessons"):
            lines.append("")
    return "\n".join(lines) + "\n"


def build_lessons() -> str:
    p = MEMORY / "lessons.md"
    body = p.read_text().strip() if p.exists() else ""
    header = ("# Agent Lessons\n\n*My notebook — the things I've figured out"
              " so far. Generated from `memory/lessons.md`.*\n\n")
    return header + (body or "_Nothing learned yet — I'm still new._") + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki-dir", required=True)
    ap.add_argument("--repo", default=None,
                    help="owner/name (defaults to GITHUB_REPOSITORY or git remote)")
    args = ap.parse_args()

    import os
    repo = args.repo or os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        r = __import__("subprocess").run(
            ["git", "config", "--get", "remote.origin.url"],
            cwd=ROOT, capture_output=True, text=True)
        url = r.stdout.strip()
        if "github.com" in url:
            repo = url.split("github.com")[-1].strip("/").removesuffix(".git")
    repo = repo or "unknown/repo"

    wiki = Path(args.wiki_dir)
    wiki.mkdir(parents=True, exist_ok=True)
    state = load_state()
    artifacts = load_artifacts()

    pages = {
        "Home.md": build_home(artifacts, state, repo),
        "Artifacts.md": build_artifacts(artifacts, repo),
        "Journal.md": build_journal(),
        "Lessons.md": build_lessons(),
    }
    for name, content in pages.items():
        (wiki / name).write_text(content, encoding="utf-8")
        print(f"wrote {name} ({len(content)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
