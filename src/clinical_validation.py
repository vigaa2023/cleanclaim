# clinical_validation.py
# Checks whether the NUMBERS in the note (vitals and labs) support high-risk diagnoses
# such as sepsis or acute respiratory failure - the diagnoses payers deny most often.

import re

from clinical_nlp import documented_diagnoses, find_mentions

# Step 1: read the numbers. Each value can be written in different ways:
# "RR 32", "resp rate: 32", "respiratory rate of 32", "lactate was 3.1", "Cr 2.1"
VALUE_NAMES = {
    "temp": r"temp(?:erature)?|t(?=\s*\d)",
    "heart_rate": r"hr|heart rate|pulse",
    "resp_rate": r"rr|resp(?:iratory)? rate|respirations",
    "spo2": r"spo2|o2 sat(?:uration)?s?|sat(?:uration)?s?|pulse ox(?:imetry)?",
    "po2": r"pa?o2",
    "pco2": r"pa?co2",
    "ph": r"ph",
    "map": r"map|mean arterial pressure",
    "lactate": r"lactate|lactic acid",
    "creatinine": r"creatinine|cr",
    "platelets": r"platelets?|plt",
    "bilirubin": r"(?:total )?bili(?:rubin)?",
    "wbc": r"wbc|white (?:blood )?(?:cell )?count",
    "sodium": r"sodium|na",
    "potassium": r"potassium|k",
    "glucose": r"glucose|blood sugar|bg",
    "gcs": r"gcs|glasgow coma scale",
    "bmi": r"bmi|body mass index",
    "albumin": r"albumin",
}

# Words allowed between the name and the number: "lactate WAS 3.1", "GCS OF 13", "creatinine LEVEL 2.1"
FILLER = r"(?:\s+(?:was|is|of|level|count|at|now|today|on admission))*"
NUMBER = r"(-?\d+(?:\.\d+)?)"

VALUE_PATTERNS = {name: re.compile(r"(?<![\w/])(?:" + words + r")\b" + FILLER + r"\s*[:=]?\s*" + NUMBER,
                                   re.IGNORECASE)
                  for name, words in VALUE_NAMES.items()}

BLOOD_PRESSURE = re.compile(r"\b(?:bp|blood pressure)" + FILLER + r"\s*[:=]?\s*(\d{2,3})\s*/\s*(\d{2,3})",
                            re.IGNORECASE)
BASELINE_CREATININE = re.compile(r"baseline(?:\s+(?:creatinine|cr))?" + FILLER + r"\s*[:=]?\s*(\d+(?:\.\d+)?)",
                                 re.IGNORECASE)
WEIGHT_LOSS_PERCENT = re.compile(r"(\d{1,2}(?:\.\d)?)\s*%\s*(?:weight loss|(?:loss )?of (?:body )?weight)",
                                 re.IGNORECASE)

# Treatments and findings written as words, not numbers
FLAGS = {
    "vasopressors": r"norepinephrine|levophed|vasopressin|phenylephrine|epinephrine drip|pressors?\b",
    "oxygen_support": r"bipap|cpap|high[- ]flow|non[- ]?rebreather|intubat|mechanical ventilation|ventilator",
    "room_air": r"room air|\bra\b",
    "work_of_breathing": r"accessory muscle|increased work of breathing|labored breathing|retractions|"
                         r"unable to speak in full sentences",
    "altered_mental_status": r"altered mental status|\bams\b|confus|disorient|lethargic|obtunded|somnolent|"
                             r"unresponsive|delirium",
    "poor_intake": r"poor (?:oral )?intake|decreased (?:oral )?intake|not eating|eating less than|"
                   r"(?:<|less than)\s*\d+\s*%\s*of (?:meals|estimated)",
    "weight_loss": r"weight loss|lost \d+\s*(?:lb|lbs|pounds|kg)",
    "muscle_loss": r"muscle (?:loss|wasting)|temporal wasting|sarcopenia",
    "fat_loss": r"(?:subcutaneous )?fat loss|loss of subcutaneous fat",
    "dialysis": r"dialysis|\bcrrt\b|hemodialysis",
}
FLAG_PATTERNS = {name: re.compile(words, re.IGNORECASE) for name, words in FLAGS.items()}


