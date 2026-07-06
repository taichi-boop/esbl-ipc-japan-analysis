"""
Generate a small, self-consistent SYNTHETIC dataset for pipeline verification.

No real survey data are distributed with this repository. This script writes
randomised, non-identifying CSV files whose structure matches the expected
inputs, so that the figure/table, non-response bias, and bed-size association
pipelines can be run end to end. The values are meaningless placeholders and
must NOT be interpreted as study results.

The free-text inter-rater agreement analysis is not covered here because it
depends on the manual coding worksheet, which is not synthesised.

Usage:
    python scripts/generate_sample_data.py
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.config import (
    FACILITY_LIST_CSV_PATH,
    MAPPING_CSV_PATH,
    MULTI_SELECT_CHOICE_MAP,
    MULTI_SELECT_COLUMN,
    RESPONSE_LIST_CSV_PATH,
    SINGLE_SELECT_QUESTIONS,
    SURVEY_CSV_PATH,
)
from src.data_loader import PREFECTURE_TO_JANIS_REGION, normalize_prefecture_name

SEED: int = 20260706
N_TOTAL_FACILITIES: int = 120
N_RESPONDING: int = 60
OPTIONS_PER_QUESTION: int = 4
BED_CHOICES: tuple[int, ...] = (150, 250, 350, 450, 550, 700, 850, 1100)


def _facility_code(index: int) -> str:
    """Return a synthetic, non-identifying facility code."""
    return f"FAC{index:04d}"


def _write_csv(df: pd.DataFrame, path: Path) -> None:
    """Write a DataFrame as UTF-8 (BOM) CSV, creating parent dirs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"  Saved: {path}")


def main() -> None:
    """Generate and save the synthetic input files."""
    target_paths = [
        SURVEY_CSV_PATH,
        MAPPING_CSV_PATH,
        RESPONSE_LIST_CSV_PATH,
        FACILITY_LIST_CSV_PATH,
    ]
    if any(path.exists() for path in target_paths):
        print("Existing data files detected. Aborting to avoid overwriting.")
        return

    rng = random.Random(SEED)
    prefectures = list(PREFECTURE_TO_JANIS_REGION.keys())

    facilities: list[dict[str, object]] = []
    for i in range(1, N_TOTAL_FACILITIES + 1):
        prefecture = rng.choice(prefectures)
        facilities.append(
            {
                "medical_institution_code": _facility_code(i),
                "prefecture": prefecture,
                "number_of_beds": rng.choice(BED_CHOICES),
            }
        )

    # Facility master list (all sent facilities: responders + non-responders).
    _write_csv(pd.DataFrame(facilities), FACILITY_LIST_CSV_PATH)

    responders = facilities[:N_RESPONDING]

    # Responding-facility list with derived JANIS region.
    response_rows = [
        {
            "medical_institution_code": fac["medical_institution_code"],
            "prefecture": fac["prefecture"],
            "region": PREFECTURE_TO_JANIS_REGION[
                normalize_prefecture_name(str(fac["prefecture"]))
            ],
        }
        for fac in responders
    ]
    _write_csv(pd.DataFrame(response_rows), RESPONSE_LIST_CSV_PATH)

    # Survey responses (one row per responding facility).
    survey_rows: list[dict[str, object]] = []
    for fac in responders:
        row: dict[str, object] = {
            "medical_institution_code": fac["medical_institution_code"],
            "number_of_beds": fac["number_of_beds"],
        }
        for column_name in SINGLE_SELECT_QUESTIONS.values():
            row[column_name] = rng.randint(1, OPTIONS_PER_QUESTION)
        selected = rng.sample(
            list(MULTI_SELECT_CHOICE_MAP.keys()),
            k=rng.randint(1, len(MULTI_SELECT_CHOICE_MAP)),
        )
        row[MULTI_SELECT_COLUMN] = ";".join(sorted(selected))
        survey_rows.append(row)
    _write_csv(pd.DataFrame(survey_rows), SURVEY_CSV_PATH)

    # Question-response mapping (option code -> synthetic English label).
    mapping_rows: list[dict[str, object]] = []
    for question_number in SINGLE_SELECT_QUESTIONS:
        for code in range(1, OPTIONS_PER_QUESTION + 1):
            mapping_rows.append(
                {
                    "Question Number": question_number,
                    "Date ID": code,
                    "Response": f"{code}. Synthetic option {code}",
                }
            )
    _write_csv(pd.DataFrame(mapping_rows), MAPPING_CSV_PATH)

    print(
        f"Prepared synthetic data ({N_TOTAL_FACILITIES} facilities, "
        f"{N_RESPONDING} responding) under: {SURVEY_CSV_PATH.parents[2]}"
    )


if __name__ == "__main__":
    main()
