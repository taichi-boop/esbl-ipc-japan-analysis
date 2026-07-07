# Data (not included)

Individual facility-level survey data are **not distributed** with this
repository, consistent with the study's ethical-approval conditions. Aggregated
data are held by the corresponding author and can be made available on
reasonable request, subject to approval by the J-SIPHE secretariat.

To verify the pipeline without the real data, generate a minimal synthetic
sample:

```bash
python scripts/generate_sample_data.py
```

The pipeline expects **analysis-ready input in English**: English column headers
and English prefecture names. Original survey data whose prefecture column is in
Japanese should be translated to this English schema during upstream preprocessing
before it is read here.

## Expected layout

Exact file names are defined in `src/config.py`.

```
data/
  anonymized/
    processed/
      <survey responses>.csv          # one row per responding facility
      <question-response mapping>.csv  # columns: Question Number, Date ID, Response
      <response facility list>.csv     # required for --nonresponse
    raw/
      <facility master list>.csv/.xlsx # required for --nonresponse
```

## Column schema (survey responses)

- `medical_institution_code` : anonymised facility identifier
- `number_of_beds`           : integer bed count
- `prefecture`               : prefecture name in English canonical form
  (e.g. `Tokyo`); mapped to JANIS region.
- Single-select policy items  : one column per question, keyed by the English
  labels in `SINGLE_SELECT_QUESTIONS` (Q1, Q2, Q4-Q11); values are option codes.
- Multi-select item (Q3)      : one column (`MULTI_SELECT_COLUMN`) whose value is
  a ';'-joined list of selected option codes (e.g. "1;2;4").

## Question-response mapping

- `Question Number` : e.g. "Q1", "Q5"
- `Date ID`         : integer option code
- `Response`        : English response label, prefixed by its number ("1. ...")
