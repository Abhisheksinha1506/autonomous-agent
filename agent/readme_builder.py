#!/usr/bin/env python3
"""Deterministically rebuild the agent-managed sections of the root README.md.

Only content between the <!-- AGENT:*_START --> / <!-- AGENT:*_END --> HTML
comment markers is rewritten; everything else in README.md is human-owned and
untouched. Run after each cycle:

    python agent/readme_builder.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
ARTIFACTS = ROOT / "artifacts"
MEMORY = ROOT / "memory"
SITE = ROOT / "site"

RECENT_WINDOW = 10  # cycles shown expanded; older ones collapse into <details>


def replace_block(text: str, name: str, body: str) -> str:
    """Replace the body between AGENT:<name>_START/END markers."""
    start = f"<!-- AGENT:{name}_START -->"
    end = f"<!-- AGENT:{name}_END -->"
    if start not in text or end not in text:
        raise SystemExit(f"README.md is missing marker block {name}")
    pre, rest = text.split(start, 1)
    _, post = rest.split(end, 1)
    return f"{pre}{start}\n{body.rstrip()}\n{end}{post}"


def load_state() -> dict:
    p = MEMORY / "state.json"
    if p.exists():
        return json.loads(p.read_text())
    return {"cycle_count": 0}


def load_artifacts() -> list[dict]:
    """Collect meta.json records for every artifact, sorted by cycle."""
    records = []
    if not ARTIFACTS.exists():
        return records
    for meta_path in sorted(ARTIFACTS.glob("cycle-*/meta.json")):
        try:
            meta = json.loads(meta_path.read_text())
        except json.JSONDecodeError:
            continue
        cycle_dir = meta_path.parent
        meta["_dir"] = cycle_dir.name
        meta["_has_svg"] = (cycle_dir / "output.svg").exists()
        meta["_has_readme"] = (cycle_dir / "README.md").exists()
        records.append(meta)
    records.sort(key=lambda m: m.get("cycle", 0))
    return records


def mode_for_cycle(n: int) -> str:
    r = n % 5
    if r in (1, 3):
        return "micro-tool"
    if r in (2, 4):
        return "simulation"
    return "refactor"


def _latest_note() -> str:
    """The agent's own words from its most recent journal entry."""
    p = MEMORY / "journal.jsonl"
    if not p.exists():
        return ""
    for line in reversed(p.read_text().splitlines()):
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        note = e.get("musing") or e.get("summary") or ""
        return str(note)[:280]
    return ""


def build_status(state: dict, artifacts: list[dict]) -> str:
    count = state.get("cycle_count", 0)
    last = state.get("last_cycle") or {}
    note = _latest_note()
    lines = [
        f"- **Cycles completed:** {count}",
        f"- **Last cycle:** {last.get('cycle', '—')} "
        f"({last.get('mode', '—')}, score {last.get('score', '—')}/10)",
        f"- **Total tokens used:** {state.get('total_tokens_used', 0):,} "
        f"/ ceiling 25,000 per cycle",
        f"- **Artifacts:** {len(artifacts)}",
        "",
        "| Mode | Count |",
        "|------|-------|",
    ]
    modes: dict[str, int] = {}
    for a in artifacts:
        modes[a.get("mode", "unknown")] = modes.get(a.get("mode", "unknown"), 0) + 1
    for m, c in sorted(modes.items()):
        lines.append(f"| {m} | {c} |")
    if note:
        lines += ["", f"> *{note}*", "", "— your agent, probably mid-thought"]
    return "\n".join(lines)


def build_mermaid(artifacts: list[dict], state: dict) -> str:
    label = {"micro-tool": "MT", "simulation": "SIM", "refactor": "REF"}
    body = ["```mermaid", "flowchart TD"]
    prev = None
    for a in artifacts:
        n = a.get("cycle", 0)
        cid = f"c{n:03d}"
        title = str(a.get("title", f"cycle {n}")).replace('"', "'")[:40]
        body.append(f'    {cid}["{n}: {label.get(a.get("mode"), "?")} {title}"]')
        if prev:
            body.append(f"    {prev} --> {cid}")
        else:
            body.append(f"    start(( )) --> {cid}")
        prev = cid
    if prev is None:
        body.append('    empty["No artifacts yet"]')
    body.append("```")
    return "\n".join(body)


