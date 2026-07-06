"""
病床規模 × 方針選択ドメインの関連性解析レポートを生成する CLI スクリプト。
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.bed_size_association import run_bed_size_association_analysis


def _parse_args() -> argparse.Namespace:
    """CLI 引数を解釈する。"""
    parser = argparse.ArgumentParser(
        description=(
            "病床規模 × 方針選択カテゴリのカイ二乗検定（BH-FDR 補正）を実行します。"
        )
    )
    parser.add_argument(
        "--run-id",
        type=str,
        default=None,
        help="出力先タイムスタンプ（例: 20260419_120000）。未指定時は現在時刻を使用。",
    )
    return parser.parse_args()


def _parse_run_id(run_id: str | None) -> datetime | None:
    """run_id 文字列を datetime に変換する。"""
    if run_id is None:
        return None
    return datetime.strptime(run_id, "%Y%m%d_%H%M%S")


def _to_rel_or_abs(path: Path) -> str:
    """表示用に相対パスを優先して整形する。"""
    repo_root = Path(__file__).resolve().parent.parent
    try:
        return str(path.resolve().relative_to(repo_root))
    except ValueError:
        return str(path.resolve())


def main() -> None:
    """エントリーポイント。"""
    args = _parse_args()
    timestamp = _parse_run_id(args.run_id)
    outputs = run_bed_size_association_analysis(timestamp=timestamp)

    print("Generated bed-size association analysis outputs:")
    for key in [
        "analysis_output_dir",
        "chi_square_summary",
        "crosstabs_dir",
        "analysis_notes",
    ]:
        print(f"- {key}: {_to_rel_or_abs(outputs[key])}")


if __name__ == "__main__":
    main()