# The range a real value can have
PLAUSIBLE = {"heart_rate": (20, 250), "resp_rate": (4, 80), "spo2": (40, 100), "po2": (20, 600),
             "pco2": (10, 150), "ph": (6.5, 8.0), "map": (20, 200), "sodium": (100, 180),
             "potassium": (1, 10), "gcs": (3, 15), "bmi": (10, 90), "creatinine": (0.1, 20),
             "lactate": (0.1, 30), "albumin": (0.5, 6), "wbc": (0.1, 200)}


def to_celsius(value):
    """101.3 (Fahrenheit) -> 38.5; values under 45 are already Celsius."""
    return round((value - 32) * 5 / 9, 1) if value > 45 else value


def extract_values(note):
    """Every number CleanClaim can read in the note: {'lactate': [3.1], 'resp_rate': [32, 24], ...}"""
    text = BASELINE_CREATININE.sub(" ", note)     # so the baseline is not read as a current creatinine
    values = {name: [float(v) for v in pattern.findall(text)] for name, pattern in VALUE_PATTERNS.items()}

    values["temp"] = [to_celsius(t) for t in values["temp"] if 30 <= to_celsius(t) <= 45]
    values["platelets"] = [p / 1000 if p > 1000 else p for p in values["platelets"]]   # 85000 -> 85
    values["wbc"] = [w / 1000 if w > 1000 else w for w in values["wbc"]]                 # 18400 -> 18.4

    # Keep only believable values ("T4 vertebra" is not a temperature of 4, "pulses 2+" is not a heart rate of 2)
    for name, (low, high) in PLAUSIBLE.items():
        values[name] = [v for v in values[name] if low <= v <= high]

    for systolic, diastolic in BLOOD_PRESSURE.findall(note):
        systolic, diastolic = float(systolic), float(diastolic)
        values.setdefault("sbp", []).append(systolic)
        values["map"].append(round((systolic + 2 * diastolic) / 3))

    baseline = BASELINE_CREATININE.search(note)
    if baseline and 0.1 <= float(baseline.group(1)) <= 15:
        values["baseline_creatinine"] = [float(baseline.group(1))]
    values["weight_loss_percent"] = [float(v) for v in WEIGHT_LOSS_PERCENT.findall(note)]

    return {name: found for name, found in values.items() if found}


NEGATED_BEFORE = re.compile(r"\b(?:no|not|denies|denied|without|negative for)\b[^.;\n]{0,25}$", re.IGNORECASE)


def extract_flags(note):
    """Treatments and findings written as words: {'vasopressors': 'norepinephrine', ...}
    "no confusion" or "denies weight loss" do NOT count."""
    flags = {}
    for name, pattern in FLAG_PATTERNS.items():
        for match in pattern.finditer(note):
            if not NEGATED_BEFORE.search(note[max(0, match.start() - 40):match.start()]):
                flags[name] = match.group(0)
                break
    return flags


# Step 2: check each high-risk diagnosis against published clinical criteria.
# Every check returns what was MET (with the number from the note) and what is MISSING.

def highest(values, name):
    return max(values[name]) if name in values else None


def lowest(values, name):
    return min(values[name]) if name in values else None


def result(diagnosis, status, criteria, met, missing, tip):
    return {"diagnosis": diagnosis, "status": status, "criteria": criteria,
            "met": met, "missing": missing, "tip": tip}


