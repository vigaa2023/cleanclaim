# full_review.py
# ONE call that runs everything CleanClaim can do on a note + a claim, and returns one list of
# findings ranked by money, plus a summary:
#   Day 2  missed diagnoses          Day 3  vague codes + documentation queries
#   Day 4  clinical validation risk  Day 4  queries from abnormal labs / vitals
#   Day 5  dollar value of each      Day 6  coding edits with CARC codes

from clinical_validation import find_indicator_queries, validate_note
from coding_edits import run_coding_edits
from missed_codes import CONDITION_CODES, check_note_against_claim
from money_impact import BASE_RATE, DOLLARS_PER_RAF, claim_impact, describe_value, drg_for
from specificity import check_claim_specificity, find_query_opportunities

# The code a diagnosis would most likely get IF the doctor confirms it in a query (for ranking only).
# These values are for the CDI team's worklist and must NEVER be shown to the doctor in a query.
QUERY_EXAMPLE_CODES = {
    "Heart failure": "I50.23", "Malnutrition": "E43", "Acute kidney injury": "N17.9",
    "Chronic kidney disease": "N18.4", "Anemia": "D62", "Depression": "F32.1", "Obesity": "Z68.41",
    "Sepsis": "A41.9", "Acute respiratory failure": "J96.01", "Encephalopathy": "G93.41",
    "Hyponatremia": "E87.1", "Hypernatremia": "E87.0", "Hypokalemia": "E87.6", "Hyperkalemia": "E87.5",
    "Thrombocytopenia": "D69.6",
}

SEVERITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


def item(kind, severity, code, title, detail, evidence="", carc="", impact=None, action=""):
    impact = impact or {}
    return {"type": kind, "severity": severity, "code": code, "title": title, "detail": detail,
            "evidence": evidence, "carc": carc, "action": action,
            "potential": kind.startswith("Query"),          # queries: worth this only IF the doctor confirms
            "drg_dollars": impact.get("drg_dollars", 0.0), "raf_change": impact.get("raf_change", 0.0)}


def query_impact(condition, principal, secondary):
    """What a query could be worth if the doctor confirms the diagnosis (for ranking only)."""
    example = QUERY_EXAMPLE_CODES.get(condition)
    if not example:
        return None
    if condition == "Sepsis":
        # Sepsis present on admission becomes the PRINCIPAL diagnosis (guideline I.C.1.d.4),
        # so the whole DRG family changes, e.g. pneumonia DRG 195 -> sepsis DRG 871
        before, after = drg_for(principal, secondary), drg_for(example, [principal] + secondary)
        if before and after:
            return {"drg_dollars": round((after["weight"] - before["weight"]) * BASE_RATE, 2)}
    return claim_impact(principal, secondary, added=[example])


def codes_on_claim_for(condition, claim):
    """The claim codes that code this condition (e.g. 'Sepsis' -> ['A41.9'])."""
    prefixes = tuple(CONDITION_CODES.get(condition, []))
    return [c for c in claim if prefixes and c.startswith(prefixes)]


def full_review(note, claim, age=None, sex=None, codes=None, tokenizer=None, model=None, inpatient=True):
    """Every finding for one note + claim (claim codes in order: principal first)."""
    principal, secondary = (claim[0], claim[1:]) if claim else ("", [])
    findings = []
    upgrades = check_claim_specificity(note, claim, codes, tokenizer, model)

    # Day 2: diagnoses in the note but not on the claim
    for m in check_note_against_claim(note, claim, codes, tokenizer, model, inpatient):
        s = m["suggestion"]
        if s is not None and s["code"] in [u["better_code"] for u in upgrades]:
            continue        # same fix as a vague-code upgrade below (e.g. E11.9 -> E11.65): report it once
        if s is None:
            findings.append(item("Missed diagnosis", "MEDIUM", "", m["condition"],
                                 "Documented but not coded; no code suggested - needs a coder",
                                 m["evidence"], action="Code it"))
            continue
        impact = claim_impact(principal, secondary, added=[s["code"]])
        findings.append(item("Missed diagnosis", "HIGH" if impact["drg_dollars"] > 0 else "MEDIUM", s["code"],
                             m["condition"], f"Add {s['code']} {s['description']} ({describe_value(s['code'])})",
                             m["evidence"], impact=impact, action="Add the code"))

    # Day 3: vague codes on the claim, when the note already has the detail
    for u in upgrades:
        impact = claim_impact(principal, secondary, added=[u["better_code"]], removed=[u["claim_code"]])
        findings.append(item("Vague code", "MEDIUM", u["claim_code"], f"{u['claim_code']} -> {u['better_code']}",
                             f"Replace with {u['better_code']} {u['better_description']}", u["evidence"],
                             impact=impact, action="Replace the code"))

    # Day 3: documentation too vague -> query the doctor (value = only IF the doctor confirms)
    for q in find_query_opportunities(note):
        impact = query_impact(q["condition"], principal, secondary)
        findings.append(item("Query: specificity", "MEDIUM", "", q["condition"],
                             f"Missing: {', '.join(q['missing'])}. {q['why']}", q["evidence"],
                             impact=impact, action="Send query"))

    # Day 4: abnormal labs / vitals with no diagnosis -> query the doctor
    for q in find_indicator_queries(note):
        impact = query_impact(q["condition"], principal, secondary)
        findings.append(item("Query: clinical indicators", "MEDIUM", "", q["condition"],
                             "Findings with no documented diagnosis: " + "; ".join(q["indicators"]),
                             impact=impact, action="Send query"))

    # Day 4: diagnoses on the claim that the clinical evidence does not support -> money at risk
    for r in validate_note(note):
        if r["status"] == "supported":
            continue
        on_claim = codes_on_claim_for(r["diagnosis"], claim)
        impact = claim_impact(principal, secondary, removed=on_claim) if on_claim else None
        findings.append(item("Denial risk", "HIGH" if r["status"] == "denial risk" else "MEDIUM",
                             ", ".join(on_claim), r["diagnosis"],
                             f"{r['status']}: " + "; ".join(r["missing"]) + f". Tip: {r['tip']}",
                             r["evidence"], impact=impact, action="Strengthen documentation"))

    # Day 6: coding edits (with the CARC a payer would send)
    level_to_severity = {"ERROR": "HIGH", "WARNING": "MEDIUM", "INFO": "LOW"}
    for e in run_coding_edits(claim, age, sex):
        findings.append(item("Coding edit", level_to_severity[e["level"]], e["code"], e["edit"], e["message"],
                             carc=e["carc"], action="Fix before billing" if e["level"] == "ERROR" else "Review"))

    findings.sort(key=lambda f: (-abs(f["drg_dollars"]), SEVERITY_ORDER[f["severity"]]))
    return {"findings": findings, "summary": summarize(principal, secondary, findings)}


