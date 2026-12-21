# load_coding_notes.py
# Reads the "Code first", "Use additional code" and "Code also" instructions from the official
# ICD-10-CM Tabular List, and saves them as a small table for the coding edit engine:
#   app_data/coding_notes.csv - code, note type, the note's text, the codes it lists, conditional or not
# Run it once from the main cleanclaim folder:  python src/load_coding_notes.py

import re
import xml.etree.ElementTree as ET

import pandas as pd

from app_data import APP_DATA
from load_tabular import TABULAR_FILE

NOTE_TYPES = {"codeFirst": "code first", "useAdditionalCode": "use additional code", "codeAlso": "code also"}

# A listed code or range in brackets: "(G30.-)", "(E00-E03.-)", "(T81.44-)", "(A41.9)"
CODE = r"[A-Z][0-9][0-9A-Z](?:\.[0-9A-Z]{0,4})?(?:-(?![A-Z]))?"         # "G30.-" or "T81.44-"
CODE_OR_RANGE = re.compile(CODE + r"(?:-" + CODE + r")?")                 # ... or a range "E00-E03.-"
IN_BRACKETS = re.compile(r"\(([^)]*)\)")

# Words that make an instruction depend on the patient ("if applicable", "any associated")
CONDITIONAL = re.compile(r"if applicable|if known|any associated|if present|such as", re.IGNORECASE)


def listed_codes(text):
    """'Alzheimer's (G30.-)' -> ['G30']; 'hypothyroidism (E00-E03.-)' -> ['E00:E03']."""
    found = []
    for inside in IN_BRACKETS.findall(text or ""):
        for item in CODE_OR_RANGE.findall(inside):
            item = item.replace(".-", "").rstrip("-.")
            if "-" in item:                                   # a range of categories, e.g. E00-E03
                start, end = item.split("-", 1)
                item = f"{start[:3]}:{end[:3]}"
            found.append(item)
    return found


def load_coding_notes(path=TABULAR_FILE):
    """One row per instruction: the code it belongs to, its type, text and the codes it lists."""
    root = ET.parse(path).getroot()
    rows = []
    for diag in root.iter("diag"):
        code = diag.find("name").text
        title = diag.find("desc").text or ""
        for tag, note_type in NOTE_TYPES.items():
            element = diag.find(tag)
            if element is None:
                continue
            notes = [n.text or "" for n in element.findall("note")]
            text = " ".join(notes)
            codes = sorted({c for note in notes for c in listed_codes(note)})
            rows.append({
                "code": code,
                "title": title,
                "type": note_type,
                "text": text,
                "listed_codes": "|".join(codes),
                # A manifestation ("in diseases classified elsewhere") MUST have its underlying cause coded first
                "mandatory": note_type == "code first" and "classified elsewhere" in title.lower(),
                "conditional": bool(CONDITIONAL.search(text)),
            })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    notes = load_coding_notes()
    APP_DATA.mkdir(exist_ok=True)
    notes.to_csv(APP_DATA / "coding_notes.csv", index=False)

    print("Instructions found:")
    print(notes["type"].value_counts().to_string())
    print(f"\nMandatory 'code first' (manifestation codes): {notes['mandatory'].sum()}")
    print("\nExamples:")
    for code in ["F02", "G63", "R65.2", "N18", "N39.0"]:
        for _, row in notes[notes["code"] == code].iterrows():
            print(f"  {row['code']:6} {row['type']:20} mandatory={row['mandatory']!s:5} lists: {row['listed_codes']}")