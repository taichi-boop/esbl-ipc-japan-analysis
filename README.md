# ESBL-IPC Japan Survey - Analysis Code

Analysis and figure/table-generation code for the study:

> **National Assessment of Hospital Infection Prevention and Control Strategies
> for ESBL-producing Organisms in Japan: A Cross-Sectional Survey of Hospitals
> Participating in a Nationwide Infection Surveillance Platform.**

This repository is released for **transparency and reproducibility**. It contains
the Python code used to produce the figures, tables, and statistical analyses
reported in the manuscript.

**Versioning and DOI:** On publication, a tagged release will be archived on
[Zenodo](https://zenodo.org/) and assigned a persistent DOI. The manuscript's
Data and Code Availability statement will cite both the GitHub repository URL
and the Zenodo DOI. Until then, use the latest commit on the default branch;
update `CITATION.cff` (`repository-code`, `doi`) after the Zenodo record is
created.

## Scope

This repository intentionally contains **code only**. It does **not** contain:

- Individual facility-level survey data (subject to the study's ethical-approval
  conditions; not publicly released - see `data/README.md`).
- The manuscript, cover letter, supplementary files, references, slides, or
  posters.

Because the input data are not distributed, the pipeline is verified end-to-end
using a small **synthetic sample** produced by `scripts/generate_sample_data.py`.

## Repository structure

```
.
|-- main.py                         # entry point: figures + tables (+ optional analyses)
|-- src/
|   |-- config.py                   # paths, question<->column maps, plot styling
|   |-- data_loader.py              # CSV loading; prefecture -> JANIS region mapping
|   |-- plot_bar.py                 # single-select bar charts (Q1, Q2, Q4-Q11)
|   |-- plot_upset.py               # multi-select UpSet plot (Q3)
|   |-- table_generator.py          # summary tables
|   |-- bed_size_association.py     # chi-square + Benjamini-Hochberg FDR
|   |-- nonresponse_bias.py         # responder vs non-responder SMD
|   `-- inter_rater_agreement.py    # free-text coding Cohen's kappa
|-- scripts/
|   |-- generate_sample_data.py     # create minimal synthetic input CSVs
|   |-- build_bed_size_association_report.py
|   |-- build_nonresponse_bias_report.py
|   |-- build_inter_rater_agreement.py
|   `-- format_table1_manuscript_excel.py
|-- data/README.md                  # expected data layout (no data included)
|-- requirements.txt
|-- CITATION.cff
`-- LICENSE                         # MIT
```

## Requirements & setup

Python 3.11+ (developed on 3.13).

```bash
python -m venv venv
# Windows: venv\Scripts\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
```

## Data availability

The exact (Japanese) input file names are defined in `src/config.py`. The data
themselves are not included in this repository. Aggregated data are held by the
corresponding author and can be made available on reasonable request, subject to
approval by the J-SIPHE secretariat. See `data/README.md` for the expected file
layout and column schema.

## How to run

### 1) Smoke test with synthetic data

```bash
python scripts/generate_sample_data.py     # writes minimal synthetic CSVs
python main.py                              # figures + tables into output/runs/<timestamp>/
```

### 2) Full pipeline (with real data placed as in data/README.md)

```bash
python main.py                 # all figures and tables
python main.py --nonresponse   # + non-response bias (SMD) analysis
python main.py --association   # + bed-size association (chi-square + BH-FDR)
```

### 3) Individual analysis reports

```bash
python scripts/build_bed_size_association_report.py
python scripts/build_nonresponse_bias_report.py
python scripts/build_inter_rater_agreement.py
```

> Note: the first two reports run on the synthetic sample. In contrast,
> `build_inter_rater_agreement.py` requires the manual free-text coding worksheet,
> which is **not** part of the synthetic sample (see
> `scripts/generate_sample_data.py`); it runs only against the original study data.

## Outputs mapped to the manuscript

| Manuscript item | Produced by | Question |
|---|---|---|
| Figure 1 | `plot_upset.py` (UpSet) | Q3 surveillance data sources |
| Figure 2 | `plot_bar.py` (stacked) | Q4 taxonomic scope by bed size |
| Figure 3 | `plot_bar.py` | Q5 IPC precautions (ESBL-E. coli) |
| Figure 4 | `plot_bar.py` | Q8 discontinuation criteria |
| Table I | `table_generator.py` / `format_table1_manuscript_excel.py` | summary |
| Appendix S1 | `nonresponse_bias.py` | non-response SMD |
| Appendix S2 | `bed_size_association.py` | chi-square + BH-FDR |
| Inter-rater kappa | `inter_rater_agreement.py` | free-text coding |

Figures are written under `output/runs/<timestamp>/` and named by question; the
manuscript figure numbering (1-4) follows first-citation order in the text.

## Reproducibility notes

- Each run writes `run_metadata.json` (UTC timestamp, input paths, row counts).
- Statistical methods: Pearson chi-square with Benjamini-Hochberg FDR control at
  0.05 (bed-size associations); standardized mean differences (non-response);
  Cohen's kappa (free-text inter-rater agreement).
- Analyses use Python with pandas, numpy, scipy, matplotlib, upsetplot, openpyxl.

## Citation

If you use this code, please cite:

1. The peer-reviewed manuscript (citation details on publication).
2. This repository — see `CITATION.cff`. After Zenodo registration, cite the
   DOI (recommended for reproducibility).

## Declaration of AI assistance

Generative AI (Anthropic Claude) assisted with English-language editing and with
coding of the analysis and figure-generation scripts. The authors reviewed and
edited all content and take full responsibility for it.

## License

Released under the MIT License (see `LICENSE`).

Copyright (c) 2026 **Taichi Tajima**, Japan Institute for Health Security,
National Center for Global Health and Medicine, AMR Clinical Reference Center.
