#!/usr/bin/env python3
"""Guardrails for the autonomous agent.

Enforces the CONSTITUTION.md path allowlist, token budgets, secret scrubbing,
and artifact novelty checks. Usable both as a library (imported by runner.py)
and as a CLI for PR verification in CI:

    python agent/guardrails.py --verify-pr <PR_NUMBER>
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys

MAX_TOKENS_PER_CYCLE = 25000

# Paths the agent may write (artifact PR track).
ALLOWED_PATTERNS = (
    "artifacts/**",
    "memory/**",
    "site/**",
    "README.md",
)

# Paths that must never appear in an agent-produced diff.
FORBIDDEN_PATTERNS = (
    ".github/**",
    "agent/**",
    "CONSTITUTION.md",
    "prompts/**",
    ".git/**",
    "requirements.txt",
)

README_MARKER_RE = re.compile(r"<!--\s*AGENT:([A-Z_]+)_(START|END)\s*-->")
SECRETISH_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|gsk_[A-Za-z0-9]{8,}|ghp_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]{8,})")


def scrub(text: str) -> str:
    """Remove secrets from text before it is logged or persisted.

    Replaces the value of AI_API_KEY (full value plus recognizable prefixes /
    suffixes), common token shapes, and anything matching SECRETISH_RE.
    """
    if not text:
        return text
    out = text
    secret = (os.environ.get("AI_API_KEY")
              or os.environ.get("GROQ_API_KEY", ""))
    if secret:
        out = out.replace(secret, "[REDACTED]")
        # Scrub partial leaks: long prefixes/suffixes of the real key.
        for frag in {secret[:12], secret[-12:], secret[:8] + "…" + secret[-4:]}:
            if len(frag) >= 8 and frag in out:
                out = out.replace(frag, "[REDACTED]")
    out = SECRETISH_RE.sub("[REDACTED]", out)
    return out


def log(msg: str) -> None:
    print(scrub(msg), flush=True)


class TokenBudgetTracker:
    """Tracks cumulative prompt+completion tokens for one cycle.

    Providers may report exact usage; when they don't, we estimate ~4 chars
    per token. Exceeding MAX_TOKENS_PER_CYCLE raises BudgetExceeded so the
    cycle aborts before more spend accrues.
    """

    def __init__(self, limit: int = MAX_TOKENS_PER_CYCLE):
        self.limit = limit
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.calls = 0

    @property
    def total(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def add(self, prompt_text: str = "", completion_text: str = "",
            usage: dict | None = None) -> None:
        if usage:
            self.prompt_tokens += int(usage.get("prompt_tokens", 0))
            self.completion_tokens += int(usage.get("completion_tokens", 0))
        else:
            if prompt_text:
                self.prompt_tokens += max(1, len(prompt_text) // 4)
            if completion_text:
                self.completion_tokens += max(1, len(completion_text) // 4)
        self.calls += 1
        if self.total > self.limit:
            raise BudgetExceeded(
                f"Token budget exceeded: {self.total} > {self.limit} "
                f"(prompt={self.prompt_tokens}, completion={self.completion_tokens})"
            )

    def remaining(self) -> int:
        return max(0, self.limit - self.total)


class BudgetExceeded(RuntimeError):
    pass


class GuardrailViolation(RuntimeError):
    pass


def _matches(path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatch(path, pat) for pat in patterns)


def classify_path(path: str) -> str:
    """Return 'allowed', 'forbidden', or 'readme-marker' for a repo path."""
    if _matches(path, FORBIDDEN_PATTERNS):
        return "forbidden"
    if path == "README.md":
        return "readme-marker"
    if _matches(path, ALLOWED_PATTERNS):
        return "allowed"
    return "forbidden"


def check_paths(paths: list[str]) -> list[str]:
    """Return a list of violation messages for disallowed paths."""
    violations = []
    for p in paths:
        kind = classify_path(p)
        if kind == "forbidden":
            violations.append(f"Forbidden path modified: {p}")
    return violations


def _readme_marker_spans(text: str) -> list[tuple[int, int]]:
    """Return (start_line, end_line) 1-based inclusive spans of AGENT blocks."""
    spans = []
    open_line = None
    for i, line in enumerate(text.splitlines(), start=1):
        m = README_MARKER_RE.search(line)
        if not m:
            continue
        kind = m.group(2)
        if kind == "START" and open_line is None:
            open_line = i
        elif kind == "END" and open_line is not None:
            spans.append((open_line, i))
            open_line = None
    return spans


def check_readme_diff(diff_text: str, new_readme: str) -> list[str]:
    """Ensure README.md *added* lines only touch AGENT marker blocks.

    `diff_text` is unified diff output; `new_readme` is the post-change file
    content (used to locate marker line numbers on the new side). Only `+`
    lines are checked — context lines legitimately sit outside markers.
    """
    violations = []
    required = {"STATUS", "MERMAID", "CATALOG", "LESSONS"}
    present = set()
    for m in README_MARKER_RE.finditer(new_readme):
        present.add(m.group(1))
    missing = required - present
    if missing:
        violations.append(
            f"README.md is missing AGENT markers: {sorted(missing)}")

    spans = _readme_marker_spans(new_readme)
    in_readme = False
    new_line = 0
    bad_lines = []
    for line in diff_text.splitlines():
        if line.startswith("diff --git"):
            in_readme = False
            continue
        if line.startswith("+++ b/"):
            in_readme = line[6:] == "README.md"
            continue
        if not in_readme:
            continue
        if line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            new_line = int(m.group(1)) if m else 0
            continue
        if line.startswith("+") and not line.startswith("+++"):
            if new_line and not any(s <= new_line <= e for s, e in spans):
                bad_lines.append(new_line)
            new_line += 1
        elif line.startswith(" "):
            new_line += 1
        # '-' lines don't consume a new-side line number
    if bad_lines:
        violations.append(
            "README.md adds lines outside AGENT markers at new-side "
            f"lines: {bad_lines[:10]}")
    return violations


def changed_files_from_diff(diff_text: str) -> list[str]:
    files = []
    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            files.append(line[6:])
    return files


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def fetch_pr_diff(pr_number: str | int) -> str:
    r = _run(["gh", "pr", "diff", str(pr_number)])
    if r.returncode != 0:
        raise GuardrailViolation(f"gh pr diff failed: {scrub(r.stderr.strip())}")
    return r.stdout


def verify_pr(pr_number: str | int, repo_root: str | None = None) -> int:
    """Verify a PR touches only allowed paths with README marker discipline."""
    diff = fetch_pr_diff(pr_number)
    files = changed_files_from_diff(diff)
    if not files:
        print("No changed files detected.")
        return 0

    violations = check_paths(files)
    if "README.md" in files:
        root = repo_root or os.getcwd()
        readme_path = os.path.join(root, "README.md")
        new_readme = ""
        if os.path.exists(readme_path):
            with open(readme_path, encoding="utf-8") as fh:
                new_readme = fh.read()
        violations.extend(check_readme_diff(diff, new_readme))

    if violations:
        for v in violations:
            print(f"GUARDRAIL FAIL: {scrub(v)}")
        return 1

    print(f"Guardrails OK: {len(files)} file(s) verified.")
    return 0


def check_novelty(topic: str, existing_titles: list[str]) -> bool:
    """True if `topic` looks novel vs. existing artifact titles/keywords."""
    t = topic.lower()
    for title in existing_titles:
        tl = title.lower()
        if t and (t in tl or tl in t):
            return False
        shared = set(re.findall(r"[a-z]{4,}", t)) & set(re.findall(r"[a-z]{4,}", tl))
        if len(shared) >= 2:
            return False
    return True


def gh_search_code(query: str, repo: str | None = None) -> bool:
    """Best-effort GitHub code search. Returns True if the query has hits."""
    repo = repo or os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        return False
    cmd = ["gh", "search", "code", query, "--repo", repo, "--limit", "5"]
    r = _run(cmd)
    if r.returncode != 0:
        return False
    return bool(r.stdout.strip())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Agent guardrails")
    ap.add_argument("--verify-pr", metavar="PR", type=str, default=None,
                    help="Verify a pull request against path allowlists")
    ap.add_argument("--repo-root", default=None)
    args = ap.parse_args(argv)
    if args.verify_pr:
        return verify_pr(args.verify_pr, repo_root=args.repo_root)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
