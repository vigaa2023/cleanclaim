# missed_codes.py
# Compares the NOTE with the CLAIM: which documented diagnoses are missing from the claim?

import re

from clinical_nlp import CONDITIONS, documented_diagnoses
from code_suggester import batch_probabilities, candidate_codes
from support_checker import THRESHOLD

# Step 1: which ICD-10-CM codes "cover" each condition from clinical_nlp.py.
# A claim code covers a condition if it STARTS WITH one of these prefixes.
# Example: "J18.9" starts with "J18" -> the claim already has a pneumonia code.
CONDITION_CODES = {
    # Infection / sepsis
    "Sepsis": ["A40", "A41", "R65.2"],
    "Septic shock": ["R65.21"],
    "Pneumonia": ["J12", "J13", "J14", "J15", "J16", "J17", "J18", "J69.0"],
    "Urinary tract infection": ["N39.0", "N10", "N30"],
    "Cellulitis": ["L03"],
    # Lungs
    "Acute respiratory failure": ["J96.0", "J96.2"],
    "Chronic respiratory failure": ["J96.1", "J96.2"],
    "Respiratory failure (acuity not stated)": ["J96"],
    "COPD": ["J44"],
    "COPD exacerbation": ["J44.1"],
    "Asthma": ["J45"],
    "Pulmonary embolism": ["I26"],
    # Heart / vessels
    "Heart failure": ["I50", "I11.0", "I13.0", "I13.2", "I42"],
    "Atrial fibrillation": ["I48"],
    "Myocardial infarction": ["I21", "I22"],
    "Coronary artery disease": ["I25"],
    "Hypertension": ["I10", "I11", "I12", "I13", "I15", "I16"],
    "Pulmonary hypertension": ["I27"],
    "Deep vein thrombosis": ["I82"],
    "Stroke": ["I63", "I61", "I60"],
    # Kidneys / electrolytes
    "Acute kidney injury": ["N17"],
    "Chronic kidney disease": ["N18", "I12", "I13", "E11.22"],
    "Hyponatremia": ["E87.1"],
    "Hypernatremia": ["E87.0"],
    "Hypokalemia": ["E87.6"],
    "Hyperkalemia": ["E87.5"],
    "Dehydration": ["E86"],
    "Lactic acidosis": ["E87.2"],
    # Brain
    "Encephalopathy": ["G93.4", "G92", "K76.82"],
    "Delirium": ["F05", "R41.0"],
    "Dementia": ["F01", "F02", "F03", "G30"],
    "Depression": ["F32", "F33"],
    # Metabolic / nutrition
    "Type 2 diabetes": ["E11"],
    "Diabetes (type not stated)": ["E08", "E09", "E10", "E11", "E13"],
    "Hyperglycemia": ["E11.65", "E10.65", "E13.65", "R73.9"],
    "Hypoglycemia": ["E11.64", "E10.64", "E13.64", "E16.0", "E16.1", "E16.2"],
    "Hyperlipidemia": ["E78"],
    "Hypothyroidism": ["E03"],
    "Malnutrition": ["E40", "E41", "E42", "E43", "E44", "E45", "E46"],
    "Obesity": ["E66"],
    "Morbid obesity": ["E66.01"],
    # Blood
    "Anemia": ["D50", "D51", "D52", "D53", "D55", "D56", "D57", "D58", "D59",
               "D60", "D61", "D62", "D63", "D64"],
    "Thrombocytopenia": ["D69.5", "D69.6"],
    # Other
    "GERD": ["K21"],
    "Pressure ulcer": ["L89"],
    "Cancer": ["C"],
}

# When the note has the specific condition, don't also report the vague one
MORE_SPECIFIC = {
    "Diabetes (type not stated)": ["Type 2 diabetes"],
    "Respiratory failure (acuity not stated)": ["Acute respiratory failure", "Chronic respiratory failure"],
    "Obesity": ["Morbid obesity"],
    "COPD": ["COPD exacerbation"],
}


def is_on_claim(condition, claim_codes):
    """True if any claim code starts with one of the condition's code prefixes."""
    prefixes = CONDITION_CODES.get(condition, [])
    return any(code.startswith(prefix) for code in claim_codes for prefix in prefixes)


