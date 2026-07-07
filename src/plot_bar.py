"""
Generate horizontal bar charts for single-select survey questions.
"""

from __future__ import annotations

import re
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import (
    BAR_AXIS_LABEL_FONTSIZE,
    BAR_CHART_FIGSIZE,
    BAR_HORIZONTAL_EDGE_COLOR,
    BAR_HORIZONTAL_FACE_COLOR,
    BAR_PLOT_WIDTH_RATIO,
    BAR_TICK_FONTSIZE,
    BAR_TITLE_FONTSIZE,
    BAR_VALUE_LABEL_FONTSIZE,
    BAR_VALUE_LABEL_OFFSET_RATIO,
    BAR_WIDTH,
    BAR_XLIM_RATIO,
    FIGURE_DPI,
    MANUSCRIPT_Q4_STACKED_SUPERTITLE,
    OKABE_ITO_HEX,
    SINGLE_SELECT_QUESTIONS,
    TITLE_WRAP_WIDTH,
    apply_matplotlib_journal_style,
    manuscript_bar_suptitle,
)
from src.data_loader import build_response_mapper, ordered_labels_for_question

apply_matplotlib_journal_style()

Q4_BY_BED_SIZE_FIGURE_FILENAME = "Q4_Taxonomic_Scope_by_Bed_Size_stacked_pct.png"
Q4_BY_BED_SIZE_CROSSTAB_FILENAME = "Q4_by_bed_size_crosstab.csv"
Q4_BED_BINS: list[float] = [-np.inf, 200, 400, 600, 1000, np.inf]
Q4_BED_LABELS: list[str] = ["<200", "200-399", "400-599", "600-999", ">=1000"]


def build_bar_chart_filename(question_number: str, column_name: str) -> str:
    """Build the file name for a bar chart image."""
    safe = "".join(c if c.isalnum() else "_" for c in column_name)
    return f"{question_number}_{safe[:50]}.png"


def _build_variant_filename(filename: str, audience: str) -> str:
    """Append an audience suffix to a figure file name."""
    if audience not in {"poster", "manuscript"}:
        raise ValueError(f"Unsupported audience: {audience}")
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    return f"{stem}_{audience}{suffix}"


def build_bar_chart_variant_filename(
    question_number: str, column_name: str, audience: str
) -> str:
    """Build the audience-specific bar chart image file name."""
    return _build_variant_filename(
        build_bar_chart_filename(question_number, column_name), audience
    )


def build_q4_by_bed_size_filename(audience: str | None = None) -> str:
    """Return the file name for the Q4 by-bed-size figure."""
    if audience is None:
        return Q4_BY_BED_SIZE_FIGURE_FILENAME
    return _build_variant_filename(Q4_BY_BED_SIZE_FIGURE_FILENAME, audience)


def plot_single_question(
    df_survey: pd.DataFrame,
    df_mapping: pd.DataFrame,
    question_number: str,
    column_name: str,
    output_dir: Path,
) -> None:
    """Create and save a horizontal bar chart for one question."""
    if column_name not in df_survey.columns:
        print(f"  Warning: column '{column_name}' not found - skipping.")
        return

    counts = df_survey[column_name].value_counts()
    total = counts.sum()

    mapper = build_response_mapper(df_mapping, question_number)
    counts.index = counts.index.map(mapper)

    labels = ordered_labels_for_question(df_mapping, question_number)
    counts = counts.reindex(labels).fillna(0).dropna()

    # Show y-axis labels on a single line without wrapping.
    counts.index = [str(lbl) for lbl in counts.index]

    fig_w, fig_h = BAR_CHART_FIGSIZE
    fig = plt.figure(figsize=(fig_w, fig_h * 0.72))
    plot_data = counts.iloc[::-1]
    ax = plot_data.plot(
        kind="barh",
        color=BAR_HORIZONTAL_FACE_COLOR,
        ec=BAR_HORIZONTAL_EDGE_COLOR,
        linewidth=0.6,
        width=BAR_WIDTH,
    )

    pos = ax.get_position()
    max_label_length = max((len(str(label)) for label in plot_data.index), default=0)
    x0 = max(pos.x0, 0.40)
    if max_label_length >= 85:
        x0 = max(x0, 0.48)
    elif max_label_length >= 70:
        x0 = max(x0, 0.44)
    width = pos.width * BAR_PLOT_WIDTH_RATIO
    width = min(width, 0.98 - x0)
    ax.set_position([x0, pos.y0, width, pos.height])

    x_max = plot_data.max()
    plt.xlim(0, x_max * BAR_XLIM_RATIO)
    if question_number == "Q8":
        normalized_title = "Discontinuation Criteria"
    else:
        title_without_parentheses = re.sub(
            r"\s*\([^)]*\)\s*",
            " ",
            column_name,
        )
        normalized_title = " ".join(title_without_parentheses.split())
    full_suptitle = textwrap.fill(
        f"{question_number}: {normalized_title}", TITLE_WRAP_WIDTH
    )
    plt.xlabel("Number of Facilities", fontsize=BAR_AXIS_LABEL_FONTSIZE)
    plt.ylabel("")
    plt.xticks(fontsize=BAR_TICK_FONTSIZE)
    y_tick_fontsize = BAR_TICK_FONTSIZE
    if max_label_length >= 85:
        y_tick_fontsize = max(13, BAR_TICK_FONTSIZE - 3)
    elif max_label_length >= 70:
        y_tick_fontsize = max(14, BAR_TICK_FONTSIZE - 2)
    plt.yticks(fontsize=y_tick_fontsize)
    ax.grid(axis="x", linestyle="--", alpha=0.55, color="#B0B0B0", linewidth=0.6)

    for idx, value in enumerate(plot_data):
        pct = (value / total) * 100 if total > 0 else 0
        x_text = value + x_max * BAR_VALUE_LABEL_OFFSET_RATIO
        plt.text(
            x_text,
            idx,
            f"{int(value)} ({pct:.1f}%)",
            va="center",
            fontsize=BAR_VALUE_LABEL_FONTSIZE,
        )

    # Explicitly control margins to prevent overflow when labels are on a single line.
    fig.subplots_adjust(
        left=x0,
        right=min(0.98, x0 + width),
        top=0.88,
        bottom=0.12,
    )

    save_targets: list[tuple[Path, str | None]] = [
        (output_dir / build_bar_chart_filename(question_number, column_name), None),
        (
            output_dir
            / build_bar_chart_variant_filename(
                question_number, column_name, "poster"
            ),
            "poster",
        ),
        (
            output_dir
            / build_bar_chart_variant_filename(
                question_number, column_name, "manuscript"
            ),
            "manuscript",
        ),
    ]
    for out_path, aud in save_targets:
        if aud == "manuscript":
            fig.suptitle(
                manuscript_bar_suptitle(question_number),
                x=0.01,
                ha="left",
                fontsize=BAR_TITLE_FONTSIZE,
            )
        else:
            fig.suptitle(
                full_suptitle,
                x=0.01,
                ha="left",
                fontsize=BAR_TITLE_FONTSIZE,
            )
        plt.savefig(out_path, dpi=FIGURE_DPI, bbox_inches="tight")
        print(f"  Saved: {out_path}")
    plt.close()


