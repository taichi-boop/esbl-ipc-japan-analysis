"""
Data loading and preprocessing utilities.
"""

from __future__ import annotations

import pandas as pd

from src.config import MAPPING_CSV_PATH, SURVEY_CSV_PATH

# ---------------------------------------------------------------------------
# Prefecture name helpers (shared by table_generator & nonresponse_bias)
# ---------------------------------------------------------------------------
PREFECTURE_TO_JANIS_REGION: dict[str, str] = {
    "北海道": "Hokkaido",
    "青森県": "Tohoku",
    "岩手県": "Tohoku",
    "宮城県": "Tohoku",
    "秋田県": "Tohoku",
    "山形県": "Tohoku",
    "福島県": "Tohoku",
    "茨城県": "Kanto-Shinetsu",
    "栃木県": "Kanto-Shinetsu",
    "群馬県": "Kanto-Shinetsu",
    "埼玉県": "Kanto-Shinetsu",
    "千葉県": "Kanto-Shinetsu",
    "東京都": "Kanto-Shinetsu",
    "神奈川県": "Kanto-Shinetsu",
    "新潟県": "Kanto-Shinetsu",
    "山梨県": "Kanto-Shinetsu",
    "長野県": "Kanto-Shinetsu",
    "富山県": "Tokai-Hokuriku",
    "石川県": "Tokai-Hokuriku",
    "岐阜県": "Tokai-Hokuriku",
    "静岡県": "Tokai-Hokuriku",
    "愛知県": "Tokai-Hokuriku",
    "三重県": "Tokai-Hokuriku",
    "福井県": "Kinki",
    "滋賀県": "Kinki",
    "京都府": "Kinki",
    "大阪府": "Kinki",
    "兵庫県": "Kinki",
    "奈良県": "Kinki",
    "和歌山県": "Kinki",
    "鳥取県": "Chugoku-Shikoku",
    "島根県": "Chugoku-Shikoku",
    "岡山県": "Chugoku-Shikoku",
    "広島県": "Chugoku-Shikoku",
    "山口県": "Chugoku-Shikoku",
    "徳島県": "Chugoku-Shikoku",
    "香川県": "Chugoku-Shikoku",
    "愛媛県": "Chugoku-Shikoku",
    "高知県": "Chugoku-Shikoku",
    "福岡県": "Kyushu",
    "佐賀県": "Kyushu",
    "長崎県": "Kyushu",
    "熊本県": "Kyushu",
    "大分県": "Kyushu",
    "宮崎県": "Kyushu",
    "鹿児島県": "Kyushu",
    "沖縄県": "Kyushu",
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
    """都道府県名の表記ゆれを最小限正規化する。"""
    pref = raw_prefecture.strip().replace(" ", "").replace("　", "")
    if not pref:
        return ""
    if pref in PREFECTURE_TO_JANIS_REGION:
        return pref

    short_name_map = {
        "東京": "東京都",
        "京都": "京都府",
        "大阪": "大阪府",
    }
    if pref in short_name_map:
        return short_name_map[pref]
    if pref == "北海道":
        return pref
    if pref.endswith(("都", "道", "府", "県")):
        return pref
    return f"{pref}県"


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
    """Return a dict that maps numeric Date ID → English response label."""
    subset = df_mapping[df_mapping["Question Number"] == question_number]
    return pd.Series(
        subset["Response"].values,
        index=subset["Date ID"],
    ).to_dict()


def ordered_labels_for_question(
    df_mapping: pd.DataFrame,
    question_number: str,
) -> list[str]:
    """Return response labels sorted by their leading number (e.g. '1. …')."""
    subset = df_mapping[df_mapping["Question Number"] == question_number]
    subset = subset.dropna(subset=["Response"]).copy()
    subset["_sort_key"] = (
        subset["Response"].str.extract(r"^(\d+)", expand=False).astype(int)
    )
    return subset.sort_values("_sort_key")["Response"].tolist()