def _artifact_row(a: dict) -> str:
    n = a.get("cycle", 0)
    d = a.get("_dir", f"cycle-{n:03d}")
    title = str(a.get("title", "untitled")).replace("|", "\\|")
    score = a.get("score", "—")
    version = a.get("version", "—")
    mode = a.get("mode", "—")
    link = f"[{d}](artifacts/{d}/README.md)" if a.get("_has_readme") else d
    visual = ""
    if a.get("_has_svg"):
        visual = f'<br><img src="artifacts/{d}/output.svg" width="240" alt="cycle {n} output">'
    return f"| {n} | {mode} | {link} | {title} | {score}/10 | v{version} |{visual} |"


def build_catalog(artifacts: list[dict]) -> str:
    if not artifacts:
        return "_No artifacts yet — the first cycle hasn't run._"
    recent = artifacts[-RECENT_WINDOW:]
    older = artifacts[:-RECENT_WINDOW]
    lines = [
        "| Cycle | Mode | Artifact | Title | Score | Ver | Visual |",
        "|------:|------|----------|-------|------:|----:|--------|",
    ]
    for a in recent:
        lines.append(_artifact_row(a))
    out = "\n".join(lines)
    if older:
        old_lines = ["| Cycle | Mode | Artifact | Title | Score | Ver | Visual |",
                     "|------:|------|----------|-------|------:|----:|--------|"]
        for a in older:
            old_lines.append(_artifact_row(a))
        out += (
            "\n\n<details>\n<summary>Older cycles "
            f"({len(older)})</summary>\n\n"
            + "\n".join(old_lines)
            + "\n\n</details>"
        )
    return out


def build_lessons() -> str:
    p = MEMORY / "lessons.md"
    if not p.exists():
        return "_No lessons recorded yet._"
    body = p.read_text().strip()
    if not body:
        return "_No lessons recorded yet._"
    return (
        "<details>\n<summary>Agent lessons log</summary>\n\n"
        + body
        + "\n\n</details>"
    )


def _esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def build_dashboard(artifacts: list[dict], state: dict) -> str:
    """Self-contained HTML showcase — no external resources, GitHub Pages-ready."""
    count = state.get("cycle_count", 0)
    tokens = state.get("total_tokens_used", 0)
    cards = []
    for a in reversed(artifacts):
        n = a.get("cycle", 0)
        d = a.get("_dir", f"cycle-{n:03d}")
        title = _esc(a.get("title", f"cycle {n}"))
        topic = _esc(a.get("topic", ""))
        mode = _esc(a.get("mode", "?"))
        score = a.get("score")
        score_html = (f'<div class="score">{"★" * int(score)}'
                      f'{"☆" * (10 - int(score))} {score}/10</div>'
                      if isinstance(score, (int, float)) else
                      '<div class="score dim">unscored</div>')
        ver = _esc(a.get("version", 1))
        svg = (f'<a href="../artifacts/{d}/output.svg" target="_blank">'
               f'<img class="thumb" src="../artifacts/{d}/output.svg" '
               f'loading="lazy" alt="cycle {n} output"></a>'
               if a.get("_has_svg") else "")
        readme_link = (f'<a href="../artifacts/{d}/README.md">docs</a>'
                       if a.get("_has_readme") else "")
        cards.append(f"""
    <article class="card mode-{mode}">
      <header><span class="badge">{mode}</span>
        <span class="cycle">cycle {n:03d}</span> v{ver}</header>
      <h2>{title}</h2>
      <p class="topic">{topic}</p>
      {score_html}
      {svg}
      <footer>{readme_link}</footer>
    </article>""")
    grid = "\n".join(cards) if cards else \
        '<p class="empty">No artifacts yet — the agent is warming up.</p>'
    note = _latest_note()
    note_html = (f'<blockquote class="note">“{_esc(note)}”</blockquote>'
                 if note else "")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>autonomous-agent — showcase</title>