def find_missed_diagnoses(note, claim_codes, inpatient=True):
    """Diagnoses documented in the note that no claim code covers."""
    diagnoses = documented_diagnoses(note)
    found = {row["condition"] for row in diagnoses}

    missed = []
    for row in diagnoses:
        condition = row["condition"]

        # Uncertain diagnoses ("possible sepsis") are only coded for inpatient stays
        if row["status"] == "possible" and not inpatient:
            continue
        # Skip "diabetes" when "type 2 diabetes" is also documented
        if any(specific in found for specific in MORE_SPECIFIC.get(condition, [])):
            continue
        if not is_on_claim(condition, claim_codes):
            missed.append({"condition": condition, "status": row["status"],
                           "evidence": row["evidence"]})
    return missed


# Step 3: suggest the exact code. The RULES narrow the choice to the right code family
# (e.g. only J96.x for respiratory failure), then the fine-tuned MODEL picks the best one.
MAX_FAMILY = 50     # big families (e.g. all cancers) are first narrowed by a word search

# Step 4: the code a coder uses when the note gives NO extra detail ("Pneumonia." -> J18.9).
# ICD-10-CM rule: if the documentation does not say more, the "unspecified" code is correct.
DEFAULT_CODES = {
    "Sepsis": "A41.9", "Septic shock": "R65.21", "Pneumonia": "J18.9", "Urinary tract infection": "N39.0",
    "Cellulitis": "L03.90", "Acute respiratory failure": "J96.00", "Chronic respiratory failure": "J96.10",
    "Respiratory failure (acuity not stated)": "J96.90", "COPD": "J44.9", "COPD exacerbation": "J44.1",
    "Asthma": "J45.909", "Pulmonary embolism": "I26.99", "Heart failure": "I50.9",
    "Atrial fibrillation": "I48.91", "Myocardial infarction": "I21.9", "Coronary artery disease": "I25.10",
    "Hypertension": "I10", "Pulmonary hypertension": "I27.20", "Deep vein thrombosis": "I82.409",
    "Stroke": "I63.9", "Acute kidney injury": "N17.9", "Chronic kidney disease": "N18.9",
    "Hyponatremia": "E87.1", "Hypernatremia": "E87.0", "Hypokalemia": "E87.6", "Hyperkalemia": "E87.5",
    "Dehydration": "E86.0", "Lactic acidosis": "E87.29", "Encephalopathy": "G93.40", "Delirium": "F05",
    "Dementia": "F03.90", "Depression": "F32.A", "Type 2 diabetes": "E11.9",
    "Diabetes (type not stated)": "E11.9",      # guideline: type not documented -> type 2
    "Hyperglycemia": "R73.9", "Hypoglycemia": "E16.2", "Hyperlipidemia": "E78.5",
    "Hypothyroidism": "E03.9", "Malnutrition": "E46", "Obesity": "E66.9", "Morbid obesity": "E66.01",
    "Anemia": "D64.9", "Thrombocytopenia": "D69.6", "GERD": "K21.9",
}

# Words that add no coding detail ("Possible sepsis" says nothing more than "sepsis")
NO_DETAIL_WORDS = {"possible", "probable", "probably", "likely", "suspected", "presumed", "known",
                   "new", "the", "a", "an", "of", "and", "patient", "has", "with"}


# ICD-10-CM codes the doctor typed into the note: "(E78.5)", "E11.9" or "- I10". They are not clinical
# detail. (Only codes in brackets, with a dot or after a dash, so "vitamin B12" is left alone.)
CODE_IN_TEXT = re.compile(r"\(\s*[A-Z][0-9][0-9A-Z](?:\.[0-9A-Z]{1,4})?\s*\)"
                          r"|\b[A-Z][0-9][0-9A-Z]\.[0-9A-Z]{1,4}\b"
                          r"|(?<=-\s)[A-Z][0-9][0-9A-Z]\b")


def condition_snippet(condition, evidence):
    """Only the part of the sentence about this condition:
    'Hypertension, hyperlipidemia, prior stroke' -> 'hyperlipidemia'.
    Codes written in the note and the 'Plan:' after a diagnosis are left out:
    'Hyperlipidemia (E78.5) Plan: continue atorvastatin' -> 'Hyperlipidemia'."""
    synonyms = CONDITIONS[condition][1]
    evidence = CODE_IN_TEXT.sub("", evidence)
    for piece in re.split(r",|;|:|\s+-\s+|\bplan\b", evidence, flags=re.IGNORECASE):
        piece = re.sub(r"^\s*\d+[.)]\s*", "", piece).strip(" .")     # drop "1." at the start
        if any(re.search(r"(?<![\w-])" + re.escape(syn) + r"(?![\w-])", piece.lower()) for syn in synonyms):
            return piece
    return evidence.strip(" .")