def plot_all_bar_charts(
    df_survey: pd.DataFrame,
    df_mapping: pd.DataFrame,
    output_dir: Path,
) -> None:
    """Generate bar charts for single-select questions and also output the Q4 extended figure."""
    for q_num, col_name in SINGLE_SELECT_QUESTIONS.items():
        print(f"[{q_num}] Creating bar chart ...")
        plot_single_question(df_survey, df_mapping, q_num, col_name, output_dir)
    _plot_q4_by_bed_size(
        df_survey=df_survey, df_mapping=df_mapping, output_dir=output_dir
    )


def _plot_q4_by_bed_size(
    df_survey: pd.DataFrame,
    df_mapping: pd.DataFrame,
    output_dir: Path,
) -> None:
    """Save Q4 as a 100% stacked bar of within-bed-category percentages."""
    q4_column_name = SINGLE_SELECT_QUESTIONS.get("Q4")
    if q4_column_name is None:
        print("  Warning: Q4 definition not found - skipping Q4 by-bed-size figure.")
        return
    required_columns = {"number_of_beds", q4_column_name}
    missing_columns = required_columns - set(df_survey.columns)
    if missing_columns:
        print(
            "  Warning: missing columns for Q4 by-bed-size figure: "
            f"{sorted(missing_columns)} - skipping."
        )
        return

    try:
        df_q4 = df_survey[["number_of_beds", q4_column_name]].copy()
        df_q4["number_of_beds"] = pd.to_numeric(
            df_q4["number_of_beds"], errors="coerce"
        )
        df_q4 = df_q4.dropna(subset=["number_of_beds", q4_column_name])

        mapper = build_response_mapper(df_mapping, "Q4")
        df_q4["q4_label"] = (
            df_q4[q4_column_name].map(mapper).fillna(df_q4[q4_column_name])
        )

        q4_labels = ordered_labels_for_question(df_mapping, "Q4")
        if not q4_labels:
            q4_labels = sorted(df_q4["q4_label"].astype(str).unique().tolist())

        df_q4["bed_category"] = pd.cut(
            df_q4["number_of_beds"],
            bins=Q4_BED_BINS,
            labels=Q4_BED_LABELS,
            right=False,
            include_lowest=True,
        ).astype("object")
        df_q4 = df_q4.dropna(subset=["bed_category"])

        crosstab_count = pd.crosstab(df_q4["bed_category"], df_q4["q4_label"]).reindex(
            index=Q4_BED_LABELS,
            columns=q4_labels,
            fill_value=0,
        )
        bed_totals = crosstab_count.sum(axis=1)
        crosstab_pct = (
            crosstab_count.div(bed_totals.replace(0, np.nan), axis=0).fillna(0) * 100
        )

        _save_q4_crosstab_csv(
            crosstab_count=crosstab_count,
            crosstab_pct=crosstab_pct,
            output_dir=output_dir,
        )
        _save_q4_stacked_figure(
            crosstab_count=crosstab_count,
            crosstab_pct=crosstab_pct,
            output_dir=output_dir,
        )
    except Exception as exc:
        print(f"  Warning: failed to generate Q4 by-bed-size figure: {exc}")


