"""
Free-text coding inter-rater agreement (Cohen's kappa) analysis.
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

REPO_ROOT: Path = Path(__file__).resolve().parent.parent

WORKSHEET_PATH: Path = (
    REPO_ROOT
    / "data"
    / "anonymized"
    / "raw"
    / "(endo)inter_rater_coding_worksheet.xlsx"
)

# Rater-2 left the cell blank (unanswered); counted as a disagreement and later
# resolved in the expert adjudication meeting.
UNANSWERED_CODE: int = 0
MAIN_DATASET_PATH: Path = (
    REPO_ROOT
    / "data"
    / "anonymized"
    / "processed"
    / "ESBL\u306b\u5bfe\u3059\u308b\u611f\u67d3\u5bfe\u7b56\u30dd\u30ea\u30b7\u30fc\u306e"
    "\u30a2\u30f3\u30b1\u30fc\u30c8\u96c6\u8a0820250922.csv"
)
RESPONSE_LABELS_PATH: Path = (
    REPO_ROOT
    / "data"
    / "anonymized"
    / "processed"
    / "\u8cea\u554f\u56de\u7b54\u5bfe\u5fdc\u8868.csv"
)
UNANSWERED_LABEL: str = "(rater-2 unanswered; counted as disagreement)"

# Paper Q -> main dataset column (ASCII only)
QUESTION_COLUMN_MAP: dict[str, str] = {
    "Q1": "Identification Criteria for Surveillance of ESBL-producing E. coli",
    "Q3": "Data Sources for ESBL Organism Surveillance (Select all that apply)",
    "Q4": "Taxonomic Scope of ESBL Surveillance",
    "Q5": "Standard IPC Precautions for ESBL-E. coli",
    "Q6": "Standard IPC Precautions for ESBL-K. pneumoniae",
    "Q7": "Time to Implementation of IPC Measures",
    "Q8": "Criteria for Discontinuation of Contact Precautions (De-isolation Policy)",
    "Q9": "IPC Policy Trend for ESBL-E. coli",
    "Q10": "IPC Policy Trend for ESBL-K. pneumoniae",
    "Q11": "Biggest Challenges to IPC Implementation",
}

MULTISELECT_QUESTIONS: frozenset[str] = frozenset({"Q3"})


def cohens_kappa(rater1: list[int], rater2: list[int]) -> tuple[float, float]:
    """Cohen's kappa and simple agreement proportion."""
    a = np.array(rater1, dtype=int)
    b = np.array(rater2, dtype=int)
    categories = sorted(set(a.tolist()) | set(b.tolist()))
    observed = float((a == b).mean())
    expected = sum(
        float(np.mean(a == cat)) * float(np.mean(b == cat)) for cat in categories
    )
    if (1.0 - expected) == 0.0:
        return observed, float("nan")
    return observed, (observed - expected) / (1.0 - expected)


def _load_response_labels(path: Path) -> dict[tuple[str, int], str]:
    """Load English response labels keyed by (paper_q, category_no)."""
    try:
        df = pd.read_csv(path, encoding="utf-8-sig")
    except FileNotFoundError:
        logger.error(
            "\u5165\u529b\u30d5\u30a1\u30a4\u30eb\u304c\u898b\u3064\u304b\u308a\u307e\u305b\u3093: %s",
            path,
        )
        raise
    labels: dict[tuple[str, int], str] = {}
    for _, row in df.iterrows():
        q_id = str(row["Question Number"]).strip()
        date_id = pd.to_numeric(row["Date ID"], errors="coerce")
        if pd.isna(date_id):
            continue
        labels[(q_id, int(date_id))] = str(row["Response"]).strip()
    return labels


def _format_code_labels(
    paper_q: str,
    code_value: Any,
    labels: dict[tuple[str, int], str],
    *,
    unanswered: bool = False,
) -> str:
    """Map one or more category codes to English response label(s)."""
    if unanswered:
        return UNANSWERED_LABEL
    if paper_q in MULTISELECT_QUESTIONS:
        parts: list[str] = []
        for token in str(code_value).split(";"):
            token = token.strip()
            if not token:
                continue
            code = int(token)
            parts.append(labels.get((paper_q, code), f"unknown code {code}"))
        return " | ".join(parts) if parts else ""
    code = int(code_value)
    return labels.get((paper_q, code), f"unknown code {code}")


