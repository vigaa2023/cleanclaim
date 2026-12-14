# sections.py
# Splits a clinical note into sections and finds the diagnosis.

import re

# A heading = CAPITAL letters (plus spaces, / or &), then ":", then ","
HEADING_PATTERN = re.compile(r"([A-Z][A-Z /&]+):\s*,")

# Headings where doctors write the diagnosis, in order of preference
DIAGNOSIS_HEADINGS = [
    "ASSESSMENT",
    "ASSESSMENT AND PLAN",
    "IMPRESSION",
    "DIAGNOSIS",
    "DIAGNOSES",
    "FINAL DIAGNOSIS",
    "FINAL DIAGNOSES",
    "POSTOPERATIVE DIAGNOSIS",
    "POSTOPERATIVE DIAGNOSES",
    "PREOPERATIVE DIAGNOSIS",
    "PREOPERATIVE DIAGNOSES",
]


def split_sections(note):
    """Return a dictionary like {"ASSESSMENT": "Allergic rhinitis.", ...}."""
    parts = HEADING_PATTERN.split(note)

    # parts looks like: [text before first heading, heading1, text1, heading2, text2, ...]
    sections = {}
    for i in range(1, len(parts) - 1, 2):
        heading = parts[i].strip()
        text = parts[i + 1].strip(" ,")
        sections[heading] = text

    return sections


def find_diagnosis(note):
    """Return the diagnosis section's text, or None if the note has none."""
    sections = split_sections(note)

    for heading in DIAGNOSIS_HEADINGS:
        if heading in sections:
            return sections[heading]

    return None


if __name__ == "__main__":
    from load_notes import load_notes

    notes = load_notes()

    # Try it on the first 5 notes
    for i in range(5):
        note = notes.iloc[i]["transcription"]
        print(i, "->", find_diagnosis(note))
    print()

    # Run it on ALL notes and count how many have a diagnosis
    notes["diagnosis_text"] = notes["transcription"].apply(find_diagnosis)
    found = notes["diagnosis_text"].notna().sum()
    print("Notes with a diagnosis section:", found, "out of", len(notes))