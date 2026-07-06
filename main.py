"""
ESBL-IPC Japan Survey - Figure & Table Generation
=================================================
Entry point that loads the anonymised survey data and generates the figures and
tables reported in the manuscript, plus optional non-response and bed-size
association analyses.

Usage:
    python main.py                 # generate all figures and tables
    python main.py --bar           # bar charts only
    python main.py --upset         # UpSet plot only
    python main.py --table         # tables only
    python main.py --nonresponse   # + non-response bias analysis
    python main.py --association   # + bed-size association analysis

Inputs (exact file names are defined in src/config.py; data are NOT distributed
with this repository - see data/README.md):
    data/anonymized/processed/<survey responses>.csv
    data/anonymized/processed/<question-response mapping>.csv

Outputs:
    output/runs/YYYYMMDD_HHMMSS/       figures, tables, run_metadata.json
    output/analysis/YYYYMMDD_HHMMSS/   with --nonresponse / --association
"""

from __future__ import annotations

import argparse
import json
import warnings
from datetime import datetime, timezone
from pathlib import Path

from src.config import (
    LATEST_RUN_POINTER_PATH,
    MAPPING_CSV_PATH,
    SURVEY_CSV_PATH,
    make_run_dir,
)
from src.bed_size_association import run_bed_size_association_analysis
from src.data_loader import load_mapping, load_survey
from src.nonresponse_bias import run_nonresponse_bias_analysis
from src.plot_bar import plot_all_bar_charts
from src.plot_upset import plot_upset
from src.table_generator import generate_all_tables


def _write_run_metadata(
    run_dir: Path,
    *,
    args: argparse.Namespace,
    survey_rows: int,
    mapping_rows: int,
) -> None:
    """Write run metadata as JSON to support reproducibility."""
    metadata = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir),
        "input_files": {
            "survey_csv": str(SURVEY_CSV_PATH),
            "mapping_csv": str(MAPPING_CSV_PATH),
        },
        "row_counts": {"survey": survey_rows, "mapping": mapping_rows},
        "execution_flags": {
            "bar": bool(args.bar),
            "upset": bool(args.upset),
            "table": bool(args.table),
            "nonresponse": bool(args.nonresponse),
            "association": bool(args.association),
            "generate_all": not args.bar and not args.upset and not args.table,
        },
    }
    metadata_path = run_dir / "run_metadata.json"
    with metadata_path.open("w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    print(f"  Saved: {metadata_path}")


def _update_latest_run_pointer(run_dir: Path) -> None:
    """Update the pointer file that references the latest run."""
    LATEST_RUN_POINTER_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LATEST_RUN_POINTER_PATH.open("w", encoding="utf-8") as f:
        f.write(run_dir.name)
    print(f"  Saved: {LATEST_RUN_POINTER_PATH} -> {run_dir.name}")


def _parse_run_timestamp(run_id: str) -> datetime:
    """Convert a run_id string (YYYYMMDD_HHMMSS) to a datetime."""
    return datetime.strptime(run_id, "%Y%m%d_%H%M%S")


def main(argv: list[str] | None = None) -> None:
    """Generate figures/tables and optional analyses."""
    warnings.filterwarnings("ignore", category=FutureWarning)

    parser = argparse.ArgumentParser(
        description="Generate survey result figures and tables.",
    )
    parser.add_argument("--bar", action="store_true", help="Generate bar charts only")
    parser.add_argument("--upset", action="store_true", help="Generate UpSet plot only")
    parser.add_argument("--table", action="store_true", help="Generate tables only")
    parser.add_argument(
        "--nonresponse",
        action="store_true",
        help="Generate non-response bias analysis outputs in output/analysis/",
    )
    parser.add_argument(
        "--association",
        action="store_true",
        help="Generate bed-size association outputs (chi-square + BH-FDR)",
    )
    args = parser.parse_args(argv)

    generate_all = not args.bar and not args.upset and not args.table

    run_dir = make_run_dir()
    print(f"Output directory: {run_dir}")

    print("Loading data ...")
    df_survey = load_survey()
    df_mapping = load_mapping()
    print(f"  Survey rows: {len(df_survey)}, Mapping rows: {len(df_mapping)}")

    print("\n=== Run Metadata ===")
    _write_run_metadata(
        run_dir,
        args=args,
        survey_rows=len(df_survey),
        mapping_rows=len(df_mapping),
    )

    if generate_all or args.bar:
        print("\n=== Bar Charts ===")
        plot_all_bar_charts(df_survey, df_mapping, run_dir)

    if generate_all or args.upset:
        print("\n=== UpSet Plot ===")
        plot_upset(df_survey, run_dir)

    if generate_all or args.table:
        print("\n=== Tables ===")
        generate_all_tables(df_survey, df_mapping, run_dir)

    if args.nonresponse:
        print("\n=== Non-response Bias Analysis ===")
        outputs = run_nonresponse_bias_analysis(
            timestamp=_parse_run_timestamp(run_dir.name)
        )
        print(f"  Saved: {outputs['analysis_output_dir']}")

    if args.association:
        print("\n=== Bed-size Association Analysis ===")
        association_outputs = run_bed_size_association_analysis(
            timestamp=_parse_run_timestamp(run_dir.name)
        )
        print(f"  Saved: {association_outputs['analysis_output_dir']}")

    print("\n=== Latest Run Pointer ===")
    _update_latest_run_pointer(run_dir)

    print(f"\nDone. All outputs saved to: {run_dir}")


if __name__ == "__main__":
    main()
