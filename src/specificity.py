# specificity.py
# Finds documentation that is too VAGUE to code well, and drafts a compliant query to the doctor.
# Example: "heart failure" (I50.9, not a CC) vs "acute on chronic systolic heart failure" (I50.23, MCC).

import re

from clinical_nlp import documented_diagnoses, find_mentions
from missed_codes import CONDITION_CODES, DEFAULT_CODES, describe, suggest_code_for

# For each condition: the details a coder needs, the words that show each detail is documented,
# the answer options for the query, and why it matters.
QUERY_RULES = {
    "Heart failure": {
        "details": {
            "type": r"systolic|diastolic|hfref|hfpef|hfmref|combined|reduced ejection|preserved ejection",
            "acuity": r"acute|chronic|decompensated|exacerbation",
        },
        "options": ["Acute systolic (HFrEF)", "Chronic systolic (HFrEF)", "Acute on chronic systolic (HFrEF)",
                    "Acute diastolic (HFpEF)", "Chronic diastolic (HFpEF)", "Acute on chronic diastolic (HFpEF)",
                    "Combined systolic and diastolic (specify acuity)"],
        "why": "I50.9 (unspecified) is not a CC; acute or acute on chronic systolic/diastolic heart failure "
               "(e.g. I50.21, I50.23, I50.31, I50.33) is an MCC.",
    },
    "Respiratory failure (acuity not stated)": {
        "details": {
            "acuity": r"acute|chronic",
            "type": r"hypox|hypercap|hypercarb",
        },
        "options": ["Acute respiratory failure with hypoxia", "Acute respiratory failure with hypercapnia",
                    "Chronic respiratory failure", "Acute on chronic respiratory failure"],
        "why": "J96.90 is already an MCC, but unspecified respiratory failure is a frequent clinical "
               "validation target; chronic respiratory failure (J96.1-) is only a CC.",
    },
    "Malnutrition": {
        "details": {"severity": r"\bmild\b|\bmoderate\b|\bsevere\b"},
        "options": ["Mild protein-calorie malnutrition", "Moderate protein-calorie malnutrition",
                    "Severe protein-calorie malnutrition"],
        "why": "E46 (unspecified) is a CC; severe protein-calorie malnutrition (E43) is an MCC. "
               "The provider must document it: a dietitian's note alone is not enough.",
    },
    "Anemia": {
        "details": {"type": r"blood loss|posthemorrhagic|iron deficiency|chronic disease|chronic kidney|"
                            r"hemolytic|aplastic|sickle|pernicious|b12|folate|due to"},
        "options": ["Acute blood loss anemia", "Iron deficiency anemia", "Anemia of chronic disease",
                    "Anemia in chronic kidney disease"],
        "why": "D64.9 (unspecified) is not a CC; acute blood loss anemia (D62) is a CC.",
    },
    "Acute kidney injury": {
        "details": {"cause": r"acute tubular necrosis|\batn\b|cortical necrosis|medullary necrosis|"
                             r"prerenal|pre-renal|obstructive|contrast"},
        "options": ["Acute tubular necrosis (ATN)", "Prerenal acute kidney injury", "Obstructive acute kidney injury"],
        "why": "N17.9 (unspecified) is a CC; acute tubular necrosis (N17.0) is an MCC.",
    },
    "Chronic kidney disease": {
        "details": {"stage": r"stage\s*(?:[1-5]|3a|3b|i{1,3}|iv|v)\b|\besrd\b|end[- ]stage"},
        "options": ["Stage 1", "Stage 2", "Stage 3a", "Stage 3b", "Stage 4", "Stage 5",
                    "End-stage renal disease (ESRD)"],
        "why": "N18.9 (unspecified) is not a CC and has no HCC; stage 4 and 5 (N18.4, N18.5) are CCs, "
               "ESRD (N18.6) is an MCC, and in V28 stage 3 and higher map to an HCC.",
    },
    "Pneumonia": {
        "details": {"organism": r"bacterial|viral|strep|pneumococcal|staph|mrsa|pseudomonas|klebsiella|"
                                r"e\. ?coli|haemophilus|influenza|covid|legionella|mycoplasma|"
                                r"gram[- ]negative|aspiration"},
        "options": ["Pneumonia due to a specific organism (please name it)", "Aspiration pneumonia",
                    "Viral pneumonia", "Organism unknown"],
        "why": "J18.9 is already an MCC as a secondary diagnosis, but as the principal diagnosis the "
               "organism decides the DRG family: aspiration (J69.0) or e.g. Pseudomonas (J15.1) group to "
               "DRGs 177-179 instead of 193-195, and map to HCC282.",
    },
    "Depression": {
        "details": {"severity": r"\bmild\b|\bmoderate\b|\bsevere\b|remission|psychotic"},
        "options": ["Major depressive disorder, mild", "Major depressive disorder, moderate",
                    "Major depressive disorder, severe", "Major depressive disorder, in remission",
                    "Other depressive disorder (please specify)"],
        "why": "F32.A (depression, unspecified) has no HCC; major depressive disorder that is moderate or "
               "severe (e.g. F32.1, F33.1) maps to HCC155, while mild (F32.0) does not.",
    },
    "Obesity": {
        "details": {"BMI": r"\bbmi\b|body mass index"},
        "options": ["Please document the BMI and the clinical significance of the weight"],
        "why": "The BMI code (Z68.-) needs a weight diagnosis; BMI 40 or more (Z68.41-Z68.45) is a CC.",
    },
}

