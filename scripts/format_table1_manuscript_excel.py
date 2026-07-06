"""Table 1のCSVを投稿向けExcel体裁へ整形する。"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Literal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


BODY_FONT = Font(color="000000", bold=False, name="Calibri", size=10)
THIN_BORDER = Border(
    left=Side(style="thin", color="D9D9D9"),
    right=Side(style="thin", color="D9D9D9"),
    top=Side(style="thin", color="D9D9D9"),
    bottom=Side(style="thin", color="D9D9D9"),
)
MEDIUM_BORDER = Border(
    left=Side(style="medium", color="000000"),
    right=Side(style="medium", color="000000"),
    top=Side(style="medium", color="000000"),
    bottom=Side(style="medium", color="000000"),
)
HEADER_MONO_BORDER = Border(
    left=Side(style="medium", color="000000"),
    right=Side(style="medium", color="000000"),
    top=Side(style="medium", color="000000"),
    bottom=Side(style="thick", color="000000"),
)


def _build_style_tokens(style: Literal["color", "bw", "mono"]) -> dict[str, object]:
    """指定スタイルに応じた塗り・文字の設定を返す。"""
    if style == "mono":
        no_fill = PatternFill(fill_type=None)
        return {
            "header_fill": no_fill,
            "header_font": Font(color="000000", bold=True, name="Calibri", size=11),
            "section_fill": no_fill,
            "footnote_fill": no_fill,
            "header_border": HEADER_MONO_BORDER,
            "body_border": THIN_BORDER,
            "section_border": MEDIUM_BORDER,
            "footnote_border": MEDIUM_BORDER,
        }

    if style == "bw":
        return {
            "header_fill": PatternFill(fill_type="solid", fgColor="D9D9D9"),
            "header_font": Font(color="000000", bold=True, name="Calibri", size=11),
            "section_fill": PatternFill(fill_type="solid", fgColor="F2F2F2"),
            "footnote_fill": PatternFill(fill_type="solid", fgColor="FFFFFF"),
            "header_border": THIN_BORDER,
            "body_border": THIN_BORDER,
            "section_border": THIN_BORDER,
            "footnote_border": THIN_BORDER,
        }

    return {
        "header_fill": PatternFill(fill_type="solid", fgColor="1F4E78"),
        "header_font": Font(color="FFFFFF", bold=True, name="Calibri", size=11),
        "section_fill": PatternFill(fill_type="solid", fgColor="E9EFF7"),
        "footnote_fill": PatternFill(fill_type="solid", fgColor="F2F2F2"),
        "header_border": THIN_BORDER,
        "body_border": THIN_BORDER,
        "section_border": THIN_BORDER,
        "footnote_border": THIN_BORDER,
    }


def _read_csv_rows(csv_path: Path) -> list[list[str]]:
    """CSV行を文字列で読み込む。"""
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        return [list(row) for row in reader]


def _apply_layout(ws, headers: list[str]) -> None:
    """列幅・固定行・フィルタを設定する。"""
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    normalized_headers = [h.strip().lower() for h in headers]
    if normalized_headers == ["domain", "what this measures", "result"]:
        column_widths = [30, 52, 78]
    elif normalized_headers == ["section", "variable", "n (%)", "interpretation"]:
        column_widths = [30, 42, 68, 34]
    else:
        column_widths = [max(20, min(80, len(h) * 2 + 10)) for h in headers]

    for idx, width in enumerate(column_widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width


def _style_cells(
    ws, max_row: int, max_col: int, style_tokens: dict[str, object]
) -> None:
    """ヘッダーと本文のセルスタイルを適用する。"""
    for col in range(1, max_col + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = style_tokens["header_fill"]
        cell.font = style_tokens["header_font"]
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
        cell.border = style_tokens["header_border"]

    for row in range(2, max_row + 1):
        section_value = str(ws.cell(row=row, column=1).value or "")
        is_footnote = section_value == "Footnote"
        for col in range(1, max_col + 1):
            cell = ws.cell(row=row, column=col)
            cell.font = BODY_FONT
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = style_tokens["body_border"]
            if is_footnote:
                cell.fill = style_tokens["footnote_fill"]
                cell.border = style_tokens["footnote_border"]
            elif col == 1:
                cell.fill = style_tokens["section_fill"]
                cell.border = style_tokens["section_border"]


def _merge_section_cells(ws, max_row: int, *, enabled: bool) -> None:
    """連続するSectionセルを縦結合して可読性を高める。"""
    if not enabled:
        return

    start_row = 2
    while start_row <= max_row:
        section = ws.cell(start_row, 1).value
        end_row = start_row
        while end_row + 1 <= max_row and ws.cell(end_row + 1, 1).value == section:
            end_row += 1
        if end_row > start_row and section != "Footnote":
            ws.merge_cells(
                start_row=start_row, start_column=1, end_row=end_row, end_column=1
            )
            ws.cell(start_row, 1).alignment = Alignment(
                horizontal="center",
                vertical="center",
                wrap_text=True,
            )
        start_row = end_row + 1


def _adjust_row_heights(ws, max_row: int, max_col: int) -> None:
    """セル文字量に応じて行高を調整する。"""
    ws.row_dimensions[1].height = 24
    for row in range(2, max_row + 1):
        max_len = 0
        for col in range(1, max_col + 1):
            value = str(ws.cell(row=row, column=col).value or "")
            max_len = max(max_len, len(value))
        ws.row_dimensions[row].height = min(120, max(20, (max_len // 9 + 1) * 11))


def format_table1_csv_to_xlsx(
    input_csv: Path,
    output_xlsx: Path,
    style: Literal["color", "bw", "mono"] = "color",
) -> None:
    """Table1 CSVを投稿向け体裁のExcelとして保存する。"""
    rows = _read_csv_rows(input_csv)
    if not rows:
        raise ValueError(f"Input CSV is empty: {input_csv}")

    style_tokens = _build_style_tokens(style)
    wb = Workbook()
    ws = wb.active
    ws.title = "Table 1"
    for row in rows:
        ws.append(row)

    max_row = ws.max_row
    max_col = ws.max_column
    headers = [
        str(ws.cell(row=1, column=col).value or "").strip()
        for col in range(1, max_col + 1)
    ]
    _apply_layout(ws, headers=headers)
    _style_cells(ws, max_row=max_row, max_col=max_col, style_tokens=style_tokens)
    _merge_section_cells(
        ws,
        max_row=max_row,
        enabled=bool(headers) and headers[0].lower() == "section",
    )
    _adjust_row_heights(ws, max_row=max_row, max_col=max_col)

    output_xlsx.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_xlsx)
    print(f"Saved: {output_xlsx}")


def main() -> None:
    """CLIエントリポイント。"""
    parser = argparse.ArgumentParser(
        description="Format Table1_manuscript_ready.csv into publication-style Excel.",
    )
    parser.add_argument("--input-csv", type=Path, required=True, help="Input CSV path.")
    parser.add_argument(
        "--output-xlsx", type=Path, required=True, help="Output XLSX path."
    )
    parser.add_argument(
        "--style",
        choices=["color", "bw", "mono"],
        default="color",
        help="Excelスタイル。color:カラー、bw:白黒、mono:背景色なし厳格モノクロ。",
    )
    args = parser.parse_args()

    format_table1_csv_to_xlsx(args.input_csv, args.output_xlsx, style=args.style)


if __name__ == "__main__":
    main()
