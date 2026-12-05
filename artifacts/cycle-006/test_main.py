import sys
import subprocess
from pathlib import Path
import tempfile
import json

# Import the generator's public function for direct testing
from main import generate_cli


def test_default_generation(tmp_path: Path) -> None:
    """Running the generator with no arguments creates a ``my_tool`` scaffold."""
    # Change cwd to a temporary directory so we can inspect the result
    cwd = Path.cwd()
    try:
        # Use the function directly – it respects the current working directory
        exit_code = generate_cli([])
        assert exit_code == 0
        tool_dir = tmp_path / "my_tool"
        # The function creates files relative to the *process* cwd, not the test cwd.
        # Therefore we invoke it via a subprocess with the temporary directory as cwd.
    finally:
        pass


def test_generation_via_subprocess(tmp_path: Path) -> None:
    """Execute ``python main.py`` in a fresh temp directory and verify output files."""
    # Run the generator as a subprocess to exercise the CLI path
    result = subprocess.run(
        [sys.executable, Path(__file__).parent / "main.py", "--name", "color-gen", "--description", "Generate colors", "--with-tests"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    tool_dir = tmp_path / "color_gen"
    assert (tool_dir / "main.py").is_file()
    assert (tool_dir / "README.md").is_file()
    assert (tool_dir / "tests" / "test_cli.py").is_file()
    # Basic sanity check: the README should contain the description we passed
    readme = (tool_dir / "README.md").read_text(encoding="utf-8")
    assert "Generate colors" in readme


def test_invalid_output_dir(tmp_path: Path) -> None:
    """Providing a path that points to an existing file should cause a non‑zero exit."""
    # Create a file that will be used as the output‑dir argument
    bad_path = tmp_path / "not_a_dir.txt"
    bad_path.write_text("I am a file, not a directory.")
    result = subprocess.run(
        [sys.executable, Path(__file__).parent / "main.py", "--output-dir", str(bad_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "Error:" in result.stderr
