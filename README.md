# myrepo

A small Python + R pipeline that tests the GitHub connection end to end: it
generates and analyzes a synthetic employee-engagement survey, then publishes
an HTML report from GitHub Actions.

## Pipeline

| Step | Language | Script | Output |
|---|---|---|---|
| 1. Generate | Python | `python/generate_survey.py` | `data/survey_raw.csv` (Qualtrics-style export) |
| 2. Clean | Python | `python/clean_survey.py` | `data/survey_clean.csv`, `items.csv`, `cleaning_log.json` |
| 3. Analyze | R | `R/analyze_survey.R` | Cronbach's α, department means, OLS regression, two charts |
| 4. Report | Python | `python/build_report.py` | `output/report.html`, `output/summary.md` |

## Run locally

Requires Python 3.10+ (standard library only) and R with `ggplot2`.

```bash
./run_all.sh
open output/report.html
```

## Run on GitHub

`.github/workflows/survey-report.yml` runs on every push to `main` or `claude/**`
and on manual dispatch. Headline numbers appear on the run's summary page; the
full report is in the `survey-report` artifact.

## Known simulation parameters

The data are seeded (`SEED = 2026`), so you can check the analysis against the
true effects: tenure +0.03 per year; departments relative to Operations:
Finance +0.15, HR +0.35, IT −0.10, Sales −0.30 (on the latent scale, before
Likert rounding and clipping).
