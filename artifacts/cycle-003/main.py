import argparse
import sys
import re
from typing import List, Tuple

__all__ = [
    "parse_intervals",
    "merge_intervals",
    "format_range",
    "format_list",
    "run",
]

# Regular expression to parse a line that may contain a single integer
# or a hyphen‑separated range. It tolerates whitespace around the hyphen
# and supports negative numbers.
_LINE_RE = re.compile(r"^\s*(-?\d+)(?:\s*-\s*(-?\d+))?\s*$")


def _parse_line(line: str) -> Tuple[int, int]:
    """Parse a single line into a ``(start, end)`` integer tuple.

    Accepted forms (whitespace is ignored):

    * ``42``               → ``(42, 42)``
    * ``3-8``              → ``(3, 8)``
    * ``-5 - -1``          → ``(-5, -1)``

    The function raises ``ValueError`` with a clear message for any
    malformed input.
    """
    match = _LINE_RE.match(line)
    if not match:
        raise ValueError(f"cannot parse interval: '{line.rstrip()}'")
    start_str, end_str = match.groups()
    start = int(start_str)
    end = int(end_str) if end_str is not None else start
    if start > end:
        raise ValueError(f"start {start} greater than end {end} in '{line.rstrip()}'")
    return start, end


def parse_intervals(lines: List[str]) -> List[Tuple[int, int]]:
    """Convert an iterable of raw lines into a list of ``(start, end)`` tuples.

    Blank lines are ignored.  Any malformed line raises ``ValueError``.
    """
    intervals: List[Tuple[int, int]] = []
    for raw in lines:
        if raw.strip() == "":
            continue
        intervals.append(_parse_line(raw))
    return intervals


def merge_intervals(intervals: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """Merge overlapping **or adjacent** intervals.

    The algorithm sorts the intervals by ``start`` (and ``end`` as a tie‑breaker)
    and then walks through them, extending the current merged interval whenever
    the next interval starts ``<= current_end + 1``.
    """
    if not intervals:
        return []
    sorted_intervals = sorted(intervals, key=lambda iv: (iv[0], iv[1]))
    merged: List[Tuple[int, int]] = []
    cur_start, cur_end = sorted_intervals[0]
    for start, end in sorted_intervals[1:]:
        if start <= cur_end + 1:  # overlap or adjacent
            cur_end = max(cur_end, end)
        else:
            merged.append((cur_start, cur_end))
            cur_start, cur_end = start, end
    merged.append((cur_start, cur_end))
    return merged


def format_range(intervals: List[Tuple[int, int]]) -> List[str]:
    """Return a compact string representation of ``intervals``.

    * Single‑value intervals become ``"42"``.
    * Multi‑value intervals become ``"start-end"``.
    """
    out: List[str] = []
    for start, end in intervals:
        out.append(str(start) if start == end else f"{start}-{end}")
    return out


def format_list(intervals: List[Tuple[int, int]]) -> List[str]:
    """Expand each interval into every integer it covers.

    The result is a flat list of strings, each representing a single integer
    in ascending order.
    """
    out: List[str] = []
    for start, end in intervals:
        out.extend(str(i) for i in range(start, end + 1))
    return out


def parse_args(argv: List[str] | None = None) -> argparse.Namespace:
    """Parse command‑line arguments.

    ``argv`` is injected for testability; ``None`` defaults to ``sys.argv[1:]``.
    """
    parser = argparse.ArgumentParser(
        prog="interval-merge",
        description=(
            "Normalize arbitrary numeric intervals into the smallest set of "
            "non‑overlapping ranges."
        ),
    )
    parser.add_argument(
        "file",
        nargs="?",
        type=argparse.FileType("r"),
        default=sys.stdin,
        help=(
            "Path to a text file containing one interval per line. "
            "If omitted, intervals are read from standard input."
        ),
    )
    parser.add_argument(
        "--format",
        choices=["list", "range"],
        default="range",
        help=(
            "Output format: 'list' emits each integer on its own line; "
            "'range' emits merged intervals in 'start-end' form (single numbers "
            "are emitted as just the number)."
        ),
    )
    return parser.parse_args(argv)


def run(argv: List[str] | None = None) -> int:
    """Entry point used by the ``if __name__ == '__main__'`` guard.

    Returns an exit status compatible with ``sys.exit``.
    """
    args = parse_args(argv)
    try:
        raw_lines = args.file.readlines()
        intervals = parse_intervals(raw_lines)
        merged = merge_intervals(intervals)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    output_lines = format_range(merged) if args.format == "range" else format_list(merged)
    for line in output_lines:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(run())
