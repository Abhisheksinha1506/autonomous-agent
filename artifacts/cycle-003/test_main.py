import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

# Helper to invoke the CLI via a subprocess; this mirrors real‑world usage.
def _run_cli(input_data: str | None = None, args: list[str] | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(Path(__file__).parent / "main.py")]
    if args:
        cmd.extend(args)
    return subprocess.run(
        cmd,
        input=input_data.encode() if input_data is not None else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def test_basic_merge_range():
    # Overlapping and unordered intervals
    inp = textwrap.dedent(
        """
        5-7
        1-3
        2-6
        10
        9-12
        """
    )
    result = _run_cli(inp)
    assert result.returncode == 0
    # Expected merged intervals: 1-7 and 9-12 (10 is inside 9-12)
    assert result.stdout.decode().strip().splitlines() == ["1-7", "9-12"]


def test_adjacent_intervals_list_format():
    inp = """3-5\n6-8\n10\n11"""
    result = _run_cli(inp, args=["--format", "list"])
    assert result.returncode == 0
    # 3-5 and 6-8 are adjacent (5+1 == 6) → merged into 3-8
    # 10 and 11 are adjacent → merged into 10-11
    expected = [
        "3",
        "4",
        "5",
        "6",
        "7",
        "8",
        "10",
        "11",
    ]
    assert result.stdout.decode().strip().splitlines() == expected


def test_invalid_input_error():
    inp = """2-4\nbad-line\n7"""
    result = _run_cli(inp)
    # The tool should exit with a non‑zero status and print an error.
    assert result.returncode != 0
    assert "Error:" in result.stderr.decode()
    # No output on stdout for the error case.
    assert result.stdout == b""
