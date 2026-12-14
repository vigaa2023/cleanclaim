# load_index.py
# Loads terms from the ICD-10-CM Index (the A-Z list coders use to look up codes).

import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

INDEX_FILE = Path("data/raw/icd10cm_2027_index/Table and Index/icd10cm_index_2027.xml")


def first_part(text):
    """Keep only the part before the first comma: 'Abdomen, abdominal' -> 'Abdomen'."""
    return (text or "").split(",")[0].strip()


def load_index_terms(path=INDEX_FILE):
    """Return a table of (term, code), e.g. ("Syncope", "R55")."""
    root = ET.parse(path).getroot()
    rows = []

    for main_term in root.iter("mainTerm"):
        main_title = first_part(main_term.find("title").text)
        if not main_title:
            continue

        # A main term with its own code, e.g. "Syncope" -> R55
        code = main_term.find("code")
        if code is not None:
            rows.append({"term": main_title, "code": code.text})

        # One level down, e.g. "Pain" + "low back" -> "low back pain" -> M54.50
        for sub_term in main_term.findall("term"):
            sub_title = first_part(sub_term.find("title").text)
            sub_code = sub_term.find("code")
            if sub_title and sub_code is not None:
                rows.append({"term": sub_title + " " + main_title.lower(), "code": sub_code.text})

    return pd.DataFrame(rows).drop_duplicates()


if __name__ == "__main__":
    terms = load_index_terms()
    print("Index terms:", len(terms))
    print()

    for word in ["Syncope", "Tonsillitis", "Pharyngitis", "low back pain", "acute cystitis", "urine retention"]:
        print(terms[terms["term"] == word].to_string(index=False, header=False))