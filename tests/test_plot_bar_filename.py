from src.config import (
    MANUSCRIPT_BAR_SUPERTITLE_BY_QUESTION,
    SINGLE_SELECT_QUESTIONS,
)
from src.plot_bar import build_bar_chart_filename


def test_manuscript_suptitle_keys_match_single_select_questions() -> None:
    """原稿用短タイトルが全単一選択設問キーと一致すること。"""
    assert set(MANUSCRIPT_BAR_SUPERTITLE_BY_QUESTION.keys()) == set(
        SINGLE_SELECT_QUESTIONS.keys()
    )


def test_build_bar_chart_filename_q8_is_stable() -> None:
    q8_col = SINGLE_SELECT_QUESTIONS["Q8"]
    filename = build_bar_chart_filename("Q8", q8_col)
    assert filename == "Q8_Criteria_for_Discontinuation_of_Contact_Precaution.png"
