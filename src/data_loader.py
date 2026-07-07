"""
Data loading and preprocessing utilities.
"""

from __future__ import annotations

import pandas as pd

from src.config import MAPPING_CSV_PATH, SURVEY_CSV_PATH

# ---------------------------------------------------------------------------
# Prefecture name helpers (shared by table_generator & nonresponse_bias)
# ---------------------------------------------------------------------------
# Prefecture -> JANIS 7 regions. Keys are English canonical names
# (matching the output of normalize_prefecture_name).
PREFECTURE_TO_JANIS_REGION: dict[str, str] = {
    "Hokkaido": "Hokkaido",
    "Aomori": "Tohoku",
    "Iwate": "Tohoku",
    "Miyagi": "Tohoku",
    "Akita": "Tohoku",
    "Yamagata": "Tohoku",
    "Fukushima": "Tohoku",
    "Ibaraki": "Kanto-Shinetsu",
    "Tochigi": "Kanto-Shinetsu",
    "Gunma": "Kanto-Shinetsu",
    "Saitama": "Kanto-Shinetsu",
    "Chiba": "Kanto-Shinetsu",
    "Tokyo": "Kanto-Shinetsu",
    "Kanagawa": "Kanto-Shinetsu",
    "Niigata": "Kanto-Shinetsu",
    "Yamanashi": "Kanto-Shinetsu",
    "Nagano": "Kanto-Shinetsu",
    "Toyama": "Tokai-Hokuriku",
    "Ishikawa": "Tokai-Hokuriku",
    "Gifu": "Tokai-Hokuriku",
    "Shizuoka": "Tokai-Hokuriku",
    "Aichi": "Tokai-Hokuriku",
    "Mie": "Tokai-Hokuriku",
    "Fukui": "Kinki",
    "Shiga": "Kinki",
    "Kyoto": "Kinki",
    "Osaka": "Kinki",
    "Hyogo": "Kinki",
    "Nara": "Kinki",
    "Wakayama": "Kinki",
    "Tottori": "Chugoku-Shikoku",
    "Shimane": "Chugoku-Shikoku",
    "Okayama": "Chugoku-Shikoku",
    "Hiroshima": "Chugoku-Shikoku",
    "Yamaguchi": "Chugoku-Shikoku",
    "Tokushima": "Chugoku-Shikoku",
    "Kagawa": "Chugoku-Shikoku",
    "Ehime": "Chugoku-Shikoku",
    "Kochi": "Chugoku-Shikoku",
    "Fukuoka": "Kyushu",
    "Saga": "Kyushu",
    "Nagasaki": "Kyushu",
    "Kumamoto": "Kyushu",
    "Oita": "Kyushu",
    "Miyazaki": "Kyushu",
    "Kagoshima": "Kyushu",
    "Okinawa": "Kyushu",
}

JANIS_REGION_ORDER: list[str] = [
    "Hokkaido",
    "Tohoku",
    "Kanto-Shinetsu",
    "Tokai-Hokuriku",
    "Kinki",
    "Chugoku-Shikoku",
    "Kyushu",
]


def normalize_prefecture_name(raw_prefecture: str) -> str:
    """Normalize an English prefecture name to its canonical form.

    Input is expected in English (case-insensitive, surrounding whitespace
    tolerated), e.g. "tokyo" -> "Tokyo". Returns "" for an empty string; an
    unrecognized value is returned stripped and unchanged so downstream code
    can detect unmapped values.

    Real survey data (whose prefecture column is Japanese) is expected to be
    translated to these English names during upstream preprocessing, before it
    is read by this pipeline (see data/README.md).
    """
    pref = raw_prefecture.strip()
    if not pref:
        return ""
    if pref in PREFECTURE_TO_JANIS_REGION:
        return pref
    english_by_lower = {name.lower(): name for name in PREFECTURE_TO_JANIS_REGION}
    return english_by_lower.get(pref.lower(), pref)


def load_survey() -> pd.DataFrame:
    """Load the survey response CSV."""
    return pd.read_csv(SURVEY_CSV_PATH)


def load_mapping() -> pd.DataFrame:
    """Load the question-response mapping CSV."""
    return pd.read_csv(MAPPING_CSV_PATH)


def build_response_mapper(
    df_mapping: pd.DataFrame,
    question_number: str,
) -> dict:
    """Return a dict that maps numeric Date ID -> English response label."""
    subset = df_mapping[df_mapping["Question Number"] == question_number]
    return pd.Series(
        subset["Response"].values,
        index=subset["Date ID"],
    ).to_dict()


def ordered_labels_for_question(
    df_mapping: pd.DataFrame,
    question_number: str,
) -> list[str]:
    """Return response labels sorted by their leading number (e.g. '1. ...')."""
    subset = df_mapping[df_mapping["Question Number"] == question_number]
    subset = subset.dropna(subset=["Response"]).copy()
    subset["_sort_key"] = (
        subset["Response"].str.extract(r"^(\d+)", expand=False).astype(int)
    )
    return subset.sort_values("_sort_key")["Response"].tolist()