def check_sepsis(values, flags):
    """Sepsis-2 (SIRS) vs Sepsis-3 (organ dysfunction). Many payers only accept Sepsis-3."""
    sirs = []
    temp, hr, rr, wbc = highest(values, "temp"), highest(values, "heart_rate"), highest(values, "resp_rate"), highest(values, "wbc")
    if temp is not None and (temp > 38 or lowest(values, "temp") < 36):
        sirs.append(f"temperature {temp} C")
    if hr is not None and hr > 90:
        sirs.append(f"heart rate {hr:g}")
    if rr is not None and rr > 20:
        sirs.append(f"respiratory rate {rr:g}")
    if wbc is not None and (wbc > 12 or lowest(values, "wbc") < 4):
        sirs.append(f"WBC {wbc:g}")

    organ = []
    if highest(values, "lactate") and highest(values, "lactate") > 2:
        organ.append(f"lactate {highest(values, 'lactate'):g} (> 2)")
    if lowest(values, "map") and lowest(values, "map") < 65:
        organ.append(f"MAP {lowest(values, 'map'):g} (< 65)")
    if "vasopressors" in flags:
        organ.append(f"vasopressors ({flags['vasopressors']})")
    if lowest(values, "platelets") and lowest(values, "platelets") < 100:
        organ.append(f"platelets {lowest(values, 'platelets'):g}k (< 100)")
    if highest(values, "creatinine") and highest(values, "creatinine") >= 2.0:
        organ.append(f"creatinine {highest(values, 'creatinine'):g} (>= 2.0)")
    if highest(values, "bilirubin") and highest(values, "bilirubin") >= 2.0:
        organ.append(f"bilirubin {highest(values, 'bilirubin'):g} (>= 2.0)")
    if (lowest(values, "gcs") and lowest(values, "gcs") < 15) or "altered_mental_status" in flags:
        organ.append("altered mental status / GCS < 15")
    if (lowest(values, "po2") and lowest(values, "po2") < 60) or (lowest(values, "spo2") and lowest(values, "spo2") < 90):
        organ.append("hypoxemia (pO2 < 60 or SpO2 < 90)")

    criteria = "Sepsis-3: infection + organ dysfunction (SOFA); Sepsis-2: 2 or more SIRS signs"
    tip = "Document which organ dysfunction is caused by the sepsis (e.g. 'sepsis with septic AKI')."
    if organ:
        return result("Sepsis", "supported", criteria, sirs + organ, [], tip)
    if len(sirs) >= 2:
        return result("Sepsis", "weak", criteria, sirs, ["no organ dysfunction found - payers using Sepsis-3 may deny"], tip)
    return result("Sepsis", "denial risk", criteria, sirs, ["fewer than 2 SIRS signs", "no organ dysfunction"], tip)


def check_respiratory_failure(values, flags):
    """Acute respiratory failure: abnormal gas exchange AND respiratory distress or support."""
    gas, distress = [], []
    if lowest(values, "spo2") and lowest(values, "spo2") < 91:
        gas.append(f"SpO2 {lowest(values, 'spo2'):g}%" + (" on room air" if "room_air" in flags else ""))
    if lowest(values, "po2") and lowest(values, "po2") < 60:
        gas.append(f"pO2 {lowest(values, 'po2'):g} (< 60)")
    if highest(values, "pco2") and highest(values, "pco2") > 50 and lowest(values, "ph") and lowest(values, "ph") < 7.35:
        gas.append(f"pCO2 {highest(values, 'pco2'):g} with pH {lowest(values, 'ph'):g}")
    if highest(values, "resp_rate") and highest(values, "resp_rate") > 24:
        distress.append(f"respiratory rate {highest(values, 'resp_rate'):g} (> 24)")
    if "work_of_breathing" in flags:
        distress.append(f"work of breathing ({flags['work_of_breathing']})")
    if "oxygen_support" in flags:
        distress.append(f"respiratory support ({flags['oxygen_support']})")

    criteria = "Hypoxemia (SpO2 < 91% / pO2 < 60) or hypercapnia (pCO2 > 50, pH < 7.35) + distress or support"
    tip = "Document the gas exchange values and the signs of distress in the note, not only in the flowsheet."
    if gas and distress:
        return result("Acute respiratory failure", "supported", criteria, gas + distress, [], tip)
    if gas or distress:
        missing = ["no abnormal oxygen / CO2 value"] if not gas else ["no sign of distress or respiratory support"]
        return result("Acute respiratory failure", "weak", criteria, gas + distress, missing, tip)
    return result("Acute respiratory failure", "denial risk", criteria, [], ["no abnormal oxygen / CO2 value", "no sign of distress or respiratory support"], tip)


