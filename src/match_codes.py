# match_codes.py
# Finds ICD-10 codes whose description matches a diagnosis from a note.

from load_icd10 import load_icd10_codes
from load_notes import load_notes
from sections import find_diagnosis


def search_codes(codes, phrase):
    """Return all codes whose description contains the phrase."""
    phrase = phrase.strip(" .")
    matches = codes[codes["description"].str.contains(phrase, case=False, regex=False)]
    return matches


if __name__ == "__main__":
    codes = load_icd10_codes()
    notes = load_notes()

    # Take the first note and find its diagnosis
    note = notes.iloc[0]["transcription"]
    diagnosis = find_diagnosis(note)
    print("Diagnosis in the note:", diagnosis)
    print()

    # Search the ICD-10 list for matching codes
    matches = search_codes(codes, diagnosis)
    print("Matching ICD-10 codes:", len(matches))
    print(matches[["code_dotted", "description"]])