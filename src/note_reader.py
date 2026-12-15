# note_reader.py
# Reads a whole clinical note (PDF, TXT or pasted text), finds the diagnosis
# section, and picks up any ICD-10-CM codes written in it.

import io
import re

from pypdf import PdfReader

# A heading at the start of a line: CAPITAL words, then ":"  (e.g. "ASSESSMENT AND PLAN:")
HEADING = re.compile(r"^[ \t]*([A-Z][A-Z /&()-]{2,}):", re.MULTILINE)

# Diagnosis headings, best first (the final/postoperative diagnosis beats the preoperative one)
DIAGNOSIS_HEADINGS = [
    "FINAL DIAGNOSIS", "FINAL DIAGNOSES",
    "DISCHARGE DIAGNOSIS", "DISCHARGE DIAGNOSES",
    "POSTOPERATIVE DIAGNOSIS", "POSTOPERATIVE DIAGNOSES",
    "ASSESSMENT", "ASSESSMENT AND PLAN",
    "IMPRESSION", "DIAGNOSIS", "DIAGNOSES",
    "PREOPERATIVE DIAGNOSIS", "PREOPERATIVE DIAGNOSES",
]

# The patient's age and sex, written in different ways:
# "71-year-old woman", "23-year-old white female", "an 82-year-old gentleman"
AGE_SEX_WORDS = re.compile(
    r"\b(\d{1,3})[- ]?(?:year|yr)s?[- ]old\s+(?:[a-z]+\s+){0,2}?"
    r"(woman|female|lady|girl|man|male|gentleman|boy)\b", re.IGNORECASE)
# "Age / Sex: 71 / F"
AGE_SEX_FIELD = re.compile(r"\bAge\s*/\s*Sex:?\s*(\d{1,3})\s*/?\s*([MF])\b", re.IGNORECASE)
# "Age: 71" and "Sex: Female" (or "Gender: F")
AGE_FIELD = re.compile(r"\bAge:\s*(\d{1,3})\b", re.IGNORECASE)
SEX_FIELD = re.compile(r"\b(?:Sex|Gender):\s*(male|female|M|F)\b", re.IGNORECASE)
FEMALE_WORDS = {"woman", "female", "lady", "girl", "f"}

# Something that looks like an ICD-10-CM code, e.g. I10, E11.9, J20.9, S72.001A
CODE_LIKE = re.compile(r"\b[A-Z][0-9][0-9A-Z](?:\.[0-9A-Z]{1,4})?\b")


def read_upload(file_name, file_bytes):
    """Turn an uploaded PDF or TXT file into plain text."""
    if file_name.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(file_bytes))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    return file_bytes.decode("utf-8", errors="ignore")


def split_sections(note):
    """{'HISTORY': '...', 'ASSESSMENT': '...'} for every heading in the note."""
    # MTSamples writes everything on one line: "...allergies.,ASSESSMENT:,  Allergic rhinitis."
    note = re.sub(r":[ \t]*,", ":\n", note).replace(".,", ".\n")
    note = re.sub(r",\s*([A-Z][A-Z /&()-]{2,}):", r"\n\1:", note)
    matches = list(HEADING.finditer(note))
    sections = {}
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(note)
        sections[match.group(1).strip()] = note[match.end():end].strip()
    return sections


def find_diagnosis_section(note):
    """Return (heading, text) of the best diagnosis section, or (None, None)."""
    sections = split_sections(note)
    for heading in DIAGNOSIS_HEADINGS:
        if sections.get(heading):
            return heading, sections[heading]
    return None, None


def find_codes(text, valid_codes):
    """Codes written in the text that are real ICD-10-CM codes (in order, no repeats)."""
    found = []
    for candidate in CODE_LIKE.findall(text.upper()):
        code = candidate if "." in candidate or len(candidate) == 3 \
            else candidate[:3] + "." + candidate[3:]
        if code in valid_codes and code not in found:
            found.append(code)
    return found


def remove_codes(text, codes):
    """Take the codes out of the text, so the model only reads the words."""
    for code in codes:
        text = re.sub(r"[\(\[]?[ \t]*" + re.escape(code) + r"[ \t]*[\)\]]?", "", text)
    text = re.sub(r"[ \t]*-[ \t]*$", "", text, flags=re.MULTILINE)   # leftover " - "
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip(" ,;-\n")


def to_sex(word):
    return "F" if word.lower() in FEMALE_WORDS else "M"


def find_age_sex(note):
    """Find the patient's age and sex in the note. Returns (age, sex); None if not found."""
    for pattern in (AGE_SEX_FIELD, AGE_SEX_WORDS):
        match = pattern.search(note)
        if match:
            return int(match.group(1)), to_sex(match.group(2))

    age = AGE_FIELD.search(note)
    sex = SEX_FIELD.search(note)
    return (int(age.group(1)) if age else None,
            to_sex(sex.group(1)) if sex else None)


def extract_from_note(note, valid_codes):
    """Everything the app needs: diagnosis text, codes, and the patient's age and sex."""
    age, sex = find_age_sex(note)
    heading, section = find_diagnosis_section(note)
    if section is None:
        section = note      # no headings, e.g. just a list of diagnoses: use all of it
    codes = find_codes(section, valid_codes)
    return {"heading": heading, "documentation": remove_codes(section, codes), "codes": codes,
            "age": age, "sex": sex}


if __name__ == "__main__":
    from app_data import load_app_data

    valid = set(load_app_data()["codes"]["code_dotted"])

    note = """CHIEF COMPLAINT: Cough for 5 days.

HISTORY OF PRESENT ILLNESS: 45-year-old woman with productive cough, no fever.
Vitamin B12 was normal last year.

ASSESSMENT AND PLAN:
1. Acute bronchitis (J20.9)
2. Essential hypertension - I10
3. Type 2 diabetes mellitus without complications
Plan: supportive care, recheck in 2 weeks.

SIGNED: Dr. Example
"""
    result = extract_from_note(note, valid)
    print("Heading:", result["heading"])
    print("Codes found:", result["codes"])
    print("Age:", result["age"], "| Sex:", result["sex"])
    print("Documentation for the model:")
    print(result["documentation"])