def summarize(principal, secondary, findings):
    """Totals. A DRG pays for its HIGHEST severity, so values are NOT simply added up:
    each total is one before/after calculation with all the changes of that kind together."""
    added = [f["code"] for f in findings if f["type"] == "Missed diagnosis" and f["code"]]
    upgrades = [f["title"].split(" -> ") for f in findings if f["type"] == "Vague code"]
    confirmed = claim_impact(principal, secondary,
                             added=added + [new for _, new in upgrades], removed=[old for old, _ in upgrades])

    at_risk_codes = [c for f in findings if f["type"] == "Denial risk" and f["code"] for c in f["code"].split(", ")]
    at_risk = claim_impact(principal, secondary, removed=at_risk_codes)

    return {"findings": len(findings),
            "high": sum(f["severity"] == "HIGH" for f in findings),
            "queries": sum(f["type"].startswith("Query") for f in findings),
            "coding_errors": sum(f["type"] == "Coding edit" and f["severity"] == "HIGH" for f in findings),
            "drg_now": confirmed["drg_before"], "drg_after_fixes": confirmed["drg_after"],
            "dollars_to_gain": confirmed["drg_dollars"], "dollars_at_risk": max(0.0, -at_risk["drg_dollars"]),
            "raf_change": confirmed["raf_change"],
            "hcc_dollars_per_year": round(confirmed["raf_change"] * DOLLARS_PER_RAF, 2)}


def print_review(review):
    s = review["summary"]
    drg = s["drg_now"]
    print(f"Current DRG: {drg['drg']} {drg['title']}" if drg else "Current DRG: no estimate")
    print(f"{s['findings']} findings ({s['high']} high), {s['queries']} queries, {s['coding_errors']} coding errors")
    print(f"To gain from coding fixes: ${s['dollars_to_gain']:,.0f} per stay"
          f" | At risk in clinical validation: ${s['dollars_at_risk']:,.0f}"
          f" | RAF {s['raf_change']:+g} (${s['hcc_dollars_per_year']:,.0f}/year)")
    print("(~ = potential: only if the doctor confirms the diagnosis in a query)\n")
    for f in review["findings"]:
        money = f"${f['drg_dollars']:+,.0f}" if f["drg_dollars"] else ""
        money = "~" + money if money and f["potential"] else money
        carc = f" [CARC {f['carc']}]" if f["carc"] else ""
        code = f" ({f['code']})" if f["code"] and f["code"] not in f["title"] else ""
        print(f"{f['severity']:6} {money:>9}  {f['type']:27} {f['title']}{code}{carc}")
        print(f"{'':18}{f['detail'][:130]}")
        if f["evidence"]:
            print(f"{'':18}note: \"{f['evidence'][:110]}\"")


if __name__ == "__main__":
    note = """HISTORY OF PRESENT ILLNESS: 78-year-old man with COPD, hypertension, CKD and type 2 diabetes,
admitted with fever, productive cough and confusion. Poor oral intake for 2 weeks, lost 10 lb.

VITALS: T 38.9, HR 112, RR 28, BP 86/48, SpO2 87% on room air, started on BiPAP.
LABS: WBC 17.2, lactate 3.6, creatinine 2.6 (baseline creatinine 1.2), sodium 127, platelets 96.

ASSESSMENT AND PLAN:
1. Pneumonia, right lower lobe - ceftriaxone and azithromycin.
2. Acute hypoxic respiratory failure - BiPAP.
3. Heart failure - continue home furosemide.
4. Type 2 diabetes - insulin sliding scale.
5. Chronic kidney disease stage 3b.
"""
    claim = ["J18.9", "J44.9", "I10", "N18.32", "E11.9"]

    from app_data import load_app_data
    from support_checker import load_support_model

    codes = load_app_data()["codes"]
    tokenizer, model = load_support_model()
    print(f"CLAIM {claim}  (inpatient, 78M)\n")
    print_review(full_review(note, claim, 78, "M", codes, tokenizer, model))