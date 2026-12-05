import argparse
import sys
from typing import List, Tuple


def _parse_line(line: str) -> Tuple[int, int]:
    """Parse a single line into an (start, end) integer tuple.

    Accepted formats:
        - ``5``               → (5, 5)
        - ``3-8``             → (3, 8)
    Whitespace around the line is ignored.  If the line cannot be parsed,
    a ``ValueError`` is raised.
    """
    stripped = line.strip()
    if not stripped:
        raise ValueError("empty line")
    if "-" in stripped:
        parts = stripped.split("-")
        if len(parts) != 2:
            raise ValueError(f"bad interval syntax: '{line.rstrip()}'")
        try:
            start = int(parts[0].strip())
            end = int(parts[1].strip())
        except ValueError as exc:
            raise ValueError(f"non‑integer in interval: '{line.rstrip()}'") from exc
        if start > end:
            raise ValueError(f"start greater than end in '{line.rstrip()}'")
        return start, end
    else:
        try:
            value = int(stripped)
        except ValueError as exc:
            raise ValueError(f"non‑integer value: '{line.rstrip()}'") from exc
        return value, value


def parse_intervals(lines: List[str]) -> List[Tuple[int, int]]:
    """Convert an iterable of raw lines into a list of (start, end) tuples.

    Blank lines are ignored.  Any malformed line raises ``ValueError``.
    """
    intervals: List[Tuple[int, int]] = []
    for raw in lines:
        if raw.strip() == "":
            continue
        intervals.append(_parse_line(raw))
    return intervals


def merge_intervals(intervals: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """Merge overlapping or adjacent intervals.

    The algorithm sorts the intervals by their start value and then walks
    through them, extending the current merged interval whenever the next
    interval starts **no later than** ``current_end + 1`` (adjacent intervals
    are merged as well).
    """
    if not intervals:
        return []
    # Sort by start, then by end to make the merge deterministic.
    sorted_intervals = sorted(intervals, key=lambda x: (x[0], x[1]))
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
    """Return a list of strings in ``start-end`` or ``start`` form."""
    out: List[str] = []
    for start, end in intervals:
        if start == end:
            out.append(str(start))
        else:
            out.append(f"{start}-{end}")
    return out


def format_list(intervals: List[Tuple[int, int]]) -> List[str]:
    """Return a list of every integer covered by the merged intervals.

    Each integer appears on its own line, in ascending order.
    """
    out: List[str] = []
    for start, end in intervals:
        out.extend(str(i) for i in range(start, end + 1))
    return out


def run(argv: List[str] | None = None) -> int:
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
            "Optional path to a text file containing one interval per line. "
            "If omitted, intervals are read from standard input."
        ),
    )
    parser.add_argument(
        "--format",
        choices=["list", "range"],
        default="range",
        help=(
            "Output format: 'list' emits each integer on its own line; "
            "'range' emits merged intervals in 'start-end' form (single "
            "numbers are emitted as just the number)."
        ),
    )
    args = parser.parse_args(argv)

    try:
        raw_lines = args.file.readlines()
        intervals = parse_intervals(raw_lines)
        merged = merge_intervals(intervals)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.format == "range":
        output_lines = format_range(merged)
    else:
        output_lines = format_list(merged)

    for line in output_lines:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(run())
