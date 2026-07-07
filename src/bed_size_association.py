"""
Association analysis of bed-size stratum x policy-choice category.

For 10 domains (Q1, Q2, Q4-Q11):
- Pearson chi-square test of independence (raw p-values) and Benjamini-Hochberg
  adjusted p-values.
- Adjusted p follows the BH procedure controlling the false discovery rate (FDR)
  at 0.05. A result is significant when adjusted p <= BH_FDR_ALPHA (default 0.05).

Q3 is multi-select and does not satisfy the assumptions of the test of
independence, so it is excluded from the analysis.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from src.config import (
    MAPPING_CSV_PATH,
    OUTPUT_DIR,
    SINGLE_SELECT_QUESTIONS,
    SURVEY_CSV_PATH,
)
from src.data_loader import (
    build_response_mapper,
    load_mapping,
    load_survey,
    ordered_labels_for_question,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
# Keep the bed-size category definition identical to src/plot_bar.py and
# src/nonresponse_bias.py.
BED_BINS: list[float] = [-np.inf, 200, 400, 600, 1000, np.inf]
BED_LABELS: list[str] = ["<200", "200-399", "400-599", "600-999", ">=1000"]

# Upper bound of the false discovery rate controlled by BH (threshold compared
# with adjusted p). Matches "FDR 0.05" in the main text and Appendix.
BH_FDR_ALPHA: float = 0.05

# Q3 is multi-select (multiple choices allowed); its rows are not mutually
# exclusive, so it is excluded.
EXCLUDED_QUESTIONS: set[str] = {"Q3"}


# ---------------------------------------------------------------------------
# Path dataclass
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class BedSizeAssociationPaths:
    """Bundle the input/output paths for the bed-size association analysis."""

    survey_csv_path: Path
    mapping_csv_path: Path
    analysis_output_root: Path

    @classmethod
    def default(cls) -> "BedSizeAssociationPaths":
        """Return the project default paths."""
        return cls(
            survey_csv_path=SURVEY_CSV_PATH,
            mapping_csv_path=MAPPING_CSV_PATH,
            analysis_output_root=OUTPUT_DIR / "analysis",
        )


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ChiSquareResult:
    """Result of a chi-square test."""

    q_number: str
    domain_label: str
    n_observations: int
    n_rows: int
    n_cols: int
    dof: int
    chi2: float
    p_value: float
    expected_lt5_count: int
    expected_lt5_ratio: float
    smallest_expected: float


# ---------------------------------------------------------------------------
# Preprocessing
# ---------------------------------------------------------------------------
def attach_bed_category(df_survey: pd.DataFrame) -> pd.DataFrame:
    """Add a bed_category column to the survey DataFrame (rows with missing bed count are dropped)."""
    out = df_survey.copy()
    out["number_of_beds"] = pd.to_numeric(out["number_of_beds"], errors="coerce")
    out = out.dropna(subset=["number_of_beds"])
    out["bed_category"] = pd.cut(
        out["number_of_beds"],
        bins=BED_BINS,
        labels=BED_LABELS,
        right=False,
        include_lowest=True,
    ).astype("object")
    out = out.dropna(subset=["bed_category"])
    return out


def build_question_crosstab(
    df_survey: pd.DataFrame,
    df_mapping: pd.DataFrame,
    q_num: str,
) -> pd.DataFrame | None:
    """Return a bed_category x q_label crosstab for question q_num.

    Returns None if the target column is missing or there are no valid responses.
    Also returns None when responses fall in a single category (0 degrees of freedom).
    """
    column_name = SINGLE_SELECT_QUESTIONS.get(q_num)
    if column_name is None or column_name not in df_survey.columns:
        return None
    if "bed_category" not in df_survey.columns:
        return None

    df = df_survey[["bed_category", column_name]].copy()
    df = df.dropna(subset=[column_name])
    if df.empty:
        return None

    mapper = build_response_mapper(df_mapping, q_num)
    df["q_label"] = df[column_name].map(mapper).fillna(df[column_name])

    labels = ordered_labels_for_question(df_mapping, q_num)
    if not labels:
        labels = sorted(df["q_label"].astype(str).unique().tolist())

    crosstab = pd.crosstab(df["bed_category"], df["q_label"]).reindex(
        index=BED_LABELS,
        columns=labels,
        fill_value=0,
    )
    # Drop all-zero rows/columns to keep effective degrees of freedom.
    crosstab = crosstab.loc[crosstab.sum(axis=1) > 0]
    crosstab = crosstab.loc[:, crosstab.sum(axis=0) > 0]
    if crosstab.shape[0] < 2 or crosstab.shape[1] < 2:
        return None
    return crosstab


# ---------------------------------------------------------------------------
# Chi-square test
# ---------------------------------------------------------------------------
def compute_chi_square(
    crosstab: pd.DataFrame,
    *,
    q_number: str,
    domain_label: str,
) -> ChiSquareResult:
    """Return the chi-square test of independence result as a ChiSquareResult."""
    chi2, p_value, dof, expected = stats.chi2_contingency(crosstab.values)
    n_total = int(crosstab.values.sum())
    n_cells = int(expected.size)
    n_lt5 = int((expected < 5).sum())
    return ChiSquareResult(
        q_number=q_number,
        domain_label=domain_label,
        n_observations=n_total,
        n_rows=int(crosstab.shape[0]),
        n_cols=int(crosstab.shape[1]),
        dof=int(dof),
        chi2=float(chi2),
        p_value=float(p_value),
        expected_lt5_count=n_lt5,
        expected_lt5_ratio=(float(n_lt5 / n_cells) if n_cells else float("nan")),
        smallest_expected=(float(expected.min()) if expected.size else float("nan")),
    )


def adjust_pvalues_bh(pvalues: list[float] | np.ndarray) -> list[float]:
    """Return Benjamini-Hochberg adjusted p-values (matches R's p.adjust(method="BH")).

    Significance is judged by comparing adjusted p with the module constant
    BH_FDR_ALPHA (default 0.05).
    """
    arr = np.asarray(pvalues, dtype=float)
    n = arr.size
    if n == 0:
        return []
    order = np.argsort(arr, kind="mergesort")
    ranks = np.arange(1, n + 1, dtype=float)
    sorted_p = arr[order]
    adj_sorted = sorted_p * n / ranks
    # Take the cumulative minimum from the end to enforce monotonicity, then clip at 1.0.
    adj_sorted = np.minimum.accumulate(adj_sorted[::-1])[::-1]
    adj_sorted = np.minimum(adj_sorted, 1.0)
    out = np.empty(n, dtype=float)
    out[order] = adj_sorted
    return out.tolist()


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def _iter_target_questions() -> list[str]:
    """Return the target question numbers in Q1, Q2, Q4, Q5, ... order."""
    return [q for q in SINGLE_SELECT_QUESTIONS if q not in EXCLUDED_QUESTIONS]


def _build_chi_square_summary_df(
    results: list[ChiSquareResult],
    bh_pvalues: list[float],
    *,
    alpha: float = BH_FDR_ALPHA,
) -> pd.DataFrame:
    """Combine the list of ChiSquareResult and BH-adjusted values into a single DataFrame."""
    rows: list[dict[str, object]] = []
    for res, bh_p in zip(results, bh_pvalues):
        rows.append(
            {
                "question_number": res.q_number,
                "domain_label": res.domain_label,
                "n_observations": res.n_observations,
                "n_rows": res.n_rows,
                "n_cols": res.n_cols,
                "dof": res.dof,
                "chi2": round(res.chi2, 4),
                "raw_p_value": round(res.p_value, 4),
                "bh_adjusted_p_value": round(float(bh_p), 4),
                "expected_lt5_count": res.expected_lt5_count,
                "expected_lt5_ratio": round(res.expected_lt5_ratio, 3),
                "smallest_expected": round(res.smallest_expected, 3),
                "significant_after_bh": bool(bh_p < alpha),
            }
        )
    return pd.DataFrame(rows)


def _save_crosstabs(
    crosstabs: dict[str, pd.DataFrame],
    output_dir: Path,
) -> Path:
    """Save each question's crosstab as a group of CSV files and return the output directory."""
    crosstab_dir = output_dir / "bed_size_crosstabs"
    crosstab_dir.mkdir(parents=True, exist_ok=True)
    for q_num, ct in crosstabs.items():
        ct.to_csv(
            crosstab_dir / f"{q_num}_crosstab.csv",
            index=True,
            encoding="utf-8-sig",
        )
    return crosstab_dir


def _build_analysis_notes(
    results: list[ChiSquareResult],
    bh_pvalues: list[float],
) -> str:
    """Return the analysis notes (method, threshold, exclusion reasons) as a string."""
    n_tests = len(results)
    n_significant = sum(1 for p in bh_pvalues if p < BH_FDR_ALPHA)
    return (
        "Bed-size association analysis (chi-square + BH-FDR)\n"
        "---------------------------------------------------\n"
        f"Number of single-select domains tested: {n_tests}\n"
        f"Excluded questions (multi-select): {sorted(EXCLUDED_QUESTIONS)}\n"
        f"Significant after BH (FDR controlled at {BH_FDR_ALPHA}): {n_significant}\n\n"
        "Notes:\n"
        "- Bed-size strata follow the JANIS public reporting classification "
        "(<200, 200-399, 400-599, 600-999, >=1000).\n"
        "- Q3 is excluded because it is a multi-select question; the chi-square "
        "test of independence assumes mutually exclusive response categories.\n"
        "- Bed-size subgroup analyses are exploratory; Benjamini-Hochberg FDR "
        "adjustment is applied across the tested single-select domains to control "
        f"the false discovery rate at {BH_FDR_ALPHA}.\n"
    )


def run_bed_size_association_analysis(
    *,
    paths: BedSizeAssociationPaths | None = None,
    timestamp: datetime | None = None,
) -> dict[str, Path]:
    """Run the bed-size association analysis and return the generated file paths as a dict."""
    selected_paths = paths or BedSizeAssociationPaths.default()
    ts = timestamp or datetime.now()
    analysis_output_dir = (
        selected_paths.analysis_output_root
        / ts.strftime("%Y%m%d_%H%M%S")
        / "bed_size_association"
    )
    analysis_output_dir.mkdir(parents=True, exist_ok=True)

    df_survey = load_survey()
    df_mapping = load_mapping()
    df_survey = attach_bed_category(df_survey)

    crosstabs: dict[str, pd.DataFrame] = {}
    results: list[ChiSquareResult] = []
    skipped: list[tuple[str, str]] = []
    for q_num in _iter_target_questions():
        domain_label = SINGLE_SELECT_QUESTIONS[q_num]
        ct = build_question_crosstab(df_survey, df_mapping, q_num)
        if ct is None:
            skipped.append((q_num, "no valid crosstab (missing column or empty)"))
            continue
        crosstabs[q_num] = ct
        results.append(
            compute_chi_square(ct, q_number=q_num, domain_label=domain_label)
        )

    raw_pvalues = [res.p_value for res in results]
    bh_pvalues = adjust_pvalues_bh(raw_pvalues)
    summary_df = _build_chi_square_summary_df(results, bh_pvalues)

    summary_path = analysis_output_dir / "bed_size_chi2_summary.csv"
    notes_path = analysis_output_dir / "analysis_notes.txt"

    summary_df.to_csv(summary_path, index=False, encoding="utf-8-sig")
    crosstab_dir = _save_crosstabs(crosstabs, analysis_output_dir)
    notes_text = _build_analysis_notes(results, bh_pvalues)
    if skipped:
        skipped_lines = "\n".join(f"- {q}: {reason}" for q, reason in skipped)
        notes_text += "\nSkipped questions:\n" + skipped_lines + "\n"
    notes_path.write_text(notes_text, encoding="utf-8")

    return {
        "analysis_output_dir": analysis_output_dir,
        "chi_square_summary": summary_path,
        "crosstabs_dir": crosstab_dir,
        "analysis_notes": notes_path,
    }
