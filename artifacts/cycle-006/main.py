#!/usr/bin/env python3
"""CLI Skeleton Generator

This script creates a minimal project layout for a new command‑line tool.
It is deliberately tiny and has **no external dependencies** – only the
standard library.

Running the script with no arguments creates a scaffold called ``my_tool``
in the current working directory:

```bash
python main.py
```

You can customise the generated project with a few optional flags:

* ``--name`` – Base name of the new tool (defaults to ``my_tool``).
* ``--description`` – One‑line description that is inserted into the generated
  ``README.md`` and shown in the tool's ``--help``.
* ``--output-dir`` – Directory where the new project will be created (defaults
  to the current directory).
* ``--with-tests`` – When present, a tiny pytest stub is added under
  ``tests/test_cli.py``.

The generated tool itself contains a very small ``argparse`` skeleton that
mirrors the arguments you supplied to the generator.  Feel free to replace the
placeholder ``main`` function with your own logic.
"""

from __future__ import annotations

import argparse
import sys
import re
from pathlib import Path
from typing import Iterable


def _snake_case(name: str) -> str:
    """Convert *name* to a safe snake_case identifier.

    Any characters that are not alphanumeric or an underscore are replaced by
    an underscore, and consecutive underscores are collapsed.
    """
    # Replace non‑alphanum with underscore, lower‑case, collapse repeats
    name = re.sub(r"[^0-9a-zA-Z]+", "_", name).lower()
    name = re.sub(r"_+", "_", name).strip("_")
    return name or "my_tool"


def _write_file(path: Path, content: str) -> None:
    """Write *content* to *path*, creating parent directories as needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _generate_tool_files(base_dir: Path, name: str, description: str, with_tests: bool) -> None:
    """Create ``main.py``, ``README.md`` and optional test stub.

    Parameters
    ----------
    base_dir:
        Directory where the new tool lives (already resolved).
    name:
        Normalised snake_case name of the tool.
    description:
        One‑line description used in the generated files.
    with_tests:
        If ``True`` a ``tests/test_cli.py`` stub is written.
    """
    # ----- main.py for the generated tool -----
    tool_main = f"""#!/usr/bin/env python3
\"\"\
Generated CLI skeleton for **{name}**.
\"\"\"
import argparse

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description={description!r})
    # Add your tool‑specific arguments here
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    # Replace the line below with your tool's entry point logic
    print('Hello from {name}!')


if __name__ == '__main__':
    main()
"""
    _write_file(base_dir / "main.py", tool_main)

    # ----- README.md -----
    readme = f"# {name}\n\n{description}\n\n## Quick start\n\n```bash\npython main.py --help\n```\n\nReplace the placeholder code in ``main.py`` with your actual implementation.\n"
    _write_file(base_dir / "README.md", readme)

    # ----- optional test stub -----
    if with_tests:
        test_content = f"""import argparse
import sys
from pathlib import Path

# Import the generated tool's main module dynamically
tool_dir = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(tool_dir))
import main as tool_main

def test_parser_help(capsys):
    # The generated parser should expose the description we passed
    parser = argparse.ArgumentParser(description={description!r})
    # Ensure the tool's parser can be instantiated without error
    tool_main.parse_args([])
"""
        _write_file(base_dir / "tests" / "test_cli.py", test_content)


def generate_cli(args: Iterable[str] | None = None) -> int:
    """Entry point used by both the CLI and the test suite.

    Returns an exit code suitable for ``sys.exit``.
    """
    parser = argparse.ArgumentParser(
        prog="cli-skeleton",
        description="Generate a tiny scaffold for a new command‑line tool.",
    )
    parser.add_argument(
        "--name",
        default="my_tool",
        help="Base name for the generated tool (default: %(default)s)",
    )
    parser.add_argument(
        "--description",
        default="",
        help="One‑line description inserted into README and --help.",
    )
    parser.add_argument(
        "--output-dir",
        default=".",
        help="Directory where files are created (default: current directory).",
    )
    parser.add_argument(
        "--with-tests",
        action="store_true",
        help="Create a pytest stub under tests/.",
    )

    try:
        ns = parser.parse_args(args)
    except SystemExit as e:
        # argparse already printed an error message – propagate the code
        return e.code

    # Resolve and validate output directory
    out_dir = Path(ns.output_dir).expanduser().resolve()
    if out_dir.is_file():
        print(f"Error: output directory '{out_dir}' is a file.", file=sys.stderr)
        return 1

    tool_name = _snake_case(ns.name)
    tool_dir = out_dir / tool_name
    if tool_dir.exists():
        print(f"Warning: directory '{tool_dir}' already exists – files may be overwritten.")
    _generate_tool_files(tool_dir, tool_name, ns.description, ns.with_tests)

    print(f"Created CLI tool '{tool_name}' in {tool_dir}")
    return 0


def main() -> None:
    sys.exit(generate_cli())


if __name__ == "__main__":
    main()
