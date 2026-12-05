import subprocess
import sys
from pathlib import Path
import textwrap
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
    assert result.stdout.decode().strip().splitlines() == ["1-7", "9-12"]


def test_adjacent_intervals_list_format():
    inp = "3-5\n6-8\n10\n11"
    result = _run_cli(inp, args=["--format", "list"])
    assert result.returncode == 0
    expected = ["3", "4", "5", "6", "7", "8", "10", "11"]
    assert result.stdout.decode().strip().splitlines() == expected


def test_invalid_input_error():
    inp = "2-4\nbad-line\n7"
    result = _run_cli(inp)
    assert result.returncode != 0
    assert "Error:" in result.stderr.decode()
    assert result.stdout == b""


def test_negative_and_duplicate_intervals():
    # Negative numbers and duplicate/overlapping intervals
    inp = "-5--3\n-2\n-4-0\n-5--3"
    result = _run_cli(inp)
    assert result.returncode == 0
    # All intervals collapse into -5‑0
    assert result.stdout.decode().strip().splitlines() == ["-5-0"]


def test_empty_input_produces_no_output():
    result = _run_cli("")
    assert result.returncode == 0
    assert result.stdout == b""
    assert result.stderr == b""
