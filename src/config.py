"""
Project-wide configuration: paths and question definitions.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Directory paths (relative to repository root)
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent


DATA_ANONYMIZED_DIR = ROOT_DIR / "data" / "anonymized"
OUTPUT_DIR = ROOT_DIR / "output"
OUTPUT_RUNS_DIR = OUTPUT_DIR / "runs"
LATEST_RUN_POINTER_PATH = OUTPUT_RUNS_DIR / "LATEST"


def make_run_dir(timestamp: datetime | None = None) -> Path:
    """Create and return a timestamped run directory: output/runs/YYYYMMDD_HHMMSS/."""
    ts = timestamp or datetime.now()
    run_dir = OUTPUT_RUNS_DIR / ts.strftime("%Y%m%d_%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


# ---------------------------------------------------------------------------
# Input CSV files
# ---------------------------------------------------------------------------
SURVEY_CSV_PATH = (
    DATA_ANONYMIZED_DIR
    / "processed"
    / "survey_responses_20250922.csv"
)
MAPPING_CSV_PATH = DATA_ANONYMIZED_DIR / "processed" / "question_response_mapping.csv"
RESPONSE_LIST_CSV_PATH = (
    DATA_ANONYMIZED_DIR / "processed" / "responding_facility_list.csv"
)
FACILITY_LIST_CSV_PATH = DATA_ANONYMIZED_DIR / "raw" / "20241119_facility_master.csv"

# ---------------------------------------------------------------------------
# Question -> column-name mapping (single-select questions for bar charts)
# ---------------------------------------------------------------------------
SINGLE_SELECT_QUESTIONS: dict[str, str] = {
    "Q1": "Identification Criteria for Surveillance of ESBL-producing E. coli",
    "Q2": "Comparative Surveillance Policy: ESBL-K. pneumoniae vs. E. coli",
    "Q4": "Taxonomic Scope of ESBL Surveillance",
    "Q5": "Standard IPC Precautions for ESBL-E. coli",
    "Q6": "Standard IPC Precautions for ESBL-K. pneumoniae",
    "Q7": "Time to Implementation of IPC Measures",
    "Q8": "Criteria for Discontinuation of Contact Precautions (De-isolation Policy)",
    "Q9": "IPC Policy Trend for ESBL-E. coli",
    "Q10": "IPC Policy Trend for ESBL-K. pneumoniae",
    "Q11": "Biggest Challenges to IPC Implementation",
}

# ---------------------------------------------------------------------------
# Multi-select question (for UpSet plot)
# ---------------------------------------------------------------------------
MULTI_SELECT_QUESTION_NUM = "Q3"
MULTI_SELECT_COLUMN = (
    "Data Sources for ESBL Organism Surveillance (Select all that apply)"
)
MULTI_SELECT_CHOICE_MAP: dict[str, str] = {
    "1": "1. Laboratory-driven notifications",
    "2": "2. Reporting from the clinical setting (e.g., notifications from the ward)",
    "3": "3. Information upon inter-facility transfer",
    "4": "4. Automated extraction via electronic surveillance system",
}


# ---------------------------------------------------------------------------
# Plot settings
# ---------------------------------------------------------------------------
def apply_matplotlib_publication_font() -> None:
    """Set the figure font to sans-serif (Arial / Helvetica preferred) for journal submission."""
    import matplotlib as mpl

    mpl.rcParams["font.family"] = "sans-serif"
    mpl.rcParams["font.sans-serif"] = [
        "Arial",
        "Helvetica",
        "Helvetica Neue",
        "Liberation Sans",
        "DejaVu Sans",
    ]
    # Prevent the minus sign from rendering as a garbled glyph (applies to numeric axes).
    mpl.rcParams["axes.unicode_minus"] = False


def apply_matplotlib_journal_style() -> None:
    """Unify default font, axis, and legend styles for publication figures (shared by all figures)."""
    import matplotlib as mpl

    apply_matplotlib_publication_font()
    mpl.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#333333",
            "axes.linewidth": 0.9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": False,
            "legend.frameon": False,
            "xtick.direction": "out",
            "ytick.direction": "out",
            "xtick.major.width": 0.9,
            "ytick.major.width": 0.9,
            "lines.linewidth": 1.2,
        }
    )


# Okabe-Ito colorblind-safe palette (for ordered categories).
# Source: Wong, Nat. Methods 2011; https://jfly.uni-koeln.de/color/
OKABE_ITO_HEX: tuple[str, ...] = (
    "#0072B2",  # blue
    "#E69F00",  # orange
    "#009E73",  # bluish green
    "#D55E00",  # vermillion
    "#CC79A7",  # reddish purple
    "#F0E442",  # yellow
    "#56B4E9",  # sky blue
    "#000000",  # black
)

# For single-series horizontal bar charts (Okabe-Ito blue).
BAR_HORIZONTAL_FACE_COLOR: str = OKABE_ITO_HEX[0]
BAR_HORIZONTAL_EDGE_COLOR: str = "#222222"

# On-figure title for manuscript output (*_manuscript.png). Keep it short (one line)
# to avoid duplicating the figure legend.
MANUSCRIPT_BAR_SUPERTITLE_BY_QUESTION: dict[str, str] = {
    "Q1": "Q1: Surveillance case definition",
    "Q2": "Q2: Inter-species surveillance policy (Kp vs Ec)",
    "Q4": "Q4: Taxonomic surveillance scope",
    "Q5": "Q5: IPC precautions (ESBL-E. coli)",
    "Q6": "Q6: IPC precautions (ESBL-K. pneumoniae)",
    "Q7": "Q7: Time to IPC implementation",
    "Q8": "Q8: De-isolation criteria",
    "Q9": "Q9: IPC policy trend (ESBL-E. coli)",
    "Q10": "Q10: IPC policy trend (ESBL-K. pneumoniae)",
    "Q11": "Q11: IPC implementation barriers",
}

MANUSCRIPT_Q4_STACKED_SUPERTITLE: str = (
    "Q4: Taxonomic scope by hospital size (stacked %)"
)
MANUSCRIPT_Q3_UPSET_SUPERTITLE: str = "Q3: ESBL surveillance data sources"


def manuscript_bar_suptitle(question_number: str) -> str:
    """Return the short manuscript title for a single-select bar chart."""
    if question_number not in MANUSCRIPT_BAR_SUPERTITLE_BY_QUESTION:
        raise KeyError(f"No manuscript suptitle for question: {question_number}")
    return MANUSCRIPT_BAR_SUPERTITLE_BY_QUESTION[question_number]


FIGURE_DPI = 300
BAR_CHART_FIGSIZE = (10.5, 7.0)
LABEL_WRAP_WIDTH = 60
TITLE_WRAP_WIDTH = 80
UPSET_LABEL_WRAP_WIDTH = 45

# Readability settings for bar charts (shared across all outputs).
BAR_WIDTH = 0.72
BAR_PLOT_WIDTH_RATIO = 0.97
BAR_XLIM_RATIO = 1.30
BAR_VALUE_LABEL_OFFSET_RATIO = 0.006
BAR_TITLE_FONTSIZE = 24
BAR_AXIS_LABEL_FONTSIZE = 20
BAR_TICK_FONTSIZE = 18
BAR_VALUE_LABEL_FONTSIZE = 17
