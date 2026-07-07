"""
Generate the non-response bias assessment (descriptive statistics + SMD; no hypothesis test).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import warnings

import numpy as np
import pandas as pd

from src.config import (
    DATA_ANONYMIZED_DIR,
    FACILITY_LIST_CSV_PATH,
    OUTPUT_DIR,
    RESPONSE_LIST_CSV_PATH,
    SURVEY_CSV_PATH,
)
from src.data_loader import (
    JANIS_REGION_ORDER,
    PREFECTURE_TO_JANIS_REGION,
    normalize_prefecture_name,
)

OUTPUT_COLUMNS: list[str] = [
    "medical_institution_code",
    "responded",
    "prefecture",
    "region",
    "number_of_beds",
    "bed_category",
    "missing_region",
    "missing_beds",
]

BED_BINS: list[float] = [-np.inf, 200, 400, 600, 1000, np.inf]
BED_LABELS: list[str] = ["<200", "200-399", "400-599", "600-999", ">=1000"]


@dataclass(frozen=True)
class NonResponseBiasPaths:
    """Input/output paths used by the non-response bias analysis."""

    sent_list_excel_path: Path
    sent_list_csv_path: Path
    response_list_csv_path: Path
    survey_csv_path: Path
    processed_output_path: Path
    analysis_output_root: Path

    @classmethod
    def default(cls) -> NonResponseBiasPaths:
        """Return the project default paths."""
        return cls(
            sent_list_excel_path=(
                DATA_ANONYMIZED_DIR / "raw" / "20241119_sent_facility_list.xlsx"
            ),
            sent_list_csv_path=FACILITY_LIST_CSV_PATH,
            response_list_csv_path=RESPONSE_LIST_CSV_PATH,
            survey_csv_path=SURVEY_CSV_PATH,
            processed_output_path=(
                DATA_ANONYMIZED_DIR / "processed" / "sent_facility_list.csv"
            ),
            analysis_output_root=OUTPUT_DIR / "analysis",
        )


def _pick_column(
    df: pd.DataFrame,
    candidates: list[str],
    fallback_index: int | None = None,
    required: bool = True,
) -> str:
    """Select a column by candidate name first, falling back to a positional index."""
    for candidate in candidates:
        if candidate in df.columns:
            return candidate
    if fallback_index is not None and fallback_index < len(df.columns):
        return str(df.columns[fallback_index])
    if not required:
        return ""
    raise KeyError(f"No matching column found: candidates={candidates}")


def _try_read_sent_list(paths: NonResponseBiasPaths) -> pd.DataFrame:
    """Read the sent-facility list, preferring Excel and falling back to CSV on failure."""
    if paths.sent_list_excel_path.exists():
        try:
            return pd.read_excel(paths.sent_list_excel_path)
        except ImportError:
            warnings.warn(
                "openpyxl is not installed; skipping Excel read and falling back to CSV.",
                stacklevel=2,
            )
    return pd.read_csv(paths.sent_list_csv_path, encoding="utf-8-sig")


def _build_facility_bed_lookup(paths: NonResponseBiasPaths) -> pd.DataFrame:
    """Build a lookup table of bed counts and prefectures from the facility-info CSV."""
    facility_df = pd.read_csv(paths.sent_list_csv_path, encoding="utf-8-sig")
    facility_code_col = _pick_column(
        facility_df,
        candidates=["medical_institution_code"],
        fallback_index=1,
    )
    facility_pref_col = _pick_column(
        facility_df,
        candidates=["prefecture"],
        fallback_index=4,
    )
    facility_bed_col = _pick_column(
        facility_df,
        candidates=["number_of_beds"],
        fallback_index=5,
        required=False,
    )

    keep_cols = [facility_code_col, facility_pref_col]
    if facility_bed_col:
        keep_cols.append(facility_bed_col)
    facility_base = facility_df[keep_cols].copy()
    if facility_bed_col:
        facility_base.columns = [
            "medical_institution_code",
            "facility_prefecture",
            "facility_number_of_beds",
        ]
    else:
        facility_base.columns = ["medical_institution_code", "facility_prefecture"]
        facility_base["facility_number_of_beds"] = np.nan

    facility_base["medical_institution_code"] = (
        facility_base["medical_institution_code"].astype(str).str.strip()
    )
    facility_base["facility_prefecture"] = (
        facility_base["facility_prefecture"].fillna("").astype(str).str.strip()
    )
    facility_base["facility_number_of_beds"] = pd.to_numeric(
        facility_base["facility_number_of_beds"], errors="coerce"
    )
    facility_base = facility_base.drop_duplicates(subset=["medical_institution_code"])
    return facility_base


def _standardize_response_frame(paths: NonResponseBiasPaths) -> pd.DataFrame:
    """Match the sent-facility list with the response list and return a standardized frame."""
    sent_df = _try_read_sent_list(paths)
    response_df = pd.read_csv(paths.response_list_csv_path, encoding="utf-8-sig")
    survey_df = pd.read_csv(paths.survey_csv_path, encoding="utf-8-sig")

    sent_code_col = _pick_column(
        sent_df,
        candidates=["medical_institution_code"],
        fallback_index=1,
    )
    sent_pref_col = _pick_column(
        sent_df,
        candidates=["prefecture"],
        fallback_index=4,
    )
    sent_bed_col = _pick_column(
        sent_df,
        candidates=["number_of_beds"],
        fallback_index=5,
        required=False,
    )
    response_code_col = _pick_column(
        response_df,
        candidates=["medical_institution_code"],
        fallback_index=0,
    )
    response_region_col = _pick_column(
        response_df,
        candidates=["region", "Region"],
        fallback_index=4,
    )

    sent_keep_cols = [sent_code_col, sent_pref_col]
    if sent_bed_col:
        sent_keep_cols.append(sent_bed_col)

    sent_base = sent_df[sent_keep_cols].copy()
    if sent_bed_col:
        sent_base.columns = ["medical_institution_code", "prefecture", "sent_number_of_beds"]
    else:
        sent_base.columns = ["medical_institution_code", "prefecture"]
        sent_base["sent_number_of_beds"] = np.nan

    sent_base["medical_institution_code"] = (
        sent_base["medical_institution_code"].astype(str).str.strip()
    )
    sent_base["prefecture"] = sent_base["prefecture"].fillna("").astype(str).str.strip()
    sent_base["sent_number_of_beds"] = pd.to_numeric(
        sent_base["sent_number_of_beds"], errors="coerce"
    )

    response_codes = (
        response_df[response_code_col].dropna().astype(str).str.strip().drop_duplicates()
    )
    sent_base["responded"] = sent_base["medical_institution_code"].isin(response_codes).astype(
        int
    )

    survey_bed_df = survey_df[["medical_institution_code", "number_of_beds"]].copy()
    survey_bed_df["medical_institution_code"] = (
        survey_bed_df["medical_institution_code"].astype(str).str.strip()
    )
    survey_bed_df["number_of_beds"] = pd.to_numeric(
        survey_bed_df["number_of_beds"], errors="coerce"
    )
    survey_bed_df = survey_bed_df.rename(columns={"number_of_beds": "survey_number_of_beds"})
    survey_bed_df = survey_bed_df.drop_duplicates(subset=["medical_institution_code"])

    frame = sent_base.merge(
        survey_bed_df,
        on="medical_institution_code",
        how="left",
        validate="one_to_one",
    )
    facility_base = _build_facility_bed_lookup(paths)
    frame = frame.merge(
        facility_base,
        on="medical_institution_code",
        how="left",
        validate="one_to_one",
    )
    frame["prefecture"] = frame["prefecture"].where(
        frame["prefecture"].astype(str).str.strip() != "",
        frame["facility_prefecture"],
    )
    frame["number_of_beds"] = frame["sent_number_of_beds"].where(
        frame["sent_number_of_beds"].notna(), frame["facility_number_of_beds"]
    )
    frame["number_of_beds"] = frame["number_of_beds"].where(
        frame["number_of_beds"].notna(), frame["survey_number_of_beds"]
    )
    frame = frame.drop(
        columns=[
            "sent_number_of_beds",
            "facility_number_of_beds",
            "survey_number_of_beds",
            "facility_prefecture",
        ]
    )

    pref_norm = frame["prefecture"].map(normalize_prefecture_name)
    frame["region"] = pref_norm.map(PREFECTURE_TO_JANIS_REGION)

    response_region_df = response_df[[response_code_col, response_region_col]].copy()
    response_region_df.columns = ["medical_institution_code", "response_region"]
    response_region_df["medical_institution_code"] = (
        response_region_df["medical_institution_code"].astype(str).str.strip()
    )
    response_region_df = response_region_df.drop_duplicates(subset=["medical_institution_code"])

    frame = frame.merge(
        response_region_df,
        on="medical_institution_code",
        how="left",
        validate="one_to_one",
    )
    frame["region"] = frame["region"].fillna(frame["response_region"])
    frame = frame.drop(columns=["response_region"])

    frame["bed_category"] = pd.cut(
        frame["number_of_beds"],
        bins=BED_BINS,
        labels=BED_LABELS,
        right=False,
        include_lowest=True,
    ).astype("object")
    frame["bed_category"] = frame["bed_category"].where(
        frame["bed_category"].notna(), "Missing"
    )
    frame["missing_region"] = frame["region"].isna().astype(int)
    frame["missing_beds"] = frame["number_of_beds"].isna().astype(int)

    return frame[OUTPUT_COLUMNS].copy()


def _safe_pct(numerator: pd.Series, denominator: int | pd.Series) -> pd.Series:
    """Return a percentage while avoiding division by zero."""
    if isinstance(denominator, pd.Series):
        aligned_denominator = denominator.reindex(numerator.index).astype(float)
        values = np.where(
            aligned_denominator > 0,
            numerator.astype(float) / aligned_denominator * 100.0,
            0.0,
        )
        return pd.Series(values, index=numerator.index, dtype=float)

    if denominator <= 0:
        return pd.Series(np.zeros(len(numerator)), index=numerator.index, dtype=float)
    return numerator.astype(float) / float(denominator) * 100.0


def _build_region_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Build descriptive statistics of responders/non-responders by region."""
    region_series = frame["region"].fillna("Unknown")
    ctab = pd.crosstab(region_series, frame["responded"])
    n_non = ctab.get(0, pd.Series(dtype=float)).reindex(ctab.index, fill_value=0).astype(int)
    n_resp = ctab.get(1, pd.Series(dtype=float)).reindex(ctab.index, fill_value=0).astype(int)

    total_resp = int((frame["responded"] == 1).sum())
    total_non = int((frame["responded"] == 0).sum())
    n_total = n_non + n_resp

    summary = pd.DataFrame(
        {
            "region": ctab.index.astype(str),
            "n_total": n_total.values,
            "n_responded": n_resp.values,
            "n_non_responded": n_non.values,
            "response_rate_pct": np.round(_safe_pct(n_resp, n_total).values, 1),
            "share_among_responded_pct": np.round(_safe_pct(n_resp, total_resp).values, 1),
            "share_among_non_responded_pct": np.round(_safe_pct(n_non, total_non).values, 1),
        }
    )
    summary["share_diff_pct_point"] = np.round(
        summary["share_among_responded_pct"] - summary["share_among_non_responded_pct"],
        1,
    )

    order = [*JANIS_REGION_ORDER, "Unknown"]
    summary["__order__"] = summary["region"].map(
        {label: idx for idx, label in enumerate(order)}
    )
    summary["__order__"] = summary["__order__"].fillna(len(order) + 1)
    summary = summary.sort_values(["__order__", "region"]).drop(columns=["__order__"])
    return summary.reset_index(drop=True)


