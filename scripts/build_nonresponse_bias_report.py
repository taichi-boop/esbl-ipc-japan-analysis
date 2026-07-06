"""
非回答バイアス評価（検定なし版）を実行するCLIスクリプト。
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.nonresponse_bias import run_nonresponse_bias_analysis


def _parse_args() -> argparse.Namespace:
    """CLI引数を解釈する。"""
    parser = argparse.ArgumentParser(
        description="送付先/回答施設の突合による非回答バイアス記述 + SMDレポートを生成します。"
    )
    parser.add_argument(
        "--run-id",
        type=str,
        default=None,
        help="出力先タイムスタンプ（例: 20260327_230921）。未指定時は現在時刻を使用します。",
    )
    return parser.parse_args()


def _parse_run_id(run_id: str | None) -> datetime | None:
    """run_id文字列をdatetimeに変換する。"""
    if run_id is None:
        return None
    return datetime.strptime(run_id, "%Y%m%d_%H%M%S")


def _to_rel_or_abs(path: Path) -> str:
    """表示用に相対パス優先で整形する。"""
    repo_root = Path(__file__).resolve().parent.parent
    try:
        return str(path.resolve().relative_to(repo_root))
    except ValueError:
        return str(path.resolve())


def main() -> None:
    """エントリーポイント。"""
    args = _parse_args()
    timestamp = _parse_run_id(args.run_id)
    outputs = run_nonresponse_bias_analysis(timestamp=timestamp)

    print("Generated non-response bias analysis outputs:")
    for key in [
        "processed_frame",
        "analysis_output_dir",
        "region_summary",
        "bed_category_summary",
        "bed_descriptives",
        "smd_summary",
        "analysis_notes",
    ]:
        print(f"- {key}: {_to_rel_or_abs(outputs[key])}")


if __name__ == "__main__":
    main()
