"""
Generate an UpSet plot for the multi-select survey question (Q3).
"""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import upsetplot

from src.config import (
    FIGURE_DPI,
    MANUSCRIPT_Q3_UPSET_SUPERTITLE,
    MULTI_SELECT_CHOICE_MAP,
    MULTI_SELECT_COLUMN,
    MULTI_SELECT_QUESTION_NUM,
    UPSET_LABEL_WRAP_WIDTH,
    apply_matplotlib_journal_style,
)

apply_matplotlib_journal_style()


def _patch_upsetplot_plot_matrix_for_pandas_cow() -> None:
    """Replace the inplace fillna inside upsetplot 0.9's plot_matrix so it works under pandas Copy-on-Write."""
    from upsetplot.plotting import UpSet

    if getattr(UpSet, "_plot_matrix_cow_patch_applied", False):
        return

    def plot_matrix(self: Any, ax: Any) -> None:
        ax = self._reorient(ax)
        data = self.intersections
        n_cats = data.index.nlevels

        inclusion = data.index.to_frame().values

        styles = [
            [
                self.subset_styles[i]
                if inclusion[i, j]
                else {"facecolor": self._other_dots_color, "linewidth": 0}
                for j in range(n_cats)
            ]
            for i in range(len(data))
        ]
        styles = sum(styles, [])
        style_columns = {
            "facecolor": "facecolors",
            "edgecolor": "edgecolors",
            "linewidth": "linewidths",
            "linestyle": "linestyles",
            "hatch": "hatch",
        }
        styles_df = (
            pd.DataFrame(styles)
            .reindex(columns=style_columns.keys())
            .astype(
                {
                    "facecolor": "O",
                    "edgecolor": "O",
                    "linewidth": float,
                    "linestyle": "O",
                    "hatch": "O",
                }
            )
        )
        # The library original uses per-column inplace fillna (fails under COW) -> replaced with assignment.
        styles_df = styles_df.copy()
        styles_df["linewidth"] = styles_df["linewidth"].fillna(1)
        styles_df["facecolor"] = styles_df["facecolor"].fillna(self._facecolor)
        styles_df["edgecolor"] = styles_df["edgecolor"].fillna(styles_df["facecolor"])
        styles_df["linestyle"] = styles_df["linestyle"].fillna("solid")
        styles_df = styles_df.drop(columns=["hatch"])

        x = np.repeat(np.arange(len(data)), n_cats)
        y = np.tile(np.arange(n_cats), len(data))

        if self._element_size is not None:
            s = (self._element_size * 0.35) ** 2
        else:
            s = 200
        ax.scatter(
            *self._swapaxes(x, y),
            s=s,
            zorder=10,
            **styles_df.rename(columns=style_columns),
        )

        if self._with_lines:
            idx = np.flatnonzero(inclusion)
            line_data = (
                pd.Series(y[idx], index=x[idx])
                .groupby(level=0)
                .aggregate(["min", "max"])
            )
            colors = pd.Series(
                [
                    style.get("edgecolor", style.get("facecolor", self._facecolor))
                    for style in self.subset_styles
                ],
                name="color",
            )
            line_data = line_data.join(colors)
            ax.vlines(
                line_data.index.values,
                line_data["min"],
                line_data["max"],
                lw=2,
                colors=line_data["color"],
                zorder=5,
            )

        tick_axis = ax.yaxis
        tick_axis.set_ticks(np.arange(n_cats))
        tick_axis.set_ticklabels(
            data.index.names, rotation=0 if self._horizontal else -90
        )
        ax.xaxis.set_visible(False)
        ax.tick_params(axis="both", which="both", length=0)
        if not self._horizontal:
            ax.yaxis.set_ticks_position("top")
        ax.set_frame_on(False)
        ax.set_xlim(-0.5, x[-1] + 0.5, auto=False)
        ax.grid(False)

    UpSet.plot_matrix = plot_matrix  # type: ignore[method-assign]
    UpSet._plot_matrix_cow_patch_applied = True


_patch_upsetplot_plot_matrix_for_pandas_cow()


def build_upset_plot_filename(audience: str | None = None) -> str:
    """Return the file name for the Q3 UpSet figure."""
    base = f"{MULTI_SELECT_QUESTION_NUM}_upset_plot.png"
    if audience is None:
        return base
    if audience not in {"poster", "manuscript"}:
        raise ValueError(f"Unsupported audience: {audience}")
    stem = Path(base).stem
    suffix = Path(base).suffix
    return f"{stem}_{audience}{suffix}"


def plot_upset(df_survey: pd.DataFrame, output_dir: Path) -> None:
    """Save the Q3 (multi-select) UpSet figure in publication layout."""
    print(f"[{MULTI_SELECT_QUESTION_NUM}] Creating UpSet plot ...")
    _plot_upset_core(df_survey, output_dir)


def _plot_upset_core(df_survey: pd.DataFrame, output_dir: Path) -> None:
    """Core UpSet rendering."""
    raw_col = df_survey[MULTI_SELECT_COLUMN].dropna().astype(str)
    df_dummies = raw_col.str.get_dummies(sep=";")
    df_dummies = df_dummies.rename(columns=MULTI_SELECT_CHOICE_MAP)

    df_dummies.columns = [
        textwrap.fill(lbl, UPSET_LABEL_WRAP_WIDTH) for lbl in df_dummies.columns
    ]
    df_dummies = df_dummies.astype(bool)

    upset_data = df_dummies.value_counts()

    # show_counts=True is buggy with upsetplot 0.9 + matplotlib >= 3.10,
    # so add the annotations manually.
    fig = plt.figure(figsize=(11, 6.8))
    axes = upsetplot.plot(
        upset_data,
        sort_by="cardinality",
        show_counts=False,
        element_size=None,
        totals_plot_elements=1,
        fig=fig,
    )
    intersections_ax = axes["intersections"]
    for bar, count in zip(
        intersections_ax.patches, upset_data.sort_values(ascending=False)
    ):
        intersections_ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            str(int(count)),
            ha="center",
            va="bottom",
            fontsize=9,
        )

    # --- Layout adjustment: prevent category label overlap ---

    # Reduce the font size of the category labels (dot-matrix y-axis).
    if "matrix" in axes:
        axes["matrix"].tick_params(axis="y", labelsize=10)
    if "totals" in axes:
        axes["totals"].tick_params(axis="y", labelsize=10)
    if "intersections" in axes:
        axes["intersections"].tick_params(axis="both", labelsize=10)

    long_suptitle = (
        f"{MULTI_SELECT_QUESTION_NUM}: Data Sources for ESBL Surveillance (UpSet)"
    )
    fig.subplots_adjust(top=0.90, bottom=0.10, left=0.08, right=0.98)

    upset_save_targets: list[tuple[Path, str | None]] = [
        (output_dir / build_upset_plot_filename(), None),
        (output_dir / build_upset_plot_filename("poster"), "poster"),
        (output_dir / build_upset_plot_filename("manuscript"), "manuscript"),
    ]
    for out_path, aud in upset_save_targets:
        if aud == "manuscript":
            fig.suptitle(
                MANUSCRIPT_Q3_UPSET_SUPERTITLE,
                x=0.01,
                ha="left",
                fontsize=16,
            )
        else:
            fig.suptitle(
                long_suptitle,
                x=0.01,
                ha="left",
                fontsize=16,
            )
        plt.savefig(out_path, dpi=FIGURE_DPI, bbox_inches="tight")
        print(f"  Saved: {out_path}")
    plt.close()
