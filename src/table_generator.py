"""
Generate summary tables (CSV) for all survey questions.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import (
    FACILITY_LIST_CSV_PATH,
    MULTI_SELECT_CHOICE_MAP,
    MULTI_SELECT_COLUMN,
    MULTI_SELECT_QUESTION_NUM,
    RESPONSE_LIST_CSV_PATH,
    SINGLE_SELECT_QUESTIONS,
)
from src.data_loader import (
    JANIS_REGION_ORDER,
    PREFECTURE_TO_JANIS_REGION,
    build_response_mapper,
    normalize_prefecture_name,
    ordered_labels_for_question,
)


def _normalized_prefecture_series(df: pd.DataFrame) -> pd.Series:
    """Return a normalized (English canonical) prefecture series from the DataFrame."""
    if "prefecture" not in df.columns:
        return pd.Series(dtype="object")
    series = df["prefecture"].dropna().astype(str).map(normalize_prefecture_name)
    return series[series != ""]


def _build_janis_region_counts(resp_df: pd.DataFrame) -> dict[str, int]:
    """Count responding facilities in the JANIS 7 regions from the prefecture column."""
    counts: dict[str, int] = {region: 0 for region in JANIS_REGION_ORDER}
    pref_series = _normalized_prefecture_series(resp_df)
    if pref_series.empty:
        return counts

    mapped = pref_series.map(PREFECTURE_TO_JANIS_REGION)
    unknown_prefs = sorted(set(pref_series[mapped.isna()].tolist()))
    if unknown_prefs:
        print(
            "  Warning: prefectures not mapped to JANIS regions: "
            + ", ".join(unknown_prefs)
        )

    for region_name, n in mapped.value_counts().to_dict().items():
        if region_name in counts:
            counts[region_name] = int(n)
    return counts


def _build_single_select_table(
    df_survey: pd.DataFrame,
    df_mapping: pd.DataFrame,
    question_number: str,
    column_name: str,
) -> pd.DataFrame:
    """Build a frequency table for a single-select question."""
    counts = df_survey[column_name].value_counts()
    total = counts.sum()

    mapper = build_response_mapper(df_mapping, question_number)
    counts.index = counts.index.map(mapper)

    labels = ordered_labels_for_question(df_mapping, question_number)
    counts = counts.reindex(labels).dropna().astype(int)

    pcts = (counts / total * 100).round(1)

    return pd.DataFrame(
        {
            "Response": counts.index,
            "Count": counts.values,
            "Percentage": pcts.values,
        }
    )


def _build_multi_select_table(
    df_survey: pd.DataFrame,
) -> pd.DataFrame:
    """Build a frequency table for the multi-select question (Q3)."""
    if MULTI_SELECT_COLUMN not in df_survey.columns:
        return pd.DataFrame(columns=["Response", "Count", "Percentage"])
    raw_col = df_survey[MULTI_SELECT_COLUMN].dropna().astype(str)
    total = len(raw_col)

    rows = []
    for code, label in sorted(MULTI_SELECT_CHOICE_MAP.items()):
        count = raw_col.str.contains(rf"(?:^|;){code}(?:;|$)").sum()
        pct = round(count / total * 100, 1) if total > 0 else 0.0
        rows.append({"Response": label, "Count": int(count), "Percentage": pct})

    return pd.DataFrame(rows)


def _format_n_pct(count: int, total: int) -> str:
    """Return the display string for a count and its percentage."""
    pct = (count / total * 100) if total > 0 else 0.0
    return f"{count}/{total} ({pct:.1f}%)"


def _single_select_count_map(
    df_survey: pd.DataFrame,
    df_mapping: pd.DataFrame,
    q_num: str,
    col_name: str,
) -> dict[str, int]:
    """Return a label -> count dict for a single-select question."""
    if col_name not in df_survey.columns:
        return {}
    df_table = _build_single_select_table(df_survey, df_mapping, q_num, col_name)
    return {str(row["Response"]): int(row["Count"]) for _, row in df_table.iterrows()}


def _find_count_by_keyword(
    count_map: dict[str, int], keyword: str, *, exclude_keyword: str | None = None
) -> int:
    """Get a count by partial label match."""
    for label, count in count_map.items():
        if keyword in label and (
            exclude_keyword is None or exclude_keyword not in label
        ):
            return count
    return 0


def generate_table1_summary(
    df_survey: pd.DataFrame,
    df_mapping: pd.DataFrame,
) -> pd.DataFrame:
    """Generate the Table 1-equivalent summary table for the abstract."""
    n_total = len(df_survey)

    q1_map = _single_select_count_map(
        df_survey, df_mapping, "Q1", SINGLE_SELECT_QUESTIONS["Q1"]
    )
    q2_map = _single_select_count_map(
        df_survey, df_mapping, "Q2", SINGLE_SELECT_QUESTIONS["Q2"]
    )
    q5_map = _single_select_count_map(
        df_survey, df_mapping, "Q5", SINGLE_SELECT_QUESTIONS["Q5"]
    )
    q6_map = _single_select_count_map(
        df_survey, df_mapping, "Q6", SINGLE_SELECT_QUESTIONS["Q6"]
    )
    q7_map = _single_select_count_map(
        df_survey, df_mapping, "Q7", SINGLE_SELECT_QUESTIONS["Q7"]
    )
    q8_map = _single_select_count_map(
        df_survey, df_mapping, "Q8", SINGLE_SELECT_QUESTIONS["Q8"]
    )
    q9_map = _single_select_count_map(
        df_survey, df_mapping, "Q9", SINGLE_SELECT_QUESTIONS["Q9"]
    )
    q10_map = _single_select_count_map(
        df_survey, df_mapping, "Q10", SINGLE_SELECT_QUESTIONS["Q10"]
    )
    q11_map = _single_select_count_map(
        df_survey, df_mapping, "Q11", SINGLE_SELECT_QUESTIONS["Q11"]
    )
    q3_df = _build_multi_select_table(df_survey)
    q3_lab_count = int(
        q3_df.loc[
            q3_df["Response"]
            .astype(str)
            .str.contains(
                "Laboratory-driven notifications|Lab-based notifications", regex=True
            ),
            "Count",
        ].sum()
    )

    q5_cp_wo_iso = _find_count_by_keyword(
        q5_map, "no single-room isolation, no cohorting"
    )
    q5_single_room = _find_count_by_keyword(
        q5_map,
        "with single-room isolation",
        exclude_keyword="no single-room isolation",
    )
    q5_risk = _find_count_by_keyword(q5_map, "Risk-stratified approach")
    q5_standard_only = _find_count_by_keyword(q5_map, "Standard Precautions only")
    q8_clearance = _find_count_by_keyword(q8_map, "Microbiological clearance")
    q8_fixed_6m = _find_count_by_keyword(q8_map, "6 months")

    rows = [
        {
            "Domain": "Surveillance Infrastructure",
            "Metric": "Confirmed ESBL definition (Q1)",
            "Result": _format_n_pct(
                _find_count_by_keyword(q1_map, "Confirmed ESBL-producers"), n_total
            ),
            "Note": "Case-definition standardization",
        },
        {
            "Domain": "Surveillance Infrastructure",
            "Metric": "Lab-based notifications (Q3)",
            "Result": _format_n_pct(q3_lab_count, n_total),
            "Note": "Primary data source (where detection data originates)",
        },
        {
            "Domain": "Inter-species Policy",
            "Metric": "Identical E. coli/K. pneumoniae policy (Q2)",
            "Result": _format_n_pct(
                _find_count_by_keyword(q2_map, "Identical policy"), n_total
            ),
            "Note": "Between-species concordance",
        },
        {
            "Domain": "Variation in IPC policies for E. coli",
            "Metric": "Top three patterns (Q5)",
            "Result": (
                f"Contact precautions without single-room isolation or cohorting: "
                f"{_format_n_pct(q5_cp_wo_iso, n_total)}; "
                f"Risk-stratified approach: {_format_n_pct(q5_risk, n_total)}; "
                f"Standard precautions only: {_format_n_pct(q5_standard_only, n_total)}"
            ),
            "Note": "Most heterogeneous domain",
        },
        {
            "Domain": "IPC Precautions (K. pneumoniae)",
            "Metric": "Single-room isolation (Q6)",
            "Result": (
                f"K. pneumoniae: "
                f"{_format_n_pct(_find_count_by_keyword(q6_map, 'with single-room isolation', exclude_keyword='no single-room isolation'), n_total)} "
                f"vs E. coli: {_format_n_pct(q5_single_room, n_total)}"
            ),
            "Note": "Species-comparative marker",
        },
        {
            "Domain": "Implementation Timing",
            "Metric": "Within 3 days (Q7)",
            "Result": _format_n_pct(
                _find_count_by_keyword(q7_map, "Within 3 days"), n_total
            ),
            "Note": "Operational responsiveness",
        },
        {
            "Domain": "Discontinuation criteria",
            "Metric": "Top criteria (Q8)",
            "Result": (
                f"Microbiological clearance: {_format_n_pct(q8_clearance, n_total)}; "
                f"Fixed 6-month discontinuation rule: {_format_n_pct(q8_fixed_6m, n_total)}"
            ),
            "Note": "No dominant standard",
        },
        {
            "Domain": "Policy Trends Since 2020",
            "Metric": "No change for E. coli policy (Q9)",
            "Result": _format_n_pct(
                _find_count_by_keyword(q9_map, "No Change"), n_total
            ),
            "Note": "Policy stability",
        },
        {
            "Domain": "Policy Trends Since 2020",
            "Metric": "No change for K. pneumoniae policy (Q10)",
            "Result": _format_n_pct(
                _find_count_by_keyword(q10_map, "No Change"), n_total
            ),
            "Note": "Policy stability",
        },
        {
            "Domain": "Implementation Barriers",
            "Metric": "Ambiguous standards (Q11)",
            "Result": _format_n_pct(
                _find_count_by_keyword(q11_map, "Inconsistency and ambiguity"), n_total
            ),
            "Note": "Most cited explicit barrier",
        },
        {
            "Domain": "Implementation Barriers",
            "Metric": "Resource constraints (Q11)",
            "Result": _format_n_pct(
                _find_count_by_keyword(q11_map, "Infrastructure and resource"), n_total
            ),
            "Note": "Room/staff constraints",
        },
        {
            "Domain": "Implementation Barriers",
            "Metric": "No major barrier reported (Q11)",
            "Result": _format_n_pct(
                _find_count_by_keyword(q11_map, "None in particular"), n_total
            ),
            "Note": "Potential under-recognition",
        },
    ]
    return pd.DataFrame(rows, columns=["Domain", "Metric", "Result", "Note"])


def generate_table1_poster_ready(
    df_survey: pd.DataFrame,
    df_mapping: pd.DataFrame,
) -> pd.DataFrame:
    """Generate the 3-column poster table (Domain/What This Measures/Result)."""
    summary = generate_table1_summary(df_survey, df_mapping)
    poster = summary.rename(columns={"Metric": "What This Measures"})[
        ["Domain", "What This Measures", "Result"]
    ]
    return poster


def generate_table1_manuscript_ready(
    df_survey: pd.DataFrame,
    df_mapping: pd.DataFrame,
) -> pd.DataFrame:
    """Generate Table 1 data formatted for manuscript submission."""
    base = generate_table1_summary(df_survey, df_mapping)
    n_total = len(df_survey)

    rows: list[dict[str, str]] = []
    for _, row in base.iterrows():
        rows.append(
            {
                "Section": str(row["Domain"]),
                "Variable": str(row["Metric"]),
                "n (%)": str(row["Result"]),
                "Interpretation": str(row["Note"]),
            }
        )

    # Add footnotes in a form usable directly at submission time.
    rows.append(
        {
            "Section": "Footnote",
            "Variable": "General note",
            "n (%)": (
                f"Values are presented as n (%) unless otherwise specified. "
                f"The denominator is responding facilities (n={n_total}). "
                "For multiple-response items, percentages are calculated independently and may not sum to 100%."
            ),
            "Interpretation": "Table note",
        }
    )
    rows.append(
        {
            "Section": "Footnote",
            "Variable": "Abbreviations",
            "n (%)": (
                "ESBL, extended-spectrum beta-lactamase; "
                "IPC, infection prevention and control; "
                "CP, contact precautions; "
                "3GCR, third-generation cephalosporin-resistant."
            ),
            "Interpretation": "Table note",
        }
    )

    return pd.DataFrame(
        rows, columns=["Section", "Variable", "n (%)", "Interpretation"]
    )


def generate_all_tables(
    df_survey: pd.DataFrame,
    df_mapping: pd.DataFrame,
    output_dir: Path,
) -> None:
    """Generate per-question CSV tables and an all-questions summary."""
    all_rows: list[pd.DataFrame] = []

    for q_num, col_name in SINGLE_SELECT_QUESTIONS.items():
        if col_name not in df_survey.columns:
            print(f"  Warning: column '{col_name}' not found - skipping {q_num} table.")
            continue

        print(f"[{q_num}] Creating table ...")
        df_table = _build_single_select_table(df_survey, df_mapping, q_num, col_name)
        save_path = output_dir / f"{q_num}_table.csv"
        df_table.to_csv(save_path, index=False)
        print(f"  Saved: {save_path}")

        summary = df_table.copy()
        summary.insert(0, "Question", f"{q_num}: {col_name}")
        summary["Percentage"] = summary["Percentage"].map(lambda x: f"{x}%")
        all_rows.append(summary)

    # Q3 multi-select
    if MULTI_SELECT_COLUMN in df_survey.columns:
        print(f"[{MULTI_SELECT_QUESTION_NUM}] Creating table ...")
        df_q3 = _build_multi_select_table(df_survey)
        save_path = output_dir / f"{MULTI_SELECT_QUESTION_NUM}_table.csv"
        df_q3.to_csv(save_path, index=False)
        print(f"  Saved: {save_path}")

        summary_q3 = df_q3.copy()
        summary_q3.insert(
            0, "Question", f"{MULTI_SELECT_QUESTION_NUM}: {MULTI_SELECT_COLUMN}"
        )
        summary_q3["Percentage"] = summary_q3["Percentage"].map(lambda x: f"{x}%")
        all_rows.append(summary_q3)
    else:
        print(
            f"  Warning: column '{MULTI_SELECT_COLUMN}' not found - "
            f"skipping {MULTI_SELECT_QUESTION_NUM} table."
        )

    # Combined table
    if all_rows:
        df_all = pd.concat(all_rows, ignore_index=True)
        df_all.columns = ["Question", "Response", "Count", "Percentage (%)"]
        save_path = output_dir / "All_Questions_table.csv"
        df_all.to_csv(save_path, index=False)
        print(f"  Saved: {save_path}")
    else:
        print("  Warning: no per-question table generated - skipping combined table.")

    # Study population statistics
    print("[Stats] Creating study population statistics ...")
    df_stats = generate_study_population_statistics(df_survey)
    save_path = output_dir / "study_population_statistics.csv"
    df_stats.to_csv(save_path, index=False, encoding="utf-8-sig")
    print(f"  Saved: {save_path}")

    # Table 1 summary for abstract/poster
    print("[Table 1] Creating summary table ...")
    df_table1 = generate_table1_summary(df_survey, df_mapping)
    table1_path = output_dir / "Table1_standardised_ipc_policy_domains.csv"
    df_table1.to_csv(table1_path, index=False, encoding="utf-8-sig")
    print(f"  Saved: {table1_path}")

    print("[Table 1] Creating poster-ready table ...")
    df_table1_poster = generate_table1_poster_ready(df_survey, df_mapping)
    table1_poster_path = output_dir / "Table1_poster_ready.csv"
    df_table1_poster.to_csv(table1_poster_path, index=False, encoding="utf-8-sig")
    print(f"  Saved: {table1_poster_path}")
    table1_poster_xlsx_path = output_dir / "Table1_poster_ready.xlsx"
    df_table1_poster.to_excel(table1_poster_xlsx_path, index=False, engine="openpyxl")
    print(f"  Saved: {table1_poster_xlsx_path}")

    print("[Table 1] Creating manuscript-ready table ...")
    df_table1_pub = generate_table1_manuscript_ready(df_survey, df_mapping)
    table1_pub_path = output_dir / "Table1_manuscript_ready.csv"
    df_table1_pub.to_csv(table1_pub_path, index=False, encoding="utf-8-sig")
    print(f"  Saved: {table1_pub_path}")

    table1_pub_xlsx_path = output_dir / "Table1_manuscript_ready.xlsx"
    df_table1_pub.to_excel(table1_pub_xlsx_path, index=False, engine="openpyxl")
    print(f"  Saved: {table1_pub_xlsx_path}")


def generate_study_population_statistics(
    df_survey: pd.DataFrame,
) -> pd.DataFrame:
    """Generate study population statistics from survey and facility data."""
    fac = pd.read_csv(FACILITY_LIST_CSV_PATH, encoding="utf-8-sig")
    resp = pd.read_csv(RESPONSE_LIST_CSV_PATH, encoding="utf-8-sig")

    rows: list[tuple[str, str, object, str, str]] = []
    n_target = len(fac)
    n_resp = len(df_survey)

    # Response rate
    rows.append(("Response", "Target facilities", n_target, "", ""))
    rows.append(("Response", "Responding facilities", n_resp, "", ""))
    response_rate = (n_resp / n_target * 100) if n_target > 0 else 0.0
    rows.append(("Response", "Response rate (%)", "", "", f"{response_rate:.1f}"))

    # Geographic coverage
    resp_pref_series = _normalized_prefecture_series(resp)
    fac_pref_series = _normalized_prefecture_series(fac)
    pref_resp = resp_pref_series.nunique()
    pref_total = fac_pref_series.nunique()
    rows.append(
        (
            "Geography",
            "Prefectures with responses",
            pref_resp,
            "",
            f"{pref_resp}/{pref_total}",
        )
    )
    rows.append(
        ("Geography", "Prefectures without responses", pref_total - pref_resp, "", "")
    )

    janis_region_counts = _build_janis_region_counts(resp)
    for reg in JANIS_REGION_ORDER:
        n = janis_region_counts[reg]
        reg_pct = (n / n_resp * 100) if n_resp > 0 else 0.0
        rows.append(("Geography", f"Region: {reg}", n, "", f"{reg_pct:.1f}"))

    # Bed size statistics
    if "number_of_beds" in df_survey.columns:
        beds = pd.to_numeric(df_survey["number_of_beds"], errors="coerce").dropna()
        rows.append(("Bed size", "n", len(beds), "", ""))
        if len(beds) > 0:
            rows.append(("Bed size", "Mean", "", f"{beds.mean():.1f}", ""))
            rows.append(("Bed size", "SD", "", f"{beds.std():.1f}", ""))
            rows.append(("Bed size", "Median", "", f"{beds.median():.1f}", ""))
            rows.append(("Bed size", "IQR (Q1)", "", f"{beds.quantile(0.25):.1f}", ""))
            rows.append(("Bed size", "IQR (Q3)", "", f"{beds.quantile(0.75):.1f}", ""))
            rows.append(("Bed size", "Min", "", f"{beds.min():.0f}", ""))
            rows.append(("Bed size", "Max", "", f"{beds.max():.0f}", ""))
        else:
            rows.append(("Bed size", "Mean", "", "NA", "number_of_beds is empty"))
    else:
        rows.append(("Bed size", "n", 0, "", "number_of_beds column not found"))
        beds = pd.Series(dtype="float64")

    # Bed size categories
    bins = [0, 200, 400, 600, 1000, 2000]
    labels = ["<200", "200-399", "400-599", "600-999", ">=1000"]
    bed_cat = (
        pd.cut(beds, bins=bins, labels=labels, right=False)
        if len(beds) > 0
        else pd.Series(dtype="category")
    )
    for cat in labels:
        n = int((bed_cat == cat).sum())
        cat_pct = (n / n_resp * 100) if n_resp > 0 else 0.0
        rows.append(("Bed size category", cat, n, "", f"{cat_pct:.1f}"))

    # Response rate by prefecture
    if len(fac_pref_series) > 0:
        pref_total_counts = fac_pref_series.value_counts()
        pref_resp_counts = resp_pref_series.value_counts()
        for pref in sorted(pref_total_counts.index):
            nt = int(pref_total_counts[pref])
            nr = int(pref_resp_counts.get(pref, 0))
            rate = nr / nt * 100 if nt > 0 else 0
            rows.append(("Prefecture", pref, nr, str(nt), f"{rate:.1f}"))

    return pd.DataFrame(
        rows, columns=["Category", "Item", "n", "Value", "Percentage_or_Note"]
    )
