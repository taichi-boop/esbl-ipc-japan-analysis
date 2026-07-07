"""
CLI script to run the non-response bias assessment (descriptive, no hypothesis test).
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.nonresponse_bias import run_nonresponse_bias_analysis


def _parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Generate a non-response bias description + SMD report by matching "
            "sent and responding facilities."
        )
    )
    parser.add_argument(
        "--run-id",
        type=str,
        default=None,
        help="Output timestamp (e.g. 20260327_230921). Defaults to the current time.",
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
    outputs = run_nonresponse_bias_analysis(timestamp=timestamp)

    print("Generated non-response bias analysis outputs:")
    for key in [
        "processed_frame",
        "analysis_output_dir",
        "region_summary",
        "bed_category_summary",
        "bed_descriptives",
        "smd_summary",
        "analysis_notes",
    ]:
        print(f"- {key}: {_to_rel_or_abs(outputs[key])}")


if __name__ == "__main__":
    main()
