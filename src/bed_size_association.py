"""
病床規模 × 方針選択カテゴリの関連性解析。

10 ドメイン（Q1, Q2, Q4–Q11）に対し:
- Pearson カイ二乗独立性検定（生 p 値）と、Benjamini–Hochberg 法による調整済み p 値
- 調整済み p は偽発見率（false discovery rate; FDR）を 0.05 に制御する BH 手順に基づく。
  有意とみなすのは調整済み p <= BH_FDR_ALPHA（既定 0.05）のとき。

Q3 は multi-select のため独立性検定の前提を満たさず、解析対象から除外する。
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
# 定数
# ---------------------------------------------------------------------------
# 病床カテゴリの定義は src/plot_bar.py / src/nonresponse_bias.py と完全一致させる。
BED_BINS: list[float] = [-np.inf, 200, 400, 600, 1000, np.inf]
BED_LABELS: list[str] = ["<200", "200-399", "400-599", "600-999", ">=1000"]

# BH 手順で制御する偽発見率の上限（調整済み p と比較する閾値）。本文・Appendix の「FDR 0.05」と一致させる。
BH_FDR_ALPHA: float = 0.05

# Q3 はマルチセレクト（複数選択可）であり、行同士が排他的でないため除外する。
EXCLUDED_QUESTIONS: set[str] = {"Q3"}


# ---------------------------------------------------------------------------
# パスデータクラス
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class BedSizeAssociationPaths:
    """病床規模関連解析の入出力パスをまとめる。"""

    survey_csv_path: Path
    mapping_csv_path: Path
    analysis_output_root: Path

    @classmethod
    def default(cls) -> "BedSizeAssociationPaths":
        """プロジェクト既定パスを返す。"""
        return cls(
            survey_csv_path=SURVEY_CSV_PATH,
            mapping_csv_path=MAPPING_CSV_PATH,
            analysis_output_root=OUTPUT_DIR / "analysis",
        )


# ---------------------------------------------------------------------------
# 結果データクラス
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ChiSquareResult:
    """カイ二乗検定の結果。"""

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
# 前処理
# ---------------------------------------------------------------------------
def attach_bed_category(df_survey: pd.DataFrame) -> pd.DataFrame:
    """survey DataFrame に bed_category 列を追加する（病床数欠損行は除外）。"""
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
    """質問 q_num について bed_category × q_label のクロス集計表を返す。

    対象列が見つからない場合や有効回答が空の場合は None を返す。
    回答が 1 カテゴリしかない場合（自由度 0）も None を返す。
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
    # 全0行・全0列を落として有効自由度を確保する。
    crosstab = crosstab.loc[crosstab.sum(axis=1) > 0]
    crosstab = crosstab.loc[:, crosstab.sum(axis=0) > 0]
    if crosstab.shape[0] < 2 or crosstab.shape[1] < 2:
        return None
    return crosstab


# ---------------------------------------------------------------------------
# カイ二乗検定
# ---------------------------------------------------------------------------
def compute_chi_square(
    crosstab: pd.DataFrame,
    *,
    q_number: str,
    domain_label: str,
) -> ChiSquareResult:
    """カイ二乗独立性検定の結果を ChiSquareResult として返す。"""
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
    """Benjamini–Hochberg 法で調整済み p 値を返す（R の p.adjust(method="BH") と一致）。

    有意判定は調整済み p をモジュール定数 BH_FDR_ALPHA（既定 0.05）と比較する。
    """
    arr = np.asarray(pvalues, dtype=float)
    n = arr.size
    if n == 0:
        return []
    order = np.argsort(arr, kind="mergesort")
    ranks = np.arange(1, n + 1, dtype=float)
    sorted_p = arr[order]
    adj_sorted = sorted_p * n / ranks
    # 単調性確保のため後ろから累積最小を取り、1.0 でクリップする。
    adj_sorted = np.minimum.accumulate(adj_sorted[::-1])[::-1]
    adj_sorted = np.minimum(adj_sorted, 1.0)
    out = np.empty(n, dtype=float)
    out[order] = adj_sorted
    return out.tolist()


# ---------------------------------------------------------------------------
# オーケストレーション
# ---------------------------------------------------------------------------
def _iter_target_questions() -> list[str]:
    """検定対象の質問番号を Q1, Q2, Q4, Q5, ... の順で返す。"""
    return [q for q in SINGLE_SELECT_QUESTIONS if q not in EXCLUDED_QUESTIONS]


def _build_chi_square_summary_df(
    results: list[ChiSquareResult],
    bh_pvalues: list[float],
    *,
    alpha: float = BH_FDR_ALPHA,
) -> pd.DataFrame:
    """ChiSquareResult のリストと BH 補正値を 1 表の DataFrame にまとめる。"""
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
    """各質問のクロス集計表を CSV 群として保存し、保存先ディレクトリを返す。"""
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
    """解析メモ（手法・閾値・除外理由）を文字列で返す。"""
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
    """病床規模関連解析を実行し、生成ファイルパスを辞書で返す。"""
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