def _save_q4_crosstab_csv(
    crosstab_count: pd.DataFrame,
    crosstab_pct: pd.DataFrame,
    output_dir: Path,
) -> None:
    """Save the Q4 by-bed-category crosstab (n and within-category %)."""
    rows: list[dict[str, object]] = []
    for bed_category in Q4_BED_LABELS:
        row: dict[str, object] = {"bed_category": bed_category}
        n_total = int(crosstab_count.loc[bed_category].sum())
        row["n_total"] = n_total
        for col in crosstab_count.columns:
            safe_col = re.sub(r"[^a-zA-Z0-9]+", "_", str(col)).strip("_").lower()
            row[f"{safe_col}_count"] = int(crosstab_count.loc[bed_category, col])
            row[f"{safe_col}_pct_within_bed"] = round(
                float(crosstab_pct.loc[bed_category, col]),
                1,
            )
        rows.append(row)

    export_df = pd.DataFrame(rows)
    export_path = output_dir / Q4_BY_BED_SIZE_CROSSTAB_FILENAME
    export_df.to_csv(export_path, index=False, encoding="utf-8-sig")
    print(f"  Saved: {export_path}")


def _save_q4_stacked_figure(
    crosstab_count: pd.DataFrame,
    crosstab_pct: pd.DataFrame,
    output_dir: Path,
) -> None:
    """Save the Q4 within-bed-category 100% stacked bar chart."""
    fig_w, fig_h = BAR_CHART_FIGSIZE
    fig, ax = plt.subplots(figsize=(fig_w * 1.35, fig_h * 0.9))
    y_pos = np.arange(len(crosstab_pct.index))
    left = np.zeros(len(crosstab_pct.index))
    n_palette = len(OKABE_ITO_HEX)

    for idx, col in enumerate(crosstab_pct.columns):
        values = crosstab_pct[col].to_numpy(dtype=float)
        counts = crosstab_count[col].to_numpy(dtype=int)
        face = OKABE_ITO_HEX[idx % n_palette]
        bars = ax.barh(
            y_pos,
            values,
            left=left,
            label=str(col),
            height=0.72,
            color=face,
            edgecolor="white",
            linewidth=0.5,
        )
        for bar, value, count in zip(bars, values, counts, strict=True):
            if value < 5:
                continue
            x_center = bar.get_x() + bar.get_width() / 2
            y_center = bar.get_y() + bar.get_height() / 2
            ax.text(
                x_center,
                y_center,
                f"{count}\n({value:.1f}%)",
                ha="center",
                va="center",
                fontsize=max(10, BAR_VALUE_LABEL_FONTSIZE - 4),
                color="black",
            )
        left += values

    ax.set_yticks(y_pos)
    ax.set_yticklabels(crosstab_pct.index.tolist(), fontsize=BAR_TICK_FONTSIZE)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel(
        "Within-hospital-size percentage (%)", fontsize=BAR_AXIS_LABEL_FONTSIZE
    )
    ax.set_ylabel(
        "Hospital size\nby number of beds",
        fontsize=BAR_AXIS_LABEL_FONTSIZE,
    )
    q4_long_suptitle = (
        "Q4: Taxonomic Scope of ESBL surveillance by Hospital Size (Number of Beds)"
    )
    ax.grid(axis="x", linestyle="--", alpha=0.55, color="#B0B0B0", linewidth=0.6)
    legend_handles, legend_labels = ax.get_legend_handles_labels()
    fig.legend(
        legend_handles,
        legend_labels,
        title="Taxonomic scope",
        fontsize=max(10, BAR_TICK_FONTSIZE - 4),
        title_fontsize=max(11, BAR_TICK_FONTSIZE - 3),
        loc="lower left",
        bbox_to_anchor=(0.01, 0.01),
        bbox_transform=fig.transFigure,
        ncol=1,
        frameon=False,
    )

    # Fix the bar area centered and reserve bottom margin for the legend.
    fig.subplots_adjust(left=0.22, right=0.78, top=0.86, bottom=0.40)
    q4_save_targets: list[tuple[Path, str | None]] = [
        (output_dir / Q4_BY_BED_SIZE_FIGURE_FILENAME, None),
        (output_dir / build_q4_by_bed_size_filename("poster"), "poster"),
        (output_dir / build_q4_by_bed_size_filename("manuscript"), "manuscript"),
    ]
    for out_path, aud in q4_save_targets:
        if aud == "manuscript":
            fig.suptitle(
                MANUSCRIPT_Q4_STACKED_SUPERTITLE,
                x=0.0,
                ha="left",
                fontsize=BAR_TITLE_FONTSIZE,
            )
        else:
            fig.suptitle(
                q4_long_suptitle,
                x=0.0,
                ha="left",
                fontsize=BAR_TITLE_FONTSIZE,
            )
        plt.savefig(out_path, dpi=FIGURE_DPI)
        print(f"  Saved: {out_path}")
    plt.close(fig)
