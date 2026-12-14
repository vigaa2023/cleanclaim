# load_notes.py
# Loads the MTSamples clinical notes into a pandas table.

from pathlib import Path
import pandas as pd

# Where the notes file is (relative to the main cleanclaim folder)
NOTES_FILE = Path("data/raw/mtsamples/mtsamples.csv")


def load_notes(path=NOTES_FILE):
    """Read the MTSamples CSV, clean it, and return a pandas DataFrame."""
    # index_col=0 means: the first column is just row numbers
    notes = pd.read_csv(path, index_col=0)

    # Remove extra spaces at the start and end of these text columns
    for column in ["description", "medical_specialty", "sample_name"]:
        notes[column] = notes[column].str.strip()

    # Drop notes that have no transcription (empty note text)
    notes = notes.dropna(subset=["transcription"])

    return notes


if __name__ == "__main__":
    notes = load_notes()

    print("Total notes:", len(notes))
    print()
    print("Columns:", list(notes.columns))
    print()

    # Which specialties have the most notes?
    print("Top 10 specialties:")
    print(notes["medical_specialty"].value_counts().head(10))
    print()

    # Show the first 500 characters of one full note
    print("Example note:")
    print(notes.iloc[0]["transcription"][:500])