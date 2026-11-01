"""Step 1 (Python): generate a synthetic employee-engagement survey.

The output mimics a Qualtrics CSV export:
  * row 1 = column names, row 2 = question text, row 3 = ImportId JSON
  * Likert answers are exported as text labels ("Strongly agree", ...)
  * some respondents did not finish, some items are skipped
  * Q7 is negatively worded (reverse-coded)

Standard library only, seeded so every run is identical.
"""

import csv
import json
import random
from pathlib import Path

SEED = 2026
N_RESPONDENTS = 500
OUT = Path("data/survey_raw.csv")

LABELS = ["Strongly disagree", "Disagree", "Neither agree nor disagree",
          "Agree", "Strongly agree"]

ITEMS = {
    "Q1": "I understand how my work contributes to the organization's goals.",
    "Q2": "I have the tools and resources I need to do my job well.",
    "Q3": "My manager gives me useful feedback.",
    "Q4": "I feel recognized for good work.",
    "Q5": "I see opportunities to grow my career here.",
    "Q6": "My team collaborates effectively.",
    "Q7": "I often think about leaving this organization.",  # reverse-coded
    "Q8": "I would recommend this organization as a place to work.",
    "Q9": "Leadership communicates openly about changes.",
    "Q10": "I am proud to work here.",
}
REVERSE = {"Q7"}

# True department effects on the latent engagement scale (Operations = baseline).
DEPT_EFFECT = {"Operations": 0.0, "Finance": 0.15, "HR": 0.35,
               "IT": -0.10, "Sales": -0.30}
TENURE_SLOPE = 0.03     # engagement change per year of tenure
P_SKIP_ITEM = 0.03      # chance any single item is left blank
P_UNFINISHED = 0.05     # chance a respondent abandons the survey


def likert(latent: float, rng: random.Random) -> int:
    """Map a latent score to a 1-5 response with item-level noise."""
    return max(1, min(5, round(3.3 + latent + rng.gauss(0, 0.75))))


def main() -> None:
    rng = random.Random(SEED)
    OUT.parent.mkdir(parents=True, exist_ok=True)

    cols = ["ResponseId", "Finished", "Department", "Tenure"] + list(ITEMS)
    question_row = ["Response ID", "Finished", "Which department do you work in?",
                    "How many years have you worked here?"] + list(ITEMS.values())
    import_row = [json.dumps({"ImportId": c}) for c in cols]

    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerows([cols, question_row, import_row])
        for i in range(N_RESPONDENTS):
            dept = rng.choice(list(DEPT_EFFECT))
            tenure = round(min(30.0, rng.expovariate(1 / 6)), 1)
            latent = (DEPT_EFFECT[dept] + TENURE_SLOPE * (tenure - 6)
                      + rng.gauss(0, 0.6))
            finished = rng.random() > P_UNFINISHED
            answers = []
            for j, q in enumerate(ITEMS):
                # unfinished respondents drop off partway through
                if (not finished and j >= 4) or rng.random() < P_SKIP_ITEM:
                    answers.append("")
                    continue
                score = likert(latent, rng)
                if q in REVERSE:  # engaged people DISagree with a negative item
                    score = 6 - score
                answers.append(LABELS[score - 1])
            w.writerow([f"R_{i:05d}", str(finished).upper(), dept, tenure] + answers)

    print(f"[generate] wrote {N_RESPONDENTS} responses -> {OUT}")


if __name__ == "__main__":
    main()
