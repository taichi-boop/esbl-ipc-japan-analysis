"""
CLI script to generate the bed-size x policy-domain association analysis report.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.bed_size_association import run_bed_size_association_analysis


def _parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Run chi-square tests (with BH-FDR correction) for "
            "bed-size x policy-choice categories."
        )
    )
    parser.add_argument(
        "--run-id",
        type=str,
        default=None,
        help="Output timestamp (e.g. 20260419_120000). Defaults to the current time.",
    )
    return parser.parse_args()


def _parse_run_id(run_id: str | None) -> datetime | None:
    """Convert a run_id string to a datetime."""
    if run_id is None:
        return None
    return datetime.strptime(run_id, "%Y%m%d_%H%M%S")


def _to_rel_or_abs(path: Path) -> str:
    """Format a path for display, preferring a relative path."""
    repo_root = Path(__file__).resolve().parent.parent
    try:
        return str(path.resolve().relative_to(repo_root))
    except ValueError:
        return str(path.resolve())


def main() -> None:
    """Entry point."""
    args = _parse_args()
    timestamp = _parse_run_id(args.run_id)
    outputs = run_bed_size_association_analysis(timestamp=timestamp)

    print("Generated bed-size association analysis outputs:")
    for key in [
        "analysis_output_dir",
        "chi_square_summary",
        "crosstabs_dir",
        "analysis_notes",
    ]:
        print(f"- {key}: {_to_rel_or_abs(outputs[key])}")


if __name__ == "__main__":
    main()
