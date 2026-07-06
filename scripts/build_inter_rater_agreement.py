"""
Free-text coding inter-rater agreement report generator (CLI).
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.inter_rater_agreement import run_inter_rater_agreement_analysis

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def _parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Compute Cohen's kappa for free-text coding inter-rater agreement "
            "and write summary CSVs."
        )
    )
    parser.add_argument(
        "--run-id",
        type=str,
        default=None,
        help="Output timestamp (e.g. 20260419_120000). Defaults to now.",
    )
    return parser.parse_args()


def _parse_run_id(run_id: str | None) -> datetime | None:
    """Convert run_id string to datetime."""
    if run_id is None:
        return None
    return datetime.strptime(run_id, "%Y%m%d_%H%M%S")


def _to_rel_or_abs(path: Path) -> str:
    """Format path for display (prefer relative)."""
    repo_root = Path(__file__).resolve().parent.parent
    try:
        return str(path.resolve().relative_to(repo_root))
    except ValueError:
        return str(path.resolve())


def main() -> None:
    """Entry point."""
    args = _parse_args()
    timestamp = _parse_run_id(args.run_id)
    try:
        outputs = run_inter_rater_agreement_analysis(timestamp=timestamp)
    except Exception:
        logger.exception(
            "\u8a55\u4fa1\u8005\u9593\u4e00\u81f4\u7387\u89e3\u6790\u306b\u5931\u6557\u3057\u307e\u3057\u305f"
        )
        raise

    print("Generated inter-rater agreement outputs:")
    for key in [
        "analysis_output_dir",
        "pairs_csv",
        "summary_csv",
        "audit_csv",
        "audit_xlsx",
        "analysis_notes",
    ]:
        print(f"- {key}: {_to_rel_or_abs(outputs[key])}")


if __name__ == "__main__":
    main()