def has_extra_detail(condition, snippet):
    """True if the snippet says more than the condition's name ('acute ON CHRONIC HYPOXIC ...')."""
    name_words = set(re.findall(r"[a-z0-9]+", condition.lower()))
    for synonym in CONDITIONS[condition][1]:          # "afib", "htn"... are just other names
        if len(synonym.split()) == 1:
            name_words.add(synonym)
    extra = set(re.findall(r"[a-z0-9]+", snippet.lower())) - name_words - NO_DETAIL_WORDS
    return bool(extra)


def describe(code, codes):
    match = codes.loc[codes["code_dotted"] == code, "description"]
    return match.iloc[0] if len(match) else ""


def suggest_code_for(condition, evidence, codes, tokenizer, model):
    """The best code for the condition: the unspecified code when the note gives no detail,
    otherwise the model's pick within the condition's code family."""
    snippet = condition_snippet(condition, evidence)
    default = DEFAULT_CODES.get(condition)

    # No detail in the note -> the unspecified code is the correct one
    if default and not has_extra_detail(condition, snippet):
        return {"code": default, "description": describe(default, codes), "probability": None,
                "confident": True, "source": "rule: no more detail documented", "snippet": snippet}

    # Detail in the note -> let the model choose within the family
    family = codes[codes["code_dotted"].str.startswith(tuple(CONDITION_CODES.get(condition, [])))]
    if len(family) > MAX_FAMILY:
        family = candidate_codes(snippet, family)
    if family.empty:
        return None

    probabilities = batch_probabilities(snippet, family["description"], tokenizer, model)
    best = max(range(len(probabilities)), key=lambda i: probabilities[i])
    if probabilities[best] >= THRESHOLD or not default:
        return {"code": family["code_dotted"].iloc[best], "description": family["description"].iloc[best],
                "probability": probabilities[best], "confident": probabilities[best] >= THRESHOLD,
                "source": "model", "snippet": snippet}

    # The model is not sure -> fall back to the unspecified code and ask for a coder's review
    return {"code": default, "description": describe(default, codes), "probability": probabilities[best],
            "confident": False, "source": "rule: model unsure, unspecified code", "snippet": snippet}


def check_note_against_claim(note, claim_codes, codes, tokenizer, model, inpatient=True):
    """Missed diagnoses, each with a suggested code (when one is found)."""
    missed = find_missed_diagnoses(note, claim_codes, inpatient)
    for m in missed:
        m["suggestion"] = suggest_code_for(m["condition"], m["evidence"], codes, tokenizer, model)
    return missed


if __name__ == "__main__":
    note = """HISTORY OF PRESENT ILLNESS: 78-year-old man with COPD and type 2 diabetes presents with
worsening shortness of breath, productive cough and fever. Denies chest pain. No history of DVT.

PAST MEDICAL HISTORY: Hypertension, hyperlipidemia, prior stroke in 2019.

ASSESSMENT AND PLAN:
1. Pneumonia, right lower lobe - start ceftriaxone and azithromycin.
2. Acute on chronic hypoxic respiratory failure - BiPAP, wean as tolerated.
3. Possible sepsis.
4. Type 2 diabetes with hyperglycemia - insulin sliding scale.
5. No evidence of heart failure.
"""
    claim = ["J44.1", "E11.9", "I10"]

    from app_data import load_app_data
    from support_checker import load_support_model

    codes = load_app_data()["codes"]
    tokenizer, model = load_support_model()

    print(f"Claim: {claim}  (inpatient)\n")
    for m in check_note_against_claim(note, claim, codes, tokenizer, model):
        print(f"MISSED  {m['condition']}  ({m['status']})")
        print(f"   note says: \"{m['evidence']}\"")
        s = m["suggestion"]
        if s is None:
            print("   suggested: none found - needs a coder\n")
        else:
            score = "" if s["probability"] is None else f"  [{s['probability']:.2f}]"
            flag = "" if s["confident"] else "  (low confidence - check)"
            print(f"   suggested: {s['code']}  {s['description']}{score}{flag}")
            print(f"   why: {s['source']} - read \"{s['snippet']}\"\n")