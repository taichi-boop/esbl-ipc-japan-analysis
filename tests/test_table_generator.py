from pathlib import Path

import pandas as pd

from src.table_generator import (
    generate_all_tables,
    generate_study_population_statistics,
)


def test_generate_study_population_statistics_handles_empty_rows(
    monkeypatch,
) -> None:
    fac_df = pd.DataFrame({"都道府県": ["東京都", "大阪府"]})
    resp_df = pd.DataFrame({"都道府県": []})

    read_csv_queue = [fac_df, resp_df]

    def _mock_read_csv(*args, **kwargs):  # type: ignore[no-untyped-def]
        return read_csv_queue.pop(0)

    monkeypatch.setattr("src.table_generator.pd.read_csv", _mock_read_csv)

    survey_df = pd.DataFrame({"number_of_beds": []})
    stats_df = generate_study_population_statistics(survey_df)

    assert not stats_df.empty
    response_rate_row = stats_df[
        (stats_df["Category"] == "Response") & (stats_df["Item"] == "Response rate (%)")
    ]
    assert response_rate_row.iloc[0]["Percentage_or_Note"] == "0.0"


def test_generate_all_tables_skips_missing_columns(
    tmp_path: Path,
    monkeypatch,
) -> None:
    survey_df = pd.DataFrame({"number_of_beds": [100, 200]})
    mapping_df = pd.DataFrame(columns=["Question Number", "Date ID", "Response"])

    # 統計テーブル生成で外部CSVを読むため、固定の最小データを返す。
    fac_df = pd.DataFrame({"都道府県": ["東京都"]})
    resp_df = pd.DataFrame({"都道府県": ["東京都"]})
    read_csv_queue = [fac_df, resp_df]

    def _mock_read_csv(*args, **kwargs):  # type: ignore[no-untyped-def]
        return read_csv_queue.pop(0)

    monkeypatch.setattr("src.table_generator.pd.read_csv", _mock_read_csv)
    generate_all_tables(survey_df, mapping_df, tmp_path)

    assert (tmp_path / "study_population_statistics.csv").exists()


def test_generate_study_population_statistics_normalizes_prefecture_names(
    monkeypatch,
) -> None:
    fac_df = pd.DataFrame({"都道府県": ["東京", "大阪"]})
    resp_df = pd.DataFrame({"都道府県": ["東京", "大阪"]})

    read_csv_queue = [fac_df, resp_df]

    def _mock_read_csv(*args, **kwargs):  # type: ignore[no-untyped-def]
        return read_csv_queue.pop(0)

    monkeypatch.setattr("src.table_generator.pd.read_csv", _mock_read_csv)

    survey_df = pd.DataFrame({"number_of_beds": [300, 500]})
    stats_df = generate_study_population_statistics(survey_df)

    kanto_row = stats_df[
        (stats_df["Category"] == "Geography")
        & (stats_df["Item"] == "Region: Kanto-Shinetsu")
    ]
    kinki_row = stats_df[
        (stats_df["Category"] == "Geography") & (stats_df["Item"] == "Region: Kinki")
    ]
    assert int(kanto_row.iloc[0]["n"]) == 1
    assert int(kinki_row.iloc[0]["n"]) == 1