ALWAYS_OFFERED = ["Other (please specify)", "Unable to determine"]


def sentences_about(condition, mentions):
    """All sentences where the condition is a current (or possible) diagnosis,
    those from the assessment / diagnosis sections first (that is where the doctor's final word is)."""
    found = [m for m in mentions if m["condition"] == condition and m["status"] in ("present", "possible")]
    found.sort(key=lambda m: not any(word in m["section"] for word in ("ASSESSMENT", "IMPRESSION", "DIAGNOS")))
    return [m["sentence"] for m in found]


def find_query_opportunities(note):
    """Vague diagnoses in the note, each with a drafted, non-leading query."""
    mentions = find_mentions(note)
    queries = []
    for condition, rule in QUERY_RULES.items():
        sentences = sentences_about(condition, mentions)
        if not sentences:
            continue
        text = " ".join(sentences).lower()
        missing = [detail for detail, pattern in rule["details"].items() if not re.search(pattern, text)]
        if missing:
            queries.append({"condition": condition, "missing": missing, "evidence": sentences[0],
                            "question": build_query(condition, missing, sentences[0]),
                            "options": rule["options"] + ALWAYS_OFFERED, "why": rule["why"]})
    return queries


def build_query(condition, missing, evidence):
    """A non-leading question: it states what is documented and asks, without suggesting an answer."""
    name = condition.replace(" (acuity not stated)", "").lower()
    return (f'"{evidence}" is documented in the record. Based on your clinical judgment, '
            f"can the {' and '.join(missing)} of the {name} be further specified?")


# Step 2: codes ON the claim that are vaguer than the note.
# Example: the claim has J96.90 (respiratory failure, unspecified) but the note says
# "acute hypoxic respiratory failure" -> J96.01 is the correct, more specific code.
VAGUE_CODES = set(DEFAULT_CODES.values())        # the "unspecified" codes from missed_codes.py


def is_vague(code, codes):
    """An unspecified code: in our list, or 'unspecified' in its description."""
    return code in VAGUE_CODES or "unspecified" in describe(code, codes).lower()


def conditions_in_category(category):
    """The conditions whose codes are in this 3-character category (e.g. 'J96')."""
    return [condition for condition, prefixes in CONDITION_CODES.items()
            if any(prefix[:3] == category for prefix in prefixes)]


def check_claim_specificity(note, claim_codes, codes, tokenizer, model):
    """Vague claim codes where the note supports a more specific code."""
    diagnoses = {row["condition"]: row for row in documented_diagnoses(note)}
    upgrades = []
    for claim_code in claim_codes:
        if not is_vague(claim_code, codes):
            continue
        for condition in conditions_in_category(claim_code[:3]):
            if condition not in diagnoses:
                continue
            evidence = diagnoses[condition]["evidence"]
            s = suggest_code_for(condition, evidence, codes, tokenizer, model)
            if (s and s["confident"] and s["code"] != claim_code and s["code"][:3] == claim_code[:3]
                    and not is_vague(s["code"], codes)
                    and s["code"] not in [u["better_code"] for u in upgrades]):
                upgrades.append({"claim_code": claim_code, "claim_description": describe(claim_code, codes),
                                 "better_code": s["code"], "better_description": s["description"],
                                 "evidence": evidence, "why": s["source"]})
    return upgrades


if __name__ == "__main__":
    note = """HISTORY OF PRESENT ILLNESS: 81-year-old woman with CHF, CKD and depression admitted with
increasing leg swelling and dyspnea. Poor oral intake for weeks, dietitian notes weight loss.

ASSESSMENT AND PLAN:
1. Heart failure - IV furosemide, daily weights. Echo: EF 25%.
2. Pneumonia, left lower lobe - ceftriaxone.
3. Acute kidney injury on chronic kidney disease stage 3b - hold lisinopril.
4. Malnutrition - dietitian consult, supplements.
5. Anemia - check iron studies.
6. Depression, on sertraline.
"""
    print("=== QUERIES TO THE DOCTOR (the note is too vague) ===\n")
    for q in find_query_opportunities(note):
        print(f"QUERY  {q['condition']}  (missing: {', '.join(q['missing'])})")
        print(f"   {q['question']}")
        for option in q["options"]:
            print(f"     [ ] {option}")
        print(f"   why it matters: {q['why']}\n")

    # Step 2 needs the model
    from app_data import load_app_data
    from support_checker import load_support_model

    codes = load_app_data()["codes"]
    tokenizer, model = load_support_model()

    note2 = """ASSESSMENT AND PLAN:
1. Acute hypoxic respiratory failure - high-flow oxygen.
2. Type 2 diabetes with hyperglycemia - insulin.
3. Heart failure - furosemide.
4. Pneumonia - ceftriaxone.
"""
    claim = ["J96.90", "E11.9", "I50.9", "J18.9"]
    print(f"=== CLAIM CODES THAT ARE VAGUER THAN THE NOTE ===  claim {claim}\n")
    for u in check_claim_specificity(note2, claim, codes, tokenizer, model):
        print(f"UPGRADE  {u['claim_code']} ({u['claim_description']})")
        print(f"     ->  {u['better_code']} ({u['better_description']})")
        print(f"   note says: \"{u['evidence']}\"   why: {u['why']}\n")