import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agent"))

from guardrails import (  # noqa: E402
    BudgetExceeded,
    TokenBudgetTracker,
    check_novelty,
    check_paths,
    check_readme_diff,
    classify_path,
    scrub,
)
from readme_builder import (  # noqa: E402
    build_catalog,
    build_dashboard,
    build_mermaid,
    build_status,
    load_artifacts,
    replace_block,
)
from runner import (  # noqa: E402
    dry_run_files,
    extract_json,
    mode_for_cycle,
)


# --- guardrails -----------------------------------------------------------

def test_path_classification():
    assert classify_path("artifacts/cycle-001/main.py") == "allowed"
    assert classify_path("memory/state.json") == "allowed"
    assert classify_path("site/index.html") == "allowed"
    assert classify_path("README.md") == "readme-marker"
    assert classify_path(".github/workflows/x.yml") == "forbidden"
    assert classify_path("agent/runner.py") == "forbidden"
    assert classify_path("CONSTITUTION.md") == "forbidden"
    assert classify_path("prompts/planner.md") == "forbidden"
    assert classify_path("random/file.txt") == "forbidden"


def test_check_paths_reports_violations():
    v = check_paths(["artifacts/x.py", ".github/x.yml", "agent/x.py"])
    assert len(v) == 2
    assert all("Forbidden" in m for m in v)


def test_token_budget_aborts():
    t = TokenBudgetTracker(limit=100)
    t.add(prompt_text="x" * 400)  # ~100 tokens estimated
    try:
        t.add(completion_text="y" * 400)
    except BudgetExceeded:
        pass
    else:
        raise AssertionError("expected BudgetExceeded")


def test_token_budget_usage_fields():
    t = TokenBudgetTracker(limit=1000)
    t.add(usage={"prompt_tokens": 100, "completion_tokens": 50})
    assert t.total == 150


def test_scrub_redacts_key_and_patterns():
    import os
    os.environ["AI_API_KEY"] = "test-secret-key-1234567890"
    try:
        assert "test-secret-key-1234567890" not in scrub(
            "leak: test-secret-key-1234567890 end")
        assert "[REDACTED]" in scrub("token sk-abcdef1234567890 here")
        assert "[REDACTED]" in scrub("token gsk_abcdef1234567890 here")
    finally:
        del os.environ["AI_API_KEY"]


def test_check_novelty():
    titles = ["csv statistics analyzer", "wave interference sim"]
    assert not check_novelty("csv statistics analyzer", titles)
    assert not check_novelty("wave interference simulation", titles)
    assert check_novelty("lunar phase calculator", titles)


def test_readme_diff_marker_enforcement():
    def fixture(body_line):
        return (
            "header\n"
            "<!-- AGENT:STATUS_START -->\n" + body_line + "\n"
            "<!-- AGENT:STATUS_END -->\n"
            "<!-- AGENT:MERMAID_START -->\n```mermaid\n```\n<!-- AGENT:MERMAID_END -->\n"
            "<!-- AGENT:CATALOG_START -->\nx\n<!-- AGENT:CATALOG_END -->\n"
            "<!-- AGENT:LESSONS_START -->\ny\n<!-- AGENT:LESSONS_END -->\n"
            "footer\n"
        )
    new_readme = fixture("new line")
    diff_in = (
        "diff --git a/README.md b/README.md\n"
        "--- a/README.md\n+++ b/README.md\n"
        "@@ -1,5 +1,5 @@\n"
        " header\n"
        " <!-- AGENT:STATUS_START -->\n"
        "-old\n"
        "+new line\n"
        " <!-- AGENT:STATUS_END -->\n"
        " <!-- AGENT:MERMAID_START -->\n"
    )
    assert check_readme_diff(diff_in, new_readme) == []

    # Added line after the last marker block (outside all spans)
    diff_out = (
        "diff --git a/README.md b/README.md\n"
        "--- a/README.md\n+++ b/README.md\n"
        "@@ -15,1 +15,2 @@\n"
        " footer\n"
        "+evil line\n"
    )
    assert check_readme_diff(diff_out, fixture("old")) != []

    # Missing markers entirely
    assert check_readme_diff("", "no markers here") != []


# --- readme_builder --------------------------------------------------------

def test_replace_block():
    text = "a\n<!-- AGENT:STATUS_START -->\nold\n<!-- AGENT:STATUS_END -->\nb\n"
    out = replace_block(text, "STATUS", "new body")
    assert "new body" in out and "old" not in out
    assert out.startswith("a\n") and out.endswith("b\n")


def test_mermaid_valid_shape():
    arts = [{"cycle": 1, "mode": "micro-tool", "title": "T", "_dir": "cycle-001"},
            {"cycle": 2, "mode": "simulation", "title": "S", "_dir": "cycle-002"}]
    m = build_mermaid(arts, {"cycle_count": 2})
    assert m.startswith("```mermaid") and "flowchart TD" in m
    assert "c001" in m and "c002" in m and "-->" in m


def test_catalog_and_status_and_dashboard_smoke():
    arts = [{"cycle": 1, "mode": "micro-tool", "title": "T",
             "_dir": "cycle-001", "_has_svg": False, "_has_readme": True,
             "score": 7, "version": 1}]
    state = {"cycle_count": 1, "total_tokens_used": 100, "last_cycle": {}}
    assert "cycle-001" in build_catalog(arts)
    assert "Cycles completed" in build_status(state, arts)
    html = build_dashboard(arts, state)
    assert html.startswith("<!DOCTYPE html>") and "cycle-001" in html


# --- runner helpers ---------------------------------------------------------

def test_extract_json_variants():
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json('```json\n{"a": 2}\n```') == {"a": 2}
    assert extract_json('prefix {"a": 3} suffix') == {"a": 3}
    assert extract_json("no json") == {}
    assert extract_json("") == {}


def test_mode_for_cycle_schedule():
    assert mode_for_cycle(1) == "micro-tool"
    assert mode_for_cycle(3) == "micro-tool"
    assert mode_for_cycle(2) == "simulation"
    assert mode_for_cycle(4) == "simulation"
    assert mode_for_cycle(5) == "refactor"
    assert mode_for_cycle(10) == "refactor"


def test_dry_run_files_schema():
    files = dry_run_files(7, "micro-tool",
                          {"title": "T", "topic": "demo", "keywords": ["k"]})
    for name in ("main.py", "test_main.py", "meta.json", "README.md"):
        assert name in files
    meta = json.loads(files["meta.json"])
    assert meta["cycle"] == 7 and meta["mode"] == "micro-tool"

    sim = dry_run_files(8, "simulation",
                        {"title": "S", "topic": "wave", "keywords": []})
    assert "generate_svg" in sim["main.py"]
