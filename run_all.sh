#!/usr/bin/env bash
# Run the full pipeline: Python (generate, clean) -> R (analyze) -> Python (report)
set -euo pipefail
cd "$(dirname "$0")"
python3 python/generate_survey.py
python3 python/clean_survey.py
Rscript R/analyze_survey.R
python3 python/build_report.py
echo "Done. Open output/report.html"
