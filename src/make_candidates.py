# make_candidates.py
# Suggests (note, diagnosis, code) pairs for the test set.
# You will check each pair by hand in Step 11.

import re
import pandas as pd

from load_icd10 import load_icd10_codes
from load_notes import load_notes
from sections import find_diagnosis
from match_codes import search_codes

OUTPUT_FILE = "data/test_set/candidates.csv"

# Split points: numbers like "1. ", semicolons, or full stops followed by a space
ITEM_SPLIT = re.compile(r"\d+\.\s+|;|\.\s+")


def split_items(diagnosis_text):
    """Split a diagnosis section into a list of short diagnosis phrases."""
    items = []
    for item in ITEM_SPLIT.split(diagnosis_text):
        item = item.strip(" .,")
        if 4 <= len(item) <= 60:
            items.append(item)
    return items


if __name__ == "__main__":
    codes = load_icd10_codes()
    notes = load_notes()

    # The same note can appear under several specialties - keep only one copy
    notes = notes.drop_duplicates(subset=["transcription"])
    print("Unique notes:", len(notes))

    rows = []
    for note_id, note in notes.iterrows():
        diagnosis_text = find_diagnosis(note["transcription"])
        if diagnosis_text is None:
            continue

        for item in split_items(diagnosis_text):
            matches = search_codes(codes, item)

            # Keep only items with a small choice of codes (2 to 10)
            if 2 <= len(matches) <= 10:
                for _, code_row in matches.iterrows():
                    rows.append({
                        "note_id": note_id,
                        "specialty": note["medical_specialty"],
                        "diagnosis_item": item,
                        "code": code_row["code_dotted"],
                        "code_description": code_row["description"],
                        "supported": "",
                    })

    candidates = pd.DataFrame(rows)
    items = candidates[["note_id", "diagnosis_item"]].drop_duplicates()
    print("Diagnosis items with 2-10 matching codes:", len(items))
    print("Candidate pairs:", len(candidates))
    print()

    # Pick 40 diagnosis items at random, and keep all their code pairs
    chosen = items.sample(n=40, random_state=42)
    sample = candidates.merge(chosen, on=["note_id", "diagnosis_item"])

    sample.to_csv(OUTPUT_FILE, index=False)
    print("Saved", len(sample), "pairs for", len(chosen), "diagnosis items to", OUTPUT_FILE)
    print()
    print(sample[["note_id", "diagnosis_item", "code", "code_description"]].head(10))