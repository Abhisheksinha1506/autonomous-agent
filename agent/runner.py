#!/usr/bin/env python3
"""Autonomous agent runner — Sense → Plan → Build → Reflect.

Provider-agnostic: talks to any OpenAI-compatible chat-completions endpoint
configured via environment variables. Uses only the Python standard library.

Environment:
    GROQ_API_KEY or AI_API_KEY   required (unless --dry-run)
    AI_BASE_URL      default https://api.openai.com/v1
                                 (use https://api.groq.com/openai/v1 for Groq)
    PLANNER_MODEL    default: provider-aware (Groq: llama-3.3-70b-versatile)
    BUILDER_MODEL    default: provider-aware
    REFLECTOR_MODEL  default: provider-aware
    GH_TOKEN         optional, enables gh CLI lookups
    GITHUB_REPOSITORY owner/name (set automatically in Actions)

Usage:
    python agent/runner.py --cycle 001 [--force-mode micro|simulation|refactor]
                           [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from guardrails import (  # noqa: E402
    BudgetExceeded,
    TokenBudgetTracker,
    check_novelty,
    gh_search_code,
    log,
    scrub,
)

ROOT = Path(__file__).resolve().parent.parent
MEMORY = ROOT / "memory"
ARTIFACTS = ROOT / "artifacts"
PROMPTS = ROOT / "prompts"
STATE_PATH = MEMORY / "state.json"
JOURNAL_PATH = MEMORY / "journal.jsonl"
LESSONS_PATH = MEMORY / "lessons.md"
BACKLOG_PATH = MEMORY / "backlog.jsonl"

MAX_SELF_CORRECTIONS = 1
RUN_TIMEOUT = 60
HTTP_TIMEOUT = 180

MODE_NAMES = {1: "micro-tool", 3: "micro-tool", 2: "simulation",
              4: "simulation", 0: "refactor"}


# ---------------------------------------------------------------------------
# LLM client (OpenAI-compatible, stdlib only)
# ---------------------------------------------------------------------------

class LLMClient:
    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
        self.api_key = (os.environ.get("AI_API_KEY")
                        or os.environ.get("GROQ_API_KEY") or "").strip()
        env_base = (os.environ.get("AI_BASE_URL") or "").strip()
        if env_base:
            self.base_url = env_base.rstrip("/")
        elif os.environ.get("GROQ_API_KEY"):
            self.base_url = "https://api.groq.com/openai/v1"
        else:
            self.base_url = "https://api.openai.com/v1"
        is_groq = "groq.com" in self.base_url
        if is_groq:
            defaults = {"planner": "openai/gpt-oss-120b",
                        "builder": "openai/gpt-oss-120b",
                        "reflector": "openai/gpt-oss-20b"}
        else:
            defaults = {"planner": "gpt-4o-mini",
                        "builder": "gpt-4o-mini",
                        "reflector": "gpt-4o-mini"}
        self.models = {
            "planner": os.environ.get("PLANNER_MODEL") or defaults["planner"],
            "builder": os.environ.get("BUILDER_MODEL") or defaults["builder"],
            "reflector": os.environ.get("REFLECTOR_MODEL") or defaults["reflector"],
        }

    def chat(self, stage: str, system: str, user: str,
             tracker: TokenBudgetTracker,
             max_tokens: int = 8000) -> str:
        tracker.add(prompt_text=system + user)
        if self.dry_run:
            return ""
        if not self.api_key:
            raise RuntimeError(
                "Neither GROQ_API_KEY nor AI_API_KEY is set. Configure one "
                "in the agent-runtime environment or run with --dry-run.")
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.models.get(stage, self.models["planner"]),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.7,
        }
        body = None
        last_err = ""
        for attempt in range(4):
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                    "User-Agent": "autonomous-agent/1.0",
                    "Accept": "application/json",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:500]
                last_err = f"LLM HTTP {e.code}: {scrub(detail)}"
                if e.code == 429 or e.code >= 500:
                    m = re.search(r"try again in ([\d.]+)s", detail)
                    wait = min(float(m.group(1)) + 1 if m else 15 * (attempt + 1), 90)
                    log(f"LLM {e.code}; retrying in {wait:.0f}s "
                        f"(attempt {attempt + 1}/4)")
                    time.sleep(wait)
                    continue
                raise RuntimeError(last_err) from e
            except urllib.error.URLError as e:
                raise RuntimeError(f"LLM request failed: {e.reason}") from e
        if body is None:
            raise RuntimeError(f"LLM unavailable after retries: {last_err}")

        choice = (body.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content") or ""
        usage = body.get("usage") or {}
        tracker.add(completion_text=text, usage=usage)
        return text


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_prompt(name: str) -> str:
    p = PROMPTS / f"{name}.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def extract_json(text: str) -> dict:
    """Extract the first JSON object from an LLM response."""
    if not text:
        return {}
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    candidate = fenced.group(1) if fenced else None
    if candidate is None:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            return {}
        candidate = text[start:end + 1]
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        # Try to salvage by trimming to balanced braces.
        depth, last = 0, -1
        for i, ch in enumerate(candidate):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    last = i
                    break
        if last > 0:
            try:
                return json.loads(candidate[:last + 1])
            except json.JSONDecodeError:
                pass
    return {}


def sh(cmd: list[str], cwd: Path | None = None,
       timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          timeout=timeout)


def gh_json(args: list[str]) -> list | dict | None:
    r = sh(["gh"] + args, timeout=60)
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return None


def load_state() -> dict:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text())
    return {"cycle_count": 0, "total_tokens_used": 0,
            "last_cycle": None, "seed_topics": [], "avoid_topics": []}


def save_state(state: dict) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n")


def append_jsonl(path: Path, obj: dict) -> None:
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj) + "\n")


def safe_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(scrub(content), encoding="utf-8")


def existing_titles() -> list[str]:
    titles = []
    if ARTIFACTS.exists():
        for meta in ARTIFACTS.glob("cycle-*/meta.json"):
            try:
                titles.append(json.loads(meta.read_text()).get("title", ""))
            except json.JSONDecodeError:
                continue
    return [t for t in titles if t]


def mode_for_cycle(n: int) -> str:
    return MODE_NAMES[n % 5]


def artifact_dir(cycle: int) -> Path:
    return ARTIFACTS / f"cycle-{cycle:03d}"


# ---------------------------------------------------------------------------
# Stage 1: Sense
# ---------------------------------------------------------------------------

def sense(state: dict) -> dict:
    lessons = ""
    if LESSONS_PATH.exists():
        lessons = LESSONS_PATH.read_text()[-4000:]
    directives = []
    issues = gh_json(["issue", "list", "--label", "human-directive",
                      "--state", "open", "--json", "title,body", "--limit", "10"])
    if issues:
        directives = [f"- {i.get('title')}: {i.get('body', '')[:300]}"
                      for i in issues]
    backlog = _tidy_backlog_issues()
    return {"state": state, "lessons": lessons, "directives": directives,
            "backlog_issues": backlog}


def _norm_title(t: str) -> str:
    return re.sub(r"\W+", " ", t.lower()).strip()


def _tidy_backlog_issues() -> list[dict]:
    """Fetch open agent-backlog issues; auto-close exact-title duplicates."""
    issues = gh_json(["issue", "list", "--label", "agent-backlog",
                      "--state", "open", "--json", "number,title",
                      "--limit", "100"]) or []
    issues.sort(key=lambda i: i.get("number", 0))
    seen: dict[str, int] = {}
    kept = []
    for issue in issues:
        key = _norm_title(issue.get("title", ""))
        if not key:
            continue
        if key in seen:
            n = issue.get("number")
            sh(["gh", "issue", "close", str(n),
                "--comment", f"Duplicate of #{seen[key]} — closing automatically."])
            log(f"Closed duplicate backlog issue #{n}.")
        else:
            seen[key] = issue.get("number")
            kept.append(issue)
    return kept


def close_issue(issue_number: int, comment: str) -> None:
    r = sh(["gh", "issue", "close", str(issue_number), "--comment", comment])
    if r.returncode == 0:
        log(f"Closed issue #{issue_number}.")
    else:
        log(f"Could not close issue #{issue_number}: {scrub(r.stderr.strip())[:200]}")


# ---------------------------------------------------------------------------
# Stage 2: Plan
# ---------------------------------------------------------------------------

def dry_run_plan(cycle: int, mode: str, state: dict) -> dict:
    """Deterministic fallback plan used by --dry-run (no LLM calls)."""
    seeds = state.get("seed_topics") or ["fibonacci", "csv", "hash"]
    used = {t.lower() for t in existing_titles()}
    topic = next((s for s in seeds if s.lower() not in used), seeds[0])
    return {
        "title": f"Dry-run {mode} demo: {topic}",
        "topic": topic,
        "keywords": [topic, mode, "dry-run"],
        "rationale": "Deterministic fallback for dry-run mode.",
    }


def plan(client: LLMClient, cycle: int, mode: str, ctx: dict,
         tracker: TokenBudgetTracker) -> dict:
    if client.dry_run:
        return dry_run_plan(cycle, mode, ctx["state"])

    system = load_prompt("planner")
    user = json.dumps({
        "cycle": cycle,
        "mode": mode,
        "cycle_count": ctx["state"].get("cycle_count", 0),
        "recent_lessons": ctx["lessons"][-2000:],
        "human_directives": ctx["directives"],
        "open_backlog_issues": [
            {"number": i.get("number"), "title": i.get("title")}
            for i in ctx.get("backlog_issues", [])
        ],
        "existing_titles": existing_titles()[-20:],
        "avoid_topics": ctx["state"].get("avoid_topics", []),
        "score_history": ctx["state"].get("score_history", [])[-20:],
        "recent_outcomes": [
            {"cycle": j.get("cycle"), "score": j.get("score"),
             "summary": str(j.get("summary", ""))[:200]}
            for j in _journal_tail(8)
        ],
    }, indent=2)
    raw = client.chat("planner", system, user, tracker)
    plan_obj = extract_json(raw)
    if not plan_obj.get("title"):
        raise RuntimeError(f"Planner returned unparseable output: {scrub(raw[:300])}")

    # Novelty gate: local titles first, then GitHub code search.
    topic = plan_obj.get("topic") or plan_obj["title"]
    titles = existing_titles()
    if not check_novelty(topic, titles):
        log(f"Topic '{topic}' too similar to existing artifact; asking planner to retry.")
        user += ("\n\nYour previous topic was rejected as not novel. "
                 "Choose a completely different topic.")
        raw = client.chat("planner", system, user, tracker)
        plan_obj = extract_json(raw) or plan_obj
        topic = plan_obj.get("topic") or plan_obj.get("title", topic)
    if gh_search_code(f'"{topic}" extension:py'):
        log(f"gh search found prior art for '{topic}'; proceeding anyway "
            "(informational only).")
    return plan_obj


# ---------------------------------------------------------------------------
# Stage 3: Build
# ---------------------------------------------------------------------------

def dry_run_files(cycle: int, mode: str, plan_obj: dict) -> dict:
    """Minimal valid artifact for --dry-run so the pipeline is exercisable."""
    n = cycle
    slug = re.sub(r"[^a-z0-9]+", "_", plan_obj.get("topic", "demo").lower())[:24]
    if mode == "simulation":
        main_py = f'''#!/usr/bin/env python3
"""Deterministic dry-run simulation: {plan_obj.get('title', '')}"""
import math

def generate_svg(path="output.svg", steps=120):
    pts = []
    for i in range(steps + 1):
        x = i * 8
        y = 200 - 80 * math.sin(i / steps * 4 * math.pi)
        pts.append(f"{{x:.1f}},{{y:.1f}}".format(x=x, y=y))
    poly = " ".join(pts)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="240">'
           f'<rect width="100%" height="100%" fill="#0d1117"/>'
           f'<polyline points="{{poly}}" fill="none" stroke="#58a6ff" stroke-width="2"/>'
           f'</svg>')
    with open(path, "w") as fh:
        fh.write(svg)
    return path

if __name__ == "__main__":
    generate_svg()
'''
    else:
        main_py = f'''#!/usr/bin/env python3
"""Deterministic dry-run micro-tool: {plan_obj.get('title', '')}"""

def run(text: str) -> str:
    return text.upper()

if __name__ == "__main__":
    print(run("agent cycle {n:03d} ({slug})"))
'''
    test_py = '''import subprocess, sys, pathlib

def test_main_runs():
    here = pathlib.Path(__file__).parent
    r = subprocess.run([sys.executable, "main.py"], cwd=here,
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
'''
    if mode == "simulation":
        test_py += '''
def test_svg_valid():
    import xml.etree.ElementTree as ET
    svg = pathlib.Path(__file__).parent / "output.svg"
    assert svg.exists()
    ET.parse(svg)
'''
    meta = {
        "cycle": cycle, "title": plan_obj.get("title", f"cycle {cycle}"),
        "topic": plan_obj.get("topic", ""), "mode": mode,
        "version": 1, "score": None,
        "keywords": plan_obj.get("keywords", []),
        "rationale": plan_obj.get("rationale", ""),
        "dry_run": True,
    }
    readme = (f"# {meta['title']}\n\n"
              f"Cycle {cycle:03d} — {mode} mode (dry run).\n\n"
              "Deterministic fallback artifact generated without an LLM call.\n")
    files = {"main.py": main_py, "test_main.py": test_py,
             "meta.json": json.dumps(meta, indent=2) + "\n",
             "README.md": readme}
    return files


def build_files(client: LLMClient, cycle: int, mode: str, plan_obj: dict,
                ctx: dict, tracker: TokenBudgetTracker,
                extra_context: str = "") -> dict:
    if client.dry_run:
        return dry_run_files(cycle, mode, plan_obj)

    system = load_prompt("builder")
    user = json.dumps({
        "cycle": cycle,
        "mode": mode,
        "plan": plan_obj,
        "lessons": ctx["lessons"][-2000:],
        "requirements": (
            "Python 3.11 stdlib only. Zero network calls. "
            + ("main.py must write a deterministic output.svg when run. "
               if mode == "simulation" else "")
        ),
    }, indent=2) + extra_context
    raw = client.chat("builder", system, user, tracker, max_tokens=12000)
    data = extract_json(raw)
    files = data.get("files") or {}
    required = ["main.py", "test_main.py", "meta.json", "README.md"]
    missing = [f for f in required if f not in files]
    if missing:
        raise RuntimeError(
            f"Builder output missing files {missing}: {scrub(raw[:300])}")
    return files


def run_artifact_checks(artifact_dir: Path) -> tuple[bool, str]:
    " ""Run main.py then pytest inside the artifact directory."""
    try:
        r = sh([sys.executable, "main.py"], cwd=artifact_dir,
               timeout=RUN_TIMEOUT)
        if r.returncode != 0:
            return False, f"main.py failed:\n{scrub(r.stderr[-1500:])}"
    except subprocess.TimeoutExpired:
        return False, "main.py timed out"
    try:
        r = sh([sys.executable, "-m", "pytest", "-q"], cwd=artifact_dir,
               timeout=RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        return False, "pytest timed out"
    if r.returncode != 0:
        return False, f"pytest failed:\n{scrub((r.stdout + r.stderr)[-1500:])}"
    return True, "ok"


def write_artifact(cycle: int, files: dict) -> Path:
    d = artifact_dir(cycle)
    d.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        # Never allow generated code to escape its artifact directory.
        safe_write(d / name, content)
    return d


def run_build(client: LLMClient, cycle: int, mode: str, plan_obj: dict,
              ctx: dict, tracker: TokenBudgetTracker) -> dict:
    corrections = 0
    last_err = ""
    while True:
        files = build_files(client, cycle, mode, plan_obj, ctx, tracker,
                            extra_context=(
                                f"\n\nPrevious attempt failed:\n{last_err}\n"
                                "Fix the code and tests."
                                if last_err else ""))
        d = write_artifact(cycle, files)
        ok, detail = run_artifact_checks(d)
        if ok:
            log(f"Artifact cycle-{cycle:03d} built and tests pass.")
            return {"dir": d, "files": files}
        if corrections >= MAX_SELF_CORRECTIONS:
            # Don't leave a broken artifact behind to be committed.
            shutil.rmtree(d, ignore_errors=True)
            raise RuntimeError(
                f"Artifact failed checks after {corrections + 1} attempt(s): "
                f"{detail}")
        corrections += 1
        last_err = detail
        log(f"Build check failed (attempt {corrections}); retrying once.")


# ---------------------------------------------------------------------------
# Cycle 5: Refactor & Upgrade
# ---------------------------------------------------------------------------

def pick_refactor_target() -> tuple[Path, dict] | None:
    """Lowest-scoring artifact among the most recent artifact cycles."""
    metas = []
    for meta_path in ARTIFACTS.glob("cycle-*/meta.json"):
        try:
            meta = json.loads(meta_path.read_text())
        except json.JSONDecodeError:
            continue
        score = meta.get("score")
        if isinstance(score, (int, float)):
            metas.append((meta_path.parent, meta))
    if not metas:
        return None
    metas.sort(key=lambda t: t[1].get("cycle", 0))
    window = metas[-4:]
    return min(window, key=lambda t: t[1].get("score", 0))


def run_refactor(client: LLMClient, cycle: int, ctx: dict,
                 tracker: TokenBudgetTracker) -> dict:
    target = pick_refactor_target()
    if target is None:
        log("No scored artifacts to refactor; skipping.")
        return {"dir": None, "meta": None}
    target_dir, meta = target
    log(f"Refactor target: {target_dir.name} "
        f"(score {meta.get('score')}, v{meta.get('version', 1)})")

    if client.dry_run:
        # Deterministic upgrade: bump version, refresh meta.
        meta["version"] = int(meta.get("version", 1)) + 1
        meta["last_refactor_cycle"] = cycle
        safe_write(target_dir / "meta.json",
                   json.dumps(meta, indent=2) + "\n")
        return {"dir": target_dir, "meta": meta}

    system = load_prompt("builder")
    existing = {}
    for name in ("main.py", "test_main.py", "meta.json", "README.md"):
        p = target_dir / name
        if p.exists():
            existing[name] = p.read_text()[:20000]
    user = json.dumps({
        "mode": "refactor-upgrade",
        "target_dir": target_dir.name,
        "current_meta": meta,
        "existing_files": existing,
        "lessons": ctx["lessons"][-2000:],
        "instructions": (
            "Improve code quality, test coverage, documentation, and (for "
            "simulations) visual polish. Keep the same topic. Increment "
            "meta.json version by 1 and record score=null until reflection."
        ),
    }, indent=2)
    raw = client.chat("builder", system, user, tracker, max_tokens=12000)
    files = extract_json(raw).get("files") or {}
    if not files:
        raise RuntimeError("Refactor produced no files.")
    for name, content in files.items():
        safe_write(target_dir / name, content)

    ok, detail = run_artifact_checks(target_dir)
    if not ok:
        raise RuntimeError(f"Refactored artifact fails checks: {detail}")

    # Ensure version bump landed.
    meta_path = target_dir / "meta.json"
    meta = json.loads(meta_path.read_text())
    meta["version"] = int(meta.get("version", 1)) + 1
    meta["last_refactor_cycle"] = cycle
    safe_write(meta_path, json.dumps(meta, indent=2) + "\n")
    return {"dir": target_dir, "meta": meta}


# ---------------------------------------------------------------------------
# Stage 4: Reflect
# ---------------------------------------------------------------------------

def reflect(client: LLMClient, cycle: int, mode: str, plan_obj: dict,
            build_result: dict, ctx: dict,
            tracker: TokenBudgetTracker) -> dict:
    artifact_dir_path = build_result.get("dir")
    meta = {}
    if artifact_dir_path and (artifact_dir_path / "meta.json").exists():
        meta = json.loads((artifact_dir_path / "meta.json").read_text())

    if client.dry_run:
        refl = {"score": 6, "summary": "Dry-run cycle completed.",
                "lessons": ["Dry-run path exercised end-to-end."],
                "prompt_update": None, "backlog": []}
    else:
        system = load_prompt("reflector")
        user = json.dumps({
            "cycle": cycle, "mode": mode, "plan": plan_obj,
            "meta": meta,
            "artifact_files": sorted(
                p.name for p in artifact_dir_path.iterdir()
            ) if artifact_dir_path else [],
            "recent_journal": _journal_tail(5),
        }, indent=2)
        raw = client.chat("reflector", system, user, tracker)
        refl = extract_json(raw) or {}
        refl.setdefault("score", 5)
        refl.setdefault("summary", "Reflection unavailable.")
        refl.setdefault("lessons", [])

    score = max(1, min(10, int(refl.get("score", 5))))
    if meta:
        meta["score"] = score
        meta.setdefault("mode", mode)
        if artifact_dir_path:
            safe_write(artifact_dir_path / "meta.json",
                       json.dumps(meta, indent=2) + "\n")

    journal_entry = {
        "cycle": cycle, "mode": mode, "score": score,
        "title": plan_obj.get("title") or (meta.get("title") if meta else ""),
        "summary": scrub(str(refl.get("summary", ""))),
        "musing": scrub(str(refl.get("musing", ""))),
        "lessons": [scrub(str(l)) for l in refl.get("lessons", [])][:5],
        "tokens_used": tracker.total,
        "ts": int(time.time()),
    }
    append_jsonl(JOURNAL_PATH, journal_entry)

    for lesson in journal_entry["lessons"]:
        with LESSONS_PATH.open("a", encoding="utf-8") as fh:
            fh.write(f"- cycle {cycle}: {lesson}\n")
    _prune_lessons()

    for item in refl.get("backlog", []) or []:
        if isinstance(item, dict) and item.get("title"):
            append_jsonl(BACKLOG_PATH,
                         {"title": scrub(str(item["title"])),
                          "body": scrub(str(item.get("body", "")))})

    _maybe_apply_prompt_update(refl.get("prompt_update"))
    return journal_entry


LESSONS_MAX_LINES = 200


def _prune_lessons() -> None:
    """Keep lessons.md bounded: header + most recent entries."""
    if not LESSONS_PATH.exists():
        return
    lines = LESSONS_PATH.read_text().splitlines()
    if len(lines) <= LESSONS_MAX_LINES:
        return
    header_end = 0
    for i, line in enumerate(lines):
        if line.startswith("## Seed heuristics"):
            header_end = i
            break
    # Keep everything through the seed section, then the newest entries.
    keep_head = lines[:header_end + 8] if header_end else lines[:10]
    keep_tail = lines[-(LESSONS_MAX_LINES - len(keep_head)):]
    merged = keep_head + ["", "## Recent lessons", ""] + keep_tail
    safe_write(LESSONS_PATH, "\n".join(merged) + "\n")


def _journal_failure(cycle: int, mode: str, error: str) -> None:
    """Record a failed cycle so reflection/discussion still happens."""
    entry = {
        "cycle": cycle, "mode": mode, "score": 1,
        "title": f"Failed cycle {cycle:03d} ({mode})",
        "summary": (f"Cycle {cycle:03d} ({mode}) failed before completing: "
                    f"{scrub(str(error))[:400]}"),
        "musing": "Something broke. I will diagnose and try again.",
        "lessons": ["Failures are data — log them honestly."],
        "tokens_used": 0, "ts": int(time.time()), "failed": True,
    }
    append_jsonl(JOURNAL_PATH, entry)
    with LESSONS_PATH.open("a", encoding="utf-8") as fh:
        fh.write(f"- cycle {cycle}: failure — {entry['summary'][:200]}\n")


def _journal_tail(n: int) -> list[dict]:
    if not JOURNAL_PATH.exists():
        return []
    lines = [l for l in JOURNAL_PATH.read_text().splitlines() if l.strip()]
    out = []
    for l in lines[-n:]:
        try:
            out.append(json.loads(l))
        except json.JSONDecodeError:
            continue
    return out


def _maybe_apply_prompt_update(update) -> None:
    """Apply a reflector-proposed prompt change (prompts/ only).

    The workflow commits prompts/ changes on a separate, human-reviewed
    Evolution PR — they are never part of the artifact PR.
    """
    if not isinstance(update, dict):
        return
    fname = update.get("file")
    content = update.get("content")
    if not fname or content is None:
        return
    fname = Path(fname).name  # basename only — no traversal
    if fname not in {"planner.md", "builder.md", "reflector.md"}:
        log(f"Ignoring prompt_update for unexpected file: {fname}")
        return
    safe_write(PROMPTS / fname, str(content))
    log(f"Prompt evolution proposal written to prompts/{fname}.")


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Autonomous agent cycle")
    ap.add_argument("--cycle", type=int, required=True,
                    help="1-based cycle number (e.g. 1, 6, 10)")
    ap.add_argument("--force-mode", choices=["micro", "simulation", "refactor"],
                    default=None)
    ap.add_argument("--dry-run", action="store_true",
                    help="No LLM calls; deterministic fallback artifacts")
    args = ap.parse_args(argv)

    cycle = args.cycle
    state = load_state()
    tracker = TokenBudgetTracker()
    client = LLMClient(dry_run=args.dry_run)

    # Determine mode.
    if args.force_mode:
        mode = args.force_mode
    else:
        mode = mode_for_cycle(cycle)
    log(f"Cycle {cycle:03d} — mode: {mode}"
        + (" (dry run)" if args.dry_run else ""))

    ctx = sense(state)
    plan_obj: dict = {}
    build_result: dict = {}

    try:
        if mode == "refactor":
            plan_obj = {"title": f"Refactor & upgrade (cycle {cycle})",
                        "mode": "refactor", "topic": "self-improvement"}
            build_result = run_refactor(client, cycle, ctx, tracker)
        else:
            plan_obj = plan(client, cycle, mode, ctx, tracker)
            log(f"Plan: {plan_obj.get('title')} "
                f"(topic: {plan_obj.get('topic', '?')})")
            build_result = run_build(client, cycle, mode, plan_obj, ctx,
                                     tracker)

        entry = reflect(client, cycle, mode, plan_obj, build_result, ctx,
                        tracker)

        # Close a backlog issue this cycle genuinely addressed.
        issue_no = plan_obj.get("addresses_issue")
        if issue_no:
            try:
                close_issue(int(issue_no),
                            f"Addressed by autonomous cycle {cycle:03d} "
                            f"({mode}). Artifact: `artifacts/cycle-{cycle:03d}/` "
                            "— see the merged artifact PR for details.")
            except (TypeError, ValueError):
                pass
    except BudgetExceeded as e:
        log(f"ABORT: {e}")
        _journal_failure(cycle, mode, f"Token budget exceeded: {e}")
        state["consecutive_failures"] = state.get("consecutive_failures", 0) + 1
        save_state(state)
        return 3
    except Exception as e:
        log(f"CYCLE FAILED: {scrub(str(e))}")
        # A failed new-artifact cycle must not leave partial files behind.
        if mode != "refactor":
            shutil.rmtree(artifact_dir(cycle), ignore_errors=True)
        _journal_failure(cycle, mode, str(e))
        state["consecutive_failures"] = state.get("consecutive_failures", 0) + 1
        save_state(state)
        return 1

    # Commit state.
    state["cycle_count"] = cycle
    state["last_cycle"] = {"cycle": cycle, "mode": mode,
                           "score": entry.get("score"),
                           "title": entry.get("title")}
    state["total_tokens_used"] = state.get("total_tokens_used", 0) + tracker.total
    history = state.get("score_history") or []
    history = (history + [entry.get("score")])[-50:]
    state["score_history"] = history
    state["consecutive_failures"] = 0
    save_state(state)
    log(f"Cycle {cycle:03d} complete. Tokens: {tracker.total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
