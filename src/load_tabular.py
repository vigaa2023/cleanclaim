# load_tabular.py
# Loads "Excludes1" rules from the ICD-10-CM Tabular List.
# Excludes1 means "NOT CODED HERE": two conditions that should never be coded together.

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

TABULAR_FILE = Path("data/raw/icd10cm_2027_index/Table and Index/icd10cm_tabular_2027.xml")

# Text inside brackets, e.g. "(K80.-)" or "(J09.X3, J10.2, J11.2)"
IN_BRACKETS = re.compile(r"\(([^)]*)\)")

# A code, e.g. "K80", "P74.1" or "J09.X3"
CODE = re.compile(r"\b[A-Z][0-9][0-9A-Z](?:\.[0-9A-Z]{1,4})?\b")


def load_excludes1(path=TABULAR_FILE):
    """Return a table of rules: code, excluded_code, note."""
    root = ET.parse(path).getroot()
    rows = []

    for diag in root.iter("diag"):
        excludes1 = diag.find("excludes1")
        if excludes1 is None:
            continue

        code = diag.find("name").text
        for note in excludes1.findall("note"):
            for bracket_text in IN_BRACKETS.findall(note.text or ""):
                for excluded_code in CODE.findall(bracket_text):
                    rows.append({"code": code, "excluded_code": excluded_code, "note": note.text})

    return pd.DataFrame(rows).drop_duplicates()


if __name__ == "__main__":
    rules = load_excludes1()
    print("Excludes1 rules:", len(rules))
    print()
    print(rules[rules["code"].isin(["K81", "E86"])].to_string(index=False))