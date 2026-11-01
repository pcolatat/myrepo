"""Step 2 (Python): clean the Qualtrics-style export into an analysis-ready file.

  * drops the two extra Qualtrics header rows
  * drops respondents who did not finish
  * converts text labels to 1-5 codes (blank -> NA)
  * reverse-codes negatively worded items
Writes data/survey_clean.csv, data/items.csv and data/cleaning_log.json.
"""

import csv
import json
from pathlib import Path

RAW = Path("data/survey_raw.csv")
CLEAN = Path("data/survey_clean.csv")
ITEMS_OUT = Path("data/items.csv")
LOG = Path("data/cleaning_log.json")

CODES = {"Strongly disagree": 1, "Disagree": 2, "Neither agree nor disagree": 3,
         "Agree": 4, "Strongly agree": 5}
REVERSE = {"Q7"}


def main() -> None:
    with RAW.open(newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    header, question_text, _import_ids, data = rows[0], rows[1], rows[2], rows[3:]
    items = [c for c in header if c.startswith("Q")]
    idx = {c: header.index(c) for c in header}

    kept, n_unfinished, n_missing_cells = [], 0, 0
    for r in data:
        if r[idx["Finished"]] != "TRUE":
            n_unfinished += 1
            continue
        out = {"ResponseId": r[idx["ResponseId"]],
               "Department": r[idx["Department"]],
               "Tenure": r[idx["Tenure"]]}
        for q in items:
            label = r[idx[q]]
            if label == "":
                out[q] = "NA"
                n_missing_cells += 1
                continue
            code = CODES[label]
            out[q] = 6 - code if q in REVERSE else code
        kept.append(out)

    with CLEAN.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["ResponseId", "Department", "Tenure"] + items)
        w.writeheader()
        w.writerows(kept)

    with ITEMS_OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item", "text", "reverse_coded"])
        for q in items:
            w.writerow([q, question_text[idx[q]], q in REVERSE])

    log = {"raw_responses": len(data), "dropped_unfinished": n_unfinished,
           "kept_responses": len(kept), "missing_item_cells": n_missing_cells,
           "reverse_coded_items": sorted(REVERSE)}
    LOG.write_text(json.dumps(log, indent=2))
    print(f"[clean] kept {len(kept)}/{len(data)} responses -> {CLEAN}")


if __name__ == "__main__":
    main()