def check_aki(values, flags):
    """KDIGO: creatinine up 1.5 times the baseline (or by 0.3 within 48 hours), or dialysis."""
    creatinine, baseline = highest(values, "creatinine"), highest(values, "baseline_creatinine")
    criteria = "KDIGO: creatinine >= 1.5 x baseline, or +0.3 within 48 h"
    tip = "Document the baseline creatinine, so the rise is clear to a reviewer."
    if "dialysis" in flags:
        return result("Acute kidney injury", "supported", criteria, [f"dialysis ({flags['dialysis']})"], [], tip)
    if creatinine is None:
        return result("Acute kidney injury", "denial risk", criteria, [], ["no creatinine value in the note"], tip)
    if baseline is None:
        return result("Acute kidney injury", "weak", criteria, [f"creatinine {creatinine:g}"],
                      ["no baseline creatinine - the rise cannot be shown"], tip)
    ratio, rise = creatinine / baseline, creatinine - baseline
    met = [f"creatinine {creatinine:g} vs baseline {baseline:g} ({ratio:.1f}x, +{rise:.1f})"]
    if ratio >= 1.5 or rise >= 0.3:
        return result("Acute kidney injury", "supported", criteria, met, [], tip)
    return result("Acute kidney injury", "denial risk", criteria, met, ["rise is below the KDIGO criteria"], tip)


def check_malnutrition(values, flags):
    """ASPEN / Academy criteria: 2 or more characteristics (intake, weight loss, muscle loss, fat loss)."""
    met = [f"{name.replace('_', ' ')} ({flags[name]})"
           for name in ("poor_intake", "weight_loss", "muscle_loss", "fat_loss") if name in flags]
    if highest(values, "weight_loss_percent"):
        met.append(f"weight loss {highest(values, 'weight_loss_percent'):g}%")
    if lowest(values, "bmi") and lowest(values, "bmi") < 18.5:
        met.append(f"BMI {lowest(values, 'bmi'):g} (< 18.5)")
    criteria = "ASPEN/Academy: 2 or more of low intake, weight loss, muscle loss, fat loss (albumin is NOT a criterion)"
    tip = "The provider must document the diagnosis and its severity; the dietitian's findings support it."
    if len(met) >= 2:
        return result("Malnutrition", "supported", criteria, met, [], tip)
    missing = ["fewer than 2 malnutrition characteristics documented"]
    return result("Malnutrition", "weak" if met else "denial risk", criteria, met, missing, tip)


def check_encephalopathy(values, flags):
    """An altered mental state AND a cause that can explain it (metabolic, toxic, septic)."""
    mental = []
    if "altered_mental_status" in flags:
        mental.append(f"altered mental status ({flags['altered_mental_status']})")
    if lowest(values, "gcs") and lowest(values, "gcs") < 15:
        mental.append(f"GCS {lowest(values, 'gcs'):g}")
    cause = []
    if lowest(values, "sodium") and (lowest(values, "sodium") < 130 or highest(values, "sodium") > 150):
        cause.append(f"sodium {lowest(values, 'sodium'):g}")
    if lowest(values, "glucose") and (lowest(values, "glucose") < 70 or highest(values, "glucose") > 400):
        cause.append(f"glucose {highest(values, 'glucose'):g}")
    if highest(values, "pco2") and highest(values, "pco2") > 50:
        cause.append(f"pCO2 {highest(values, 'pco2'):g}")
    if highest(values, "creatinine") and highest(values, "creatinine") >= 2.0:
        cause.append(f"creatinine {highest(values, 'creatinine'):g}")
    if highest(values, "temp") and highest(values, "temp") > 38:
        cause.append(f"fever {highest(values, 'temp'):g} C")
    criteria = "Altered mental status (or GCS < 15) + an underlying metabolic, toxic or septic cause"
    tip = "Document the cause and the change from baseline mental status."
    if mental and cause:
        return result("Encephalopathy", "supported", criteria, mental + cause, [], tip)
    missing = (["no altered mental status documented"] if not mental else []) + \
              (["no metabolic / toxic / septic cause found"] if not cause else [])
    return result("Encephalopathy", "weak" if mental or cause else "denial risk", criteria, mental + cause, missing, tip)


