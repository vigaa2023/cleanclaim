# demo_cases.py
# Three FICTIONAL cases for the CleanClaim 2.0 app (written for this project: no real patient).
# Each one shows a different kind of problem a CDI team looks for.

DEMO_CASES = {
    "1. Pneumonia: missed MCC and vague codes": {
        "note": """HISTORY OF PRESENT ILLNESS: 78-year-old man with COPD, hypertension, CKD and type 2 diabetes,
admitted with fever, productive cough and confusion. Poor oral intake for 2 weeks, lost 10 lb.

VITALS: T 38.9, HR 112, RR 28, BP 86/48, SpO2 87% on room air, started on BiPAP.
LABS: WBC 17.2, lactate 3.6, creatinine 2.6 (baseline creatinine 1.2), sodium 127, platelets 96.

ASSESSMENT AND PLAN:
1. Pneumonia, right lower lobe - ceftriaxone and azithromycin.
2. Acute hypoxic respiratory failure - BiPAP.
3. Heart failure - continue home furosemide.
4. Type 2 diabetes - insulin sliding scale.
5. Chronic kidney disease stage 3b.
""",
        "claim": ["J18.9", "J44.9", "I10", "N18.32", "E11.9"], "age": 78, "sex": "M"},

    "2. Sepsis: weak clinical evidence (denial risk)": {
        "note": """HISTORY OF PRESENT ILLNESS: 66-year-old woman with burning on urination for 3 days.
No fever at home. Eating and drinking well.

VITALS: T 37.4, HR 88, RR 16, BP 132/78, SpO2 98% on room air.
LABS: WBC 11.2, lactate 1.1, creatinine 0.9. Urinalysis positive for nitrites and leukocytes.

ASSESSMENT AND PLAN:
1. Sepsis due to urinary tract infection - ceftriaxone, urine culture.
2. Hypertension - continue lisinopril.
""",
        "claim": ["A41.9", "N39.0", "I10"], "age": 66, "sex": "F"},

    "3. Coding edits: sequencing and linked conditions": {
        "note": """HISTORY OF PRESENT ILLNESS: 81-year-old woman with Alzheimer's dementia, admitted after a fall
at her nursing home. No fracture on imaging.

PAST MEDICAL HISTORY: Hypertension. Chronic kidney disease stage 4. Type 2 diabetes.

ASSESSMENT AND PLAN:
1. Dementia due to Alzheimer's disease - continue donepezil.
2. Hypertension - continue amlodipine.
3. Chronic kidney disease stage 4 - nephrology follow-up.
4. Type 2 diabetes - continue metformin.
""",
        "claim": ["F02.80", "G30.9", "I10", "N18.4", "E11.9"], "age": 81, "sex": "F"},
}


if __name__ == "__main__":
    from coding_edits import CODES
    from full_review import full_review
    from support_checker import load_support_model

    tokenizer, model = load_support_model()
    for name, case in DEMO_CASES.items():
        review = full_review(case["note"], case["claim"], case["age"], case["sex"], CODES, tokenizer, model)
        s, top = review["summary"], review["findings"][0]
        print(f"\n{name}")
        print(f"   claim: {', '.join(case['claim'])}")
        print(f"   {s['findings']} findings ({s['high']} high, {s['queries']} queries, {s['coding_errors']} coding errors)"
              f" | to gain ${s['dollars_to_gain']:,.0f} | at risk ${s['dollars_at_risk']:,.0f}")
        print(f"   first on the list: {top['type']} - {top['title']} (${top['drg_dollars']:+,.0f})")