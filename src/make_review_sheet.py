# make_review_sheet.py
# The test set (make_test_claims.py) is built WITH CleanClaim's own note reader, so it cannot tell
# us how often the note reader itself is right. Only a human expert can. This makes a short sheet
# of real sentences from MTSamples notes and what CleanClaim read in each one, for an expert to grade.
# Run it from the main cleanclaim folder:  python src/make_review_sheet.py

import random
from pathlib import Path

import pandas as pd

from clinical_nlp import find_mentions
from load_notes import load_notes

OUTPUT = Path("data/processed/expert_review_sheet.csv")    # data/ is not pushed to GitHub
PER_GROUP = 20      # 20 "current" diagnoses + 20 that CleanClaim decided are NOT current

MEANING = {"present": "current diagnosis - code it", "possible": "uncertain (possible / probable / rule out)",
           "negated": "ruled out / denied - do not code", "history": "past history only - do not code",
           "family": "a relative's condition - do not code", "hypothetical": "only a risk / plan - do not code"}


def make_review_sheet(per_group=PER_GROUP, seed=42):
    rng = random.Random(seed)
    notes = load_notes().drop_duplicates(subset="transcription")
    current, not_current = [], []
    for index in notes.sample(frac=1, random_state=seed).index:
        mentions = [m for m in find_mentions(notes.loc[index, "transcription"]) if m["category"] == "dx"]
        if not mentions:
            continue
        m = rng.choice(mentions)                     # ONE sentence per note, so the sheet covers many notes
        row = {"specialty": notes.loc[index, "medical_specialty"], "sentence": m["sentence"].strip(),
               "diagnosis": m["condition"], "cleanclaim_says": MEANING[m["status"]],
               "expert_agrees (Y/N)": "", "expert_comment": ""}
        group = current if m["status"] == "present" else not_current
        if len(group) < per_group:
            group.append(row)
        if len(current) == len(not_current) == per_group:
            break

    sheet = pd.DataFrame(current + not_current).sample(frac=1, random_state=seed)   # mix them up
    sheet.insert(0, "item", range(1, len(sheet) + 1))
    return sheet


if __name__ == "__main__":
    sheet = make_review_sheet()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    sheet.to_csv(OUTPUT, index=False)
    print(f"Review sheet: {len(sheet)} sentences from {len(sheet)} different notes   saved to {OUTPUT}\n")
    print(sheet["cleanclaim_says"].value_counts().to_string())
    print("\nFirst 3 items:")
    for _, row in sheet.head(3).iterrows():
        print(f"  {row['item']}. [{row['diagnosis']}] {row['cleanclaim_says']}")
        print(f"     \"{row['sentence'][:150]}\"")