def _load_main_dataset(path: Path) -> pd.DataFrame:
    """Load the main coded dataset indexed by facility id."""
    try:
        df = pd.read_csv(path, encoding="utf-8-sig")
    except FileNotFoundError:
        logger.error(
            "\u5165\u529b\u30d5\u30a1\u30a4\u30eb\u304c\u898b\u3064\u304b\u308a\u307e\u305b\u3093: %s",
            path,
        )
        raise
    except pd.errors.ParserError as exc:
        logger.error(
            "CSV\u30d1\u30fc\u30b9\u306b\u5931\u6557\u3057\u307e\u3057\u305f: %s \u2014 %s",
            path,
            exc,
        )
        raise
    return df.set_index("id")


def _sheet_question_id(sheet_name: str) -> str | None:
    """Extract Paper Q id (e.g. Q5) from a worksheet sheet name."""
    if not sheet_name.startswith("Q"):
        return None
    q_num = ""
    for ch in sheet_name[1:]:
        if ch.isdigit():
            q_num += ch
        else:
            break
    return f"Q{q_num}" if q_num else None


def _read_worksheet_pairs(
    worksheet_path: Path,
    main_df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Read rater-2 codes from the worksheet and join with rater-1 (main dataset)."""
    try:
        xl = pd.ExcelFile(worksheet_path)
    except FileNotFoundError:
        logger.error(
            "\u30ef\u30fc\u30af\u30b7\u30fc\u30c8\u304c\u898b\u3064\u304b\u308a\u307e\u305b\u3093: %s",
            worksheet_path,
        )
        raise

    rows: list[dict[str, Any]] = []
    unanswered_rows = 0

    for sheet_name in xl.sheet_names:
        q_id = _sheet_question_id(sheet_name)
        if q_id is None or q_id not in QUESTION_COLUMN_MAP:
            continue

        raw = pd.read_excel(worksheet_path, sheet_name=sheet_name, header=None)
        header_row: int | None = None
        for idx in range(min(6, len(raw))):
            if str(raw.iloc[idx, 0]).strip() == "No.":
                header_row = idx
                break
        if header_row is None:
            logger.warning(
                "\u30b7\u30fc\u30c8 '%s' \u306b\u30d8\u30c3\u30c0\u884c\u304c\u898b\u3064\u304b\u308a\u307e\u305b\u3093\u3002\u30b9\u30ad\u30c3\u30d7\u3057\u307e\u3059\u3002",
                sheet_name,
            )
            continue

        data = raw.iloc[header_row + 1 :, [0, 1, 2, 3, 4]].copy()
        data.columns = [
            "row_no",
            "facility_id",
            "free_text",
            "rater2_code",
            "rater2_comment",
        ]
        data["row_no"] = pd.to_numeric(data["row_no"], errors="coerce")
        data["facility_id"] = pd.to_numeric(data["facility_id"], errors="coerce")
        data["rater2_code"] = pd.to_numeric(data["rater2_code"], errors="coerce")
        data = data.dropna(subset=["row_no", "facility_id"])
        data["facility_id"] = data["facility_id"].astype(int)

        col = QUESTION_COLUMN_MAP[q_id]
        for _, rec in data.iterrows():
            fid = int(rec["facility_id"])
            if fid not in main_df.index:
                logger.warning(
                    "\u65bd\u8a2did=%d \u304c\u30e1\u30a4\u30f3\u30c7\u30fc\u30bf\u306b\u3042\u308a\u307e\u305b\u3093 (Q=%s)",
                    fid,
                    q_id,
                )
                continue

            r2_val = rec["rater2_code"]
            is_unanswered = pd.isna(r2_val)
            # Unanswered rater-2 cells are counted as disagreements (sentinel code),
            # per the adjudication rule that blanks were resolved in the expert meeting.
            r2 = UNANSWERED_CODE if is_unanswered else int(r2_val)
            if is_unanswered:
                unanswered_rows += 1

            main_val = main_df.loc[fid, col]
            if q_id in MULTISELECT_QUESTIONS:
                main_codes = {
                    int(x.strip()) for x in str(main_val).split(";") if x.strip()
                }
                agree = (not is_unanswered) and (r2 in main_codes)
                rows.append(
                    {
                        "paper_q": q_id,
                        "facility_id": fid,
                        "free_text": (
                            str(rec["free_text"]).strip()
                            if pd.notna(rec["free_text"])
                            else ""
                        ),
                        "rater1_code": str(main_val),
                        "rater2_code": r2,
                        "rater2_comment": (
                            str(rec["rater2_comment"]).strip()
                            if pd.notna(rec["rater2_comment"])
                            else ""
                        ),
                        "agree": agree,
                        "rater2_unanswered": is_unanswered,
                        "analysis_type": "multiselect_concordance",
                    }
                )
            else:
                r1 = pd.to_numeric(main_val, errors="coerce")
                if pd.isna(r1):
                    continue
                r1_int = int(r1)
                rows.append(
                    {
                        "paper_q": q_id,
                        "facility_id": fid,
                        "free_text": (
                            str(rec["free_text"]).strip()
                            if pd.notna(rec["free_text"])
                            else ""
                        ),
                        "rater1_code": r1_int,
                        "rater2_code": r2,
                        "rater2_comment": (
                            str(rec["rater2_comment"]).strip()
                            if pd.notna(rec["rater2_comment"])
                            else ""
                        ),
                        "agree": (not is_unanswered) and (r1_int == r2),
                        "rater2_unanswered": is_unanswered,
                        "analysis_type": "single_select",
                    }
                )

    pairs = pd.DataFrame(rows)
    meta = {"rater2_unanswered_rows": unanswered_rows}
    return pairs, meta


def _summarise_pairs(pairs: pd.DataFrame) -> pd.DataFrame:
    """Build per-question and overall summary rows."""
    summary_rows: list[dict[str, Any]] = []

    single = pairs[pairs["analysis_type"] == "single_select"].copy()
    for q_id in sorted(single["paper_q"].unique()):
        sub = single[single["paper_q"] == q_id]
        r1 = sub["rater1_code"].astype(int).tolist()
        r2 = sub["rater2_code"].astype(int).tolist()
        n = len(sub)
        agreed = int(sub["agree"].sum())
        pct = 100.0 * agreed / n if n else float("nan")
        _, kappa = cohens_kappa(r1, r2)
        n_unanswered = int(sub["rater2_unanswered"].sum())
        note = (
            f"{n_unanswered} rater-2 unanswered entries counted as disagreements"
            if n_unanswered
            else ""
        )
        summary_rows.append(
            {
                "paper_q": q_id,
                "n": n,
                "n_agreed": agreed,
                "n_disagreed": n - agreed,
                "pct_agreement": round(pct, 1),
                "cohens_kappa": round(kappa, 3) if n > 1 else float("nan"),
                "metric": "cohens_kappa",
                "notes": note,
            }
        )

    multi = pairs[pairs["analysis_type"] == "multiselect_concordance"]
    if len(multi):
        n = len(multi)
        agreed = int(multi["agree"].sum())
        summary_rows.append(
            {
                "paper_q": "Q3",
                "n": n,
                "n_agreed": agreed,
                "n_disagreed": n - agreed,
                "pct_agreement": round(100.0 * agreed / n, 1),
                "cohens_kappa": float("nan"),
                "metric": "multiselect_concordance",
                "notes": "Rater-2 single code present in rater-1 multi-select set",
            }
        )

    if len(single):
        r1_pref = [
            f"{row.paper_q}_{int(row.rater1_code)}" for row in single.itertuples()
        ]
        r2_pref = [
            f"{row.paper_q}_{int(row.rater2_code)}" for row in single.itertuples()
        ]
        # item-prefixed pooled kappa: encode as hashable strings then map to ints
        labels = sorted(set(r1_pref) | set(r2_pref))
        label_to_int = {label: idx for idx, label in enumerate(labels)}
        r1_int = [label_to_int[x] for x in r1_pref]
        r2_int = [label_to_int[x] for x in r2_pref]
        n = len(single)
        agreed = int(single["agree"].sum())
        pct, kappa = cohens_kappa(r1_int, r2_int)
        summary_rows.append(
            {
                "paper_q": "Overall (single-select pooled)",
                "n": n,
                "n_agreed": agreed,
                "n_disagreed": n - agreed,
                "pct_agreement": round(100.0 * pct, 1),
                "cohens_kappa": round(kappa, 3),
                "metric": "cohens_kappa_pooled",
                "notes": "Item-prefixed category labels; excludes Q3 multi-select",
            }
        )

    return pd.DataFrame(summary_rows)


def _build_audit_list(
    pairs: pd.DataFrame,
    labels: dict[tuple[str, int], str],
) -> pd.DataFrame:
    """Build a co-author audit table with free text and code labels."""
    audit = pairs.copy()
    audit["rater1_label"] = audit.apply(
        lambda row: _format_code_labels(
            str(row["paper_q"]),
            row["rater1_code"],
            labels,
        ),
        axis=1,
    )
    audit["rater2_label"] = audit.apply(
        lambda row: _format_code_labels(
            str(row["paper_q"]),
            row["rater2_code"],
            labels,
            unanswered=bool(row["rater2_unanswered"]),
        ),
        axis=1,
    )
    column_order = [
        "paper_q",
        "facility_id",
        "free_text",
        "rater1_code",
        "rater1_label",
        "rater2_code",
        "rater2_label",
        "agree",
        "rater2_unanswered",
        "rater2_comment",
        "analysis_type",
    ]
    return audit[column_order].sort_values(
        ["paper_q", "facility_id"],
        kind="stable",
    )


def run_inter_rater_agreement_analysis(
    *,
    worksheet_path: Path = WORKSHEET_PATH,
    main_dataset_path: Path = MAIN_DATASET_PATH,
    timestamp: datetime | None = None,
) -> dict[str, Path]:
    """Run inter-rater agreement analysis and write CSV outputs."""
    ts = timestamp or datetime.now()
    run_id = ts.strftime("%Y%m%d_%H%M%S")
    out_dir = REPO_ROOT / "output" / "analysis" / run_id / "inter_rater_agreement"
    out_dir.mkdir(parents=True, exist_ok=True)

    logger.info(
        "\u8a55\u4fa1\u8005\u9593\u4e00\u81f4\u7387\u89e3\u6790\u3092\u958b\u59cb\u3057\u307e\u3059\u3002\u51fa\u529b\u5148: %s",
        out_dir,
    )

    main_df = _load_main_dataset(main_dataset_path)
    response_labels = _load_response_labels(RESPONSE_LABELS_PATH)
    pairs, meta = _read_worksheet_pairs(worksheet_path, main_df)
    summary = _summarise_pairs(pairs)
    audit = _build_audit_list(pairs, response_labels)

    pairs_path = out_dir / "inter_rater_agreement_pairs.csv"
    summary_path = out_dir / "inter_rater_agreement_summary.csv"
    audit_csv_path = out_dir / "inter_rater_agreement_audit.csv"
    audit_xlsx_path = out_dir / "inter_rater_agreement_audit.xlsx"
    notes_path = out_dir / "analysis_notes.txt"

    pairs.to_csv(pairs_path, index=False, encoding="utf-8-sig")
    summary.to_csv(summary_path, index=False, encoding="utf-8-sig")
    audit.to_csv(audit_csv_path, index=False, encoding="utf-8-sig")
    audit.to_excel(audit_xlsx_path, index=False, engine="openpyxl")

    notes_lines = [
        f"run_id: {run_id}",
        f"worksheet: {worksheet_path}",
        f"main_dataset: {main_dataset_path}",
        f"total_pairs: {len(pairs)}",
        f"rater2_unanswered_rows_counted_as_disagreement: {meta['rater2_unanswered_rows']}",
        "",
        "audit_list (co-author review only; not for publication):",
        f"- {audit_csv_path.name}",
        f"- {audit_xlsx_path.name}",
        "  Columns: paper_q, facility_id, free_text, rater1/rater2 codes and labels, agree.",
    ]
    notes_path.write_text("\n".join(notes_lines) + "\n", encoding="utf-8")

    logger.info(
        "\u89e3\u6790\u5b8c\u4e86: \u30da\u30a2\u6570=%d, \u30b5\u30de\u30ea\u30fc\u884c\u6570=%d, "
        "\u76e3\u67fb\u30ea\u30b9\u30c8\u884c\u6570=%d",
        len(pairs),
        len(summary),
        len(audit),
    )

    return {
        "analysis_output_dir": out_dir,
        "pairs_csv": pairs_path,
        "summary_csv": summary_path,
        "audit_csv": audit_csv_path,
        "audit_xlsx": audit_xlsx_path,
        "analysis_notes": notes_path,
    }
