# load_icd10.py
# Loads the official ICD-10-CM code list into a pandas table.

from pathlib import Path
import pandas as pd

# Where the codes file is (relative to the main cleanclaim folder)
CODES_FILE = Path("data/raw/icd10cm_2027/Code Descriptions/icd10cm_codes_2027.txt")


def add_dot(code):
    """Turn a code like 'E119' into 'E11.9' (the way coders write it)."""
    if len(code) > 3:
        return code[:3] + "." + code[3:]
    return code


def load_icd10_codes(path=CODES_FILE):
    """Read the codes file and return a pandas DataFrame."""
    rows = []

    with open(path, encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line:
                continue

            code, description = line.split(maxsplit=1)

            rows.append({
                "code": code,
                "code_dotted": add_dot(code),
                "description": description,
            })

    return pd.DataFrame(rows)


if __name__ == "__main__":
    codes = load_icd10_codes()

    print("Total codes:", len(codes))
    print()
    print(codes.head())
    print()
    print(codes[codes["code"] == "E119"])
    print()

    # Find every code whose description mentions "diabetes"
    diabetes = codes[codes["description"].str.contains("diabetes", case=False)]
    print("Codes mentioning diabetes:", len(diabetes))
    print(diabetes.head(10))
    print()

    # Challenge 1: how many codes mention "hypertension"?
    hypertension = codes[codes["description"].str.contains("hypertension", case=False)]
    print("Codes mentioning hypertension:", len(hypertension))

    print()

    # Challenge 2: how many codes start with "I10"?
    i10 = codes[codes["code"].str.startswith("I10")]
    print("Codes starting with I10:", len(i10))
    print(i10)

    print()

    # Challenge 3: find the code for "Acute kidney failure, unspecified"
    akf = codes[codes["description"] == "Acute kidney failure, unspecified"]
    print(akf[["code", "code_dotted"]])