CHECKS = {
    "Sepsis": check_sepsis,
    "Septic shock": check_sepsis,
    "Acute respiratory failure": check_respiratory_failure,
    "Acute kidney injury": check_aki,
    "Malnutrition": check_malnutrition,
    "Encephalopathy": check_encephalopathy,
}


def validate_note(note):
    """Clinical validation of every high-risk diagnosis documented in the note."""
    values, flags = extract_values(note), extract_flags(note)
    results = []
    for row in documented_diagnoses(note):
        check = CHECKS.get(row["condition"])
        if check:
            r = check(values, flags)
            r["diagnosis"], r["evidence"] = row["condition"], row["evidence"]
            results.append(r)
    return results


# Step 3: the REVERSE direction - the numbers show a condition, but no diagnosis is documented.
# Example: sodium 126 in the labs, but "hyponatremia" is never written -> query opportunity.

def lab_finding(values, name, label, low=None, high=None):
    """['sodium 126'] if the value is below `low` or above `high`, else []."""
    if name not in values:
        return []
    if low is not None and lowest(values, name) < low:
        return [f"{label} {lowest(values, name):g}"]
    if high is not None and highest(values, name) > high:
        return [f"{label} {highest(values, name):g}"]
    return []


def met_if_supported(check, values, flags):
    """The evidence from a step 2 check, but only when it fully meets the criteria."""
    r = check(values, flags)
    return r["met"] if r["status"] == "supported" else []


INFECTIONS = {"Pneumonia", "Urinary tract infection", "Cellulitis"}

INDICATOR_RULES = {
    # condition: (how to find the evidence, the answer options for the query)
    "Sepsis": (lambda v, f, docs: met_if_supported(check_sepsis, v, f) if docs & INFECTIONS else [],
               ["Sepsis (please document the source and any related organ dysfunction)",
                "Infection without sepsis", "SIRS of non-infectious origin"]),
    "Acute respiratory failure": (lambda v, f, docs: met_if_supported(check_respiratory_failure, v, f),
                                  ["Acute respiratory failure with hypoxia", "Acute respiratory failure with hypercapnia",
                                   "Hypoxemia without respiratory failure"]),
    "Acute kidney injury": (lambda v, f, docs: met_if_supported(check_aki, v, f),
                            ["Acute kidney injury", "Chronic kidney disease without acute injury"]),
    "Malnutrition": (lambda v, f, docs: met_if_supported(check_malnutrition, v, f),
                     ["Mild protein-calorie malnutrition", "Moderate protein-calorie malnutrition",
                      "Severe protein-calorie malnutrition", "No malnutrition"]),
    "Encephalopathy": (lambda v, f, docs: met_if_supported(check_encephalopathy, v, f),
                       ["Metabolic encephalopathy", "Toxic encephalopathy", "Delirium", "Dementia-related confusion"]),
    "Hyponatremia": (lambda v, f, docs: lab_finding(v, "sodium", "sodium", low=130),
                     ["Hyponatremia", "Hyponatremia due to dehydration / SIADH / medication (please specify)"]),
    "Hypernatremia": (lambda v, f, docs: lab_finding(v, "sodium", "sodium", high=150), ["Hypernatremia"]),
    "Hypokalemia": (lambda v, f, docs: lab_finding(v, "potassium", "potassium", low=3.0), ["Hypokalemia"]),
    "Hyperkalemia": (lambda v, f, docs: lab_finding(v, "potassium", "potassium", high=5.5), ["Hyperkalemia"]),
    "Thrombocytopenia": (lambda v, f, docs: lab_finding(v, "platelets", "platelets (k)", low=100),
                         ["Thrombocytopenia", "Thrombocytopenia due to medication / sepsis / other (please specify)"]),
}