def _build_bed_category_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Build descriptive statistics of responders/non-responders by bed-size category."""
    ctab = pd.crosstab(frame["bed_category"], frame["responded"])
    n_non = ctab.get(0, pd.Series(dtype=float)).reindex(ctab.index, fill_value=0).astype(int)
    n_resp = ctab.get(1, pd.Series(dtype=float)).reindex(ctab.index, fill_value=0).astype(int)

    total_resp = int((frame["responded"] == 1).sum())
    total_non = int((frame["responded"] == 0).sum())
    n_total = n_non + n_resp

    summary = pd.DataFrame(
        {
            "bed_category": ctab.index.astype(str),
            "n_total": n_total.values,
            "n_responded": n_resp.values,
            "n_non_responded": n_non.values,
            "response_rate_pct": np.round(_safe_pct(n_resp, n_total).values, 1),
            "share_among_responded_pct": np.round(_safe_pct(n_resp, total_resp).values, 1),
            "share_among_non_responded_pct": np.round(_safe_pct(n_non, total_non).values, 1),
        }
    )
    summary["share_diff_pct_point"] = np.round(
        summary["share_among_responded_pct"] - summary["share_among_non_responded_pct"],
        1,
    )

    order = [*BED_LABELS, "Missing"]
    summary["__order__"] = summary["bed_category"].map(
        {label: idx for idx, label in enumerate(order)}
    )
    summary["__order__"] = summary["__order__"].fillna(len(order) + 1)
    summary = summary.sort_values(["__order__", "bed_category"]).drop(columns=["__order__"])
    return summary.reset_index(drop=True)


def _build_bed_descriptives(frame: pd.DataFrame) -> pd.DataFrame:
    """Build descriptive statistics of bed counts by response status."""
    rows: list[dict[str, float | int | str]] = []
    for responded_flag, label in [(1, "responded"), (0, "non_responded")]:
        subset = frame.loc[frame["responded"] == responded_flag, "number_of_beds"].dropna()
        if subset.empty:
            rows.append(
                {
                    "response_status": label,
                    "n_non_missing": 0,
                    "mean": np.nan,
                    "sd": np.nan,
                    "median": np.nan,
                    "q1": np.nan,
                    "q3": np.nan,
                    "min": np.nan,
                    "max": np.nan,
                }
            )
            continue

        rows.append(
            {
                "response_status": label,
                "n_non_missing": int(subset.size),
                "mean": float(subset.mean()),
                "sd": float(subset.std(ddof=1)),
                "median": float(subset.median()),
                "q1": float(subset.quantile(0.25)),
                "q3": float(subset.quantile(0.75)),
                "min": float(subset.min()),
                "max": float(subset.max()),
            }
        )
    return pd.DataFrame(rows).round(3)


def _smd_continuous(frame: pd.DataFrame, column: str) -> float:
    """Return the SMD for a continuous variable."""
    group_resp = frame.loc[frame["responded"] == 1, column].dropna().astype(float)
    group_non = frame.loc[frame["responded"] == 0, column].dropna().astype(float)
    if group_resp.empty or group_non.empty:
        return np.nan

    mean_diff = float(group_resp.mean() - group_non.mean())
    var_resp = float(group_resp.var(ddof=1))
    var_non = float(group_non.var(ddof=1))
    pooled_sd = float(np.sqrt((var_resp + var_non) / 2.0))
    if pooled_sd == 0:
        return 0.0
    return mean_diff / pooled_sd


def _smd_interpretation(abs_smd: float) -> str:
    """Return the interpretation category for an SMD."""
    if np.isnan(abs_smd):
        return "not_estimable"
    if abs_smd < 0.1:
        return "negligible(<0.1)"
    if abs_smd <= 0.2:
        return "small(0.1-0.2)"
    return "meaningful(>0.2)"


def _smd_categorical_rows(frame: pd.DataFrame, column: str) -> list[dict[str, float | str]]:
    """Return SMD rows for a categorical column (per level + max_abs)."""
    level_df = frame[[column, "responded"]].copy()
    level_df[column] = level_df[column].fillna("Unknown").astype(str)

    levels = sorted(level_df[column].unique().tolist())
    n_resp = int((level_df["responded"] == 1).sum())
    n_non = int((level_df["responded"] == 0).sum())
    rows: list[dict[str, float | str]] = []
    abs_values: list[float] = []

    for level in levels:
        p_resp = float(
            ((level_df[column] == level) & (level_df["responded"] == 1)).sum() / max(n_resp, 1)
        )
        p_non = float(
            ((level_df[column] == level) & (level_df["responded"] == 0)).sum() / max(n_non, 1)
        )
        denom = float(np.sqrt((p_resp * (1.0 - p_resp) + p_non * (1.0 - p_non)) / 2.0))
        smd_value = 0.0 if denom == 0 else (p_resp - p_non) / denom
        abs_smd = abs(smd_value)
        abs_values.append(abs_smd)
        rows.append(
            {
                "variable": column,
                "variable_type": "categorical",
                "level": level,
                "smd": round(float(smd_value), 6),
                "abs_smd": round(float(abs_smd), 6),
                "max_abs_smd": np.nan,
                "interpretation": _smd_interpretation(abs_smd),
            }
        )

    max_abs_smd = float(max(abs_values)) if abs_values else np.nan
    rows.append(
        {
            "variable": column,
            "variable_type": "categorical",
            "level": "__max_abs__",
            "smd": np.nan,
            "abs_smd": np.nan,
            "max_abs_smd": round(max_abs_smd, 6) if not np.isnan(max_abs_smd) else np.nan,
            "interpretation": _smd_interpretation(max_abs_smd),
        }
    )
    return rows


def _build_smd_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Build the SMD summary table."""
    bed_smd = _smd_continuous(frame, "number_of_beds")
    rows: list[dict[str, float | str]] = [
        {
            "variable": "number_of_beds",
            "variable_type": "continuous",
            "level": "__overall__",
            "smd": round(float(bed_smd), 6) if not np.isnan(bed_smd) else np.nan,
            "abs_smd": round(abs(float(bed_smd)), 6) if not np.isnan(bed_smd) else np.nan,
            "max_abs_smd": np.nan,
            "interpretation": _smd_interpretation(abs(float(bed_smd)))
            if not np.isnan(bed_smd)
            else "not_estimable",
        }
    ]
    rows.extend(_smd_categorical_rows(frame, "region"))
    rows.extend(_smd_categorical_rows(frame, "bed_category"))
    return pd.DataFrame(rows)


