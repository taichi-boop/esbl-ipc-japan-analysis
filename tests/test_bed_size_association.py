"""src.bed_size_association の単体テスト。"""

from __future__ import annotations

import pandas as pd
import pytest
from scipy import stats

from src.bed_size_association import (
    adjust_pvalues_bh,
    compute_chi_square,
)


def test_compute_chi_square_matches_scipy_direct_call() -> None:
    """compute_chi_square は scipy.stats.chi2_contingency 直呼びと同じ統計量を返す。"""
    crosstab = pd.DataFrame(
        [[10, 20, 5], [15, 25, 10], [20, 30, 15]],
        index=["<200", "200-399", "400-599"],
        columns=["A", "B", "C"],
    )
    result = compute_chi_square(crosstab, q_number="Qx", domain_label="dummy")
    expected_chi2, expected_p, expected_dof, expected_table = stats.chi2_contingency(
        crosstab.values
    )
    assert result.q_number == "Qx"
    assert result.domain_label == "dummy"
    assert result.dof == int(expected_dof)
    assert result.chi2 == pytest.approx(float(expected_chi2))
    assert result.p_value == pytest.approx(float(expected_p))
    assert result.n_observations == int(crosstab.values.sum())
    assert result.n_rows == crosstab.shape[0]
    assert result.n_cols == crosstab.shape[1]
    assert 0.0 <= result.expected_lt5_ratio <= 1.0
    assert result.smallest_expected == pytest.approx(float(expected_table.min()))


def test_adjust_pvalues_bh_matches_r_p_adjust() -> None:
    """adjust_pvalues_bh は R の p.adjust(method="BH") の参照値と一致する。

    R で実行した参照値:
        > p.adjust(c(0.001, 0.02, 0.04, 0.5, 0.8), method = "BH")
        [1] 0.00500000 0.05000000 0.06666667 0.62500000 0.80000000
    """
    raw = [0.001, 0.02, 0.04, 0.5, 0.8]
    expected = [0.005, 0.05, 0.0666666666, 0.625, 0.8]
    adjusted = adjust_pvalues_bh(raw)
    assert len(adjusted) == len(expected)
    for actual, expected_value in zip(adjusted, expected):
        assert actual == pytest.approx(expected_value, rel=1e-6)


def test_adjust_pvalues_bh_handles_ties_and_unsorted_input() -> None:
    """同点と未ソート入力でも R の p.adjust(method="BH") と一致する。

    R で実行した参照値:
        > p.adjust(c(0.9, 0.04, 0.04, 0.001), method = "BH")
        [1] 0.90000000 0.05333333 0.05333333 0.00400000
    """
    raw = [0.9, 0.04, 0.04, 0.001]
    expected = [0.9, 0.05333333333, 0.05333333333, 0.004]
    adjusted = adjust_pvalues_bh(raw)
    assert len(adjusted) == 4
    for actual, expected_value in zip(adjusted, expected):
        assert actual == pytest.approx(expected_value, rel=1e-6)
    assert adjusted[0] <= 1.0


def test_adjust_pvalues_bh_empty_returns_empty() -> None:
    """空入力には空リストを返す。"""
    assert adjust_pvalues_bh([]) == []