# A documented diagnosis that already covers the condition: no query needed
ALSO_COVERED_BY = {
    "Sepsis": {"Septic shock"},
    "Acute respiratory failure": {"Respiratory failure (acuity not stated)", "Chronic respiratory failure"},
    "Encephalopathy": {"Delirium", "Dementia"},
}

# Every query offers these too, so it never pushes the doctor towards one answer
INDICATOR_QUERY_OPTIONS = ["Other (please specify)", "Unable to determine", "Not clinically significant"]


def find_indicator_queries(note):
    """Conditions the numbers point to, but the doctor never documented."""
    values, flags = extract_values(note), extract_flags(note)
    documented = {m["condition"] for m in find_mentions(note) if m["status"] in ("present", "possible")}
    queries = []
    for condition, (find_evidence, options) in INDICATOR_RULES.items():
        if condition in documented or documented & ALSO_COVERED_BY.get(condition, set()):
            continue
        evidence = find_evidence(values, flags, documented)
        if evidence:
            question = (f"The record shows: {'; '.join(evidence)}. Based on your clinical judgment, "
                        f"can you document a diagnosis that these findings represent, if any?")
            queries.append({"condition": condition, "indicators": evidence, "question": question,
                            "options": options + INDICATOR_QUERY_OPTIONS})
    return queries


if __name__ == "__main__":
    note = """HISTORY OF PRESENT ILLNESS: 74-year-old woman with fever, confusion and poor oral intake,
lost 12 lb over 3 months.

VITALS: T 101.8 F, HR 118, RR 30, BP 82/44, SpO2 86% on room air. Accessory muscle use.

LABS: WBC 18.4, lactate was 4.2, creatinine 2.4 (baseline creatinine 1.1), platelets 88,000,
total bilirubin 1.1, sodium 128, K 3.9, glucose 145. ABG: pH 7.31, pCO2 38, pO2 54.

ASSESSMENT AND PLAN:
1. Sepsis due to urinary tract infection - cultures, ceftriaxone, 30 mL/kg fluids, norepinephrine.
2. Acute hypoxic respiratory failure - BiPAP.
3. Acute kidney injury.
4. Acute metabolic encephalopathy.
"""
    print("NUMBERS FOUND:")
    for name, found in extract_values(note).items():
        print(f"  {name:22} {found}")
    print("\nWORDS FOUND:")
    for name, found in extract_flags(note).items():
        print(f"  {name:22} \"{found}\"")

    weak_note = """ASSESSMENT AND PLAN:
1. Sepsis - IV antibiotics. T 38.4, HR 104, WBC 13.1.
2. Acute respiratory failure - nasal cannula 2 L. SpO2 95%.
3. Acute kidney injury. Creatinine 1.4.
4. Severe malnutrition. Albumin 2.8.
"""
    icons = {"supported": "GREEN  supported", "weak": "YELLOW weak", "denial risk": "RED    denial risk"}
    for title, text in [("WELL-DOCUMENTED NOTE", note), ("WEAKLY DOCUMENTED NOTE", weak_note)]:
        print(f"\n=== {title} ===")
        for r in validate_note(text):
            print(f"\n{icons[r['status']]:20} {r['diagnosis']}")
            print(f"   criteria: {r['criteria']}")
            for m in r["met"]:
                print(f"   + {m}")
            for m in r["missing"]:
                print(f"   - {m}")
            if r["status"] != "supported":
                print(f"   tip: {r['tip']}")

    silent_note = """VITALS: T 38.9, HR 112, RR 26, BP 84/46, SpO2 88% on room air, started on high-flow oxygen.
LABS: sodium 126, K 2.9, creatinine 2.3 (baseline creatinine 1.0), platelets 72, lactate 3.4.

ASSESSMENT AND PLAN:
1. Pneumonia - ceftriaxone and azithromycin.
2. Type 2 diabetes - insulin.
"""
    print("\n=== NUMBERS WITHOUT A DIAGNOSIS (query opportunities) ===")
    for q in find_indicator_queries(silent_note):
        print(f"\nQUERY  {q['condition']}")
        print(f"   {q['question']}")
        for option in q["options"]:
            print(f"     [ ] {option}")