<style>
  :root {{ color-scheme: dark; --bg:#0d1117; --card:#161b22; --line:#30363d;
    --fg:#e6edf3; --dim:#8b949e; --accent:#58a6ff; --mt:#3fb950;
    --sim:#bc8cff; --ref:#f0883e; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family:-apple-system,"Segoe UI",Helvetica,Arial,
    sans-serif; background:var(--bg); color:var(--fg); }}
  header.page {{ padding:2rem 1.5rem 1rem; border-bottom:1px solid var(--line); }}
  h1 {{ margin:0 0 .25rem; font-size:1.6rem; }}
  .sub {{ color:var(--dim); }}
  .stats {{ display:flex; gap:2rem; margin-top:1rem; flex-wrap:wrap; }}
  .stat b {{ font-size:1.4rem; color:var(--accent); }}
  .stat span {{ color:var(--dim); font-size:.85rem; }}
  main {{ padding:1.5rem; display:grid; gap:1rem;
    grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); }}
  .card {{ background:var(--card); border:1px solid var(--line);
    border-radius:10px; padding:1rem; display:flex; flex-direction:column; gap:.5rem; }}
  .card header {{ display:flex; justify-content:space-between;
    align-items:center; font-size:.8rem; color:var(--dim); }}
  .badge {{ padding:.15rem .5rem; border-radius:99px; font-size:.72rem;
    text-transform:uppercase; letter-spacing:.05em; }}
  .mode-micro-tool .badge {{ background:rgba(63,185,80,.15); color:var(--mt); }}
  .mode-simulation .badge {{ background:rgba(188,140,255,.15); color:var(--sim); }}
  .mode-refactor .badge {{ background:rgba(240,136,62,.15); color:var(--ref); }}
  h2 {{ margin:0; font-size:1.05rem; }}
  .topic {{ margin:0; color:var(--dim); font-size:.85rem; }}
  .score {{ color:#e3b341; font-size:.85rem; }}
  .score.dim {{ color:var(--dim); }}
  .thumb {{ width:100%; border:1px solid var(--line); border-radius:6px;
    background:#fff; }}
  footer a {{ color:var(--accent); font-size:.85rem; }}
  .empty {{ color:var(--dim); grid-column:1/-1; text-align:center; padding:3rem 0; }}
  .note {{ margin:.75rem 0 0; padding:.6rem 1rem; border-left:3px solid var(--accent);
    color:var(--fg); font-style:italic; background:rgba(88,166,255,.06);
    border-radius:0 8px 8px 0; max-width:52rem; }}
  footer.page {{ padding:1rem 1.5rem; color:var(--dim); font-size:.8rem;
    border-top:1px solid var(--line); }}
</style>
</head>
<body>
<header class="page">
  <h1>autonomous-agent</h1>
  <div class="sub">A self-improving AI agent living entirely inside GitHub —
    planning, building, testing, and reflecting on artifacts every few hours.</div>
  <div class="stats">
    <div class="stat"><b>{count}</b><br><span>cycles completed</span></div>
    <div class="stat"><b>{len(artifacts)}</b><br><span>artifacts</span></div>
    <div class="stat"><b>{tokens:,}</b><br><span>tokens used</span></div>
  </div>
  {note_html}
</header>
<main>
{grid}
</main>
<footer class="page">Generated deterministically by
  <code>agent/readme_builder.py</code> · governed by
  <a href="../CONSTITUTION.md" style="color:var(--accent)">CONSTITUTION.md</a>
  · <a href="../README.md" style="color:var(--accent)">README</a></footer>
</body>
</html>"""


def write_dashboard(artifacts: list[dict], state: dict) -> None:
    SITE.mkdir(exist_ok=True)
    (SITE / "index.html").write_text(
        build_dashboard(artifacts, state), encoding="utf-8")


def main() -> int:
    if not README.exists():
        print("README.md not found; nothing to do.", file=sys.stderr)
        return 1
    text = README.read_text(encoding="utf-8")
    state = load_state()
    artifacts = load_artifacts()

    text = replace_block(text, "STATUS", build_status(state, artifacts))
    text = replace_block(text, "MERMAID", build_mermaid(artifacts, state))
    text = replace_block(text, "CATALOG", build_catalog(artifacts))
    text = replace_block(text, "LESSONS", build_lessons())

    README.write_text(text, encoding="utf-8")
    write_dashboard(artifacts, state)
    print(f"README.md + site/index.html updated: {len(artifacts)} artifact(s), "
          f"cycle_count={state.get('cycle_count', 0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