def _analysis_notes(frame: pd.DataFrame) -> str:
    """Return the analysis notes as a string."""
    n_total = int(len(frame))
    n_resp = int((frame["responded"] == 1).sum())
    response_rate = n_resp / n_total * 100.0 if n_total > 0 else 0.0
    missing_region = int(frame["missing_region"].sum())
    missing_beds = int(frame["missing_beds"].sum())
    return (
        "Non-response bias analysis (descriptive + SMD only)\n"
        "--------------------------------------------------\n"
        f"Total facilities: {n_total}\n"
        f"Responded facilities: {n_resp}\n"
        f"Response rate: {response_rate:.0f}%\n"
        f"Missing region count: {missing_region}\n"
        f"Missing bed count: {missing_beds}\n\n"
        "SMD interpretation threshold:\n"
        "- abs(SMD) < 0.1: negligible imbalance\n"
        "- 0.1 <= abs(SMD) <= 0.2: small imbalance\n"
        "- abs(SMD) > 0.2: meaningful imbalance\n\n"
        "No hypothesis test or p-value is used in this report.\n"
    )


def run_nonresponse_bias_analysis(
    *,
    paths: NonResponseBiasPaths | None = None,
    timestamp: datetime | None = None,
) -> dict[str, Path]:
    """Run the non-response bias analysis and return the generated file paths."""
    selected_paths = paths or NonResponseBiasPaths.default()
    ts = timestamp or datetime.now()
    analysis_output_dir = selected_paths.analysis_output_root / ts.strftime("%Y%m%d_%H%M%S")
    analysis_output_dir.mkdir(parents=True, exist_ok=True)
    selected_paths.processed_output_path.parent.mkdir(parents=True, exist_ok=True)

    frame = _standardize_response_frame(selected_paths)
    region_summary = _build_region_summary(frame)
    bed_category_summary = _build_bed_category_summary(frame)
    bed_descriptives = _build_bed_descriptives(frame)
    smd_summary = _build_smd_summary(frame)
    notes_text = _analysis_notes(frame)

    frame.to_csv(selected_paths.processed_output_path, index=False, encoding="utf-8-sig")

    region_path = analysis_output_dir / "response_status_summary_by_region.csv"
    bed_cat_path = analysis_output_dir / "response_status_summary_by_bed_category.csv"
    bed_desc_path = analysis_output_dir / "response_status_bed_descriptives.csv"
    smd_path = analysis_output_dir / "smd_summary.csv"
    notes_path = analysis_output_dir / "analysis_notes.txt"

    region_summary.to_csv(region_path, index=False, encoding="utf-8-sig")
    bed_category_summary.to_csv(bed_cat_path, index=False, encoding="utf-8-sig")
    bed_descriptives.to_csv(bed_desc_path, index=False, encoding="utf-8-sig")
    smd_summary.to_csv(smd_path, index=False, encoding="utf-8-sig")
    notes_path.write_text(notes_text, encoding="utf-8")

    return {
        "processed_frame": selected_paths.processed_output_path,
        "analysis_output_dir": analysis_output_dir,
        "region_summary": region_path,
        "bed_category_summary": bed_cat_path,
        "bed_descriptives": bed_desc_path,
        "smd_summary": smd_path,
        "analysis_notes": notes_path,
    }
