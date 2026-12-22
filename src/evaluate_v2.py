# evaluate_v2.py
# MEASURES CleanClaim 2.0: runs the full review on every test claim (made by make_test_claims.py)
# and counts how many of the PLANTED errors it catches, and how often it flags a CLEAN claim.
# Run it from the main cleanclaim folder:  python src/evaluate_v2.py   (takes a few minutes)

import json
import re
import time
from pathlib import Path

import pandas as pd

from app_data import APP_DATA, load_app_data
from full_review import full_review
from load_notes import load_notes
from missed_codes import CONDITION_CODES
from money_impact import claim_impact

TEST_CLAIMS = Path("data/processed/test_claims.csv")
RESULTS = Path("data/processed/test_results.csv")      # one row per claim (not pushed: data/)
SUMMARY = APP_DATA / "evaluation_v2.json"              # only numbers, no note text: safe to push

# The coding edit that should fire for each planted error (its 'title' in the findings list)
EDIT_FOR_ERROR = {"Invalid code": "Invalid code", "Not allowed as principal": "Not allowed as principal",
                  "Excludes1": "Excludes1", "Sex mismatch": "Age / sex"}


def covers(condition, code):
    """True if a finding about this condition is about this code (e.g. 'Hypertension' covers I10)."""
    return any(code.startswith(prefix) for prefix in CONDITION_CODES.get(condition, []))


def mentions_code(text, code):
    """True if the code appears in the text as a whole code ('E66.2' is in 'with E66.2: ...', not in 'E66.21')."""
    return re.search(r"(?<![\w.])" + re.escape(code) + r"(?![\w.])", text) is not None


def matching_finding(row, findings):
    """The finding that catches the planted error, or None if CleanClaim missed it."""
    for f in findings:
        if row["error_type"] == "Missed diagnosis":
            if f["type"] == "Missed diagnosis" and covers(f["title"], row["error_code"]):
                return f
        elif f["type"] == "Coding edit" and f["title"] == EDIT_FOR_ERROR[row["error_type"]]:
            if mentions_code(f["code"] + " " + f["detail"], row["error_code"]):
                return f
    return None


def review_claim(row, note, codes, tokenizer, model):
    claim = row["claim_codes"].split("|")
    findings = full_review(note, claim, row["age"], row["sex"], codes, tokenizer, model)["findings"]
    found = matching_finding(row, findings) if row["error_type"] != "None" else None

    planted_dollars = 0.0
    if row["error_type"] == "Missed diagnosis":            # what the forgotten code was worth
        planted_dollars = claim_impact(claim[0], claim[1:], added=[row["error_code"]])["drg_dollars"]

    return {"claim_id": row["claim_id"], "error_type": row["error_type"], "error_code": row["error_code"],
            "caught": found is not None, "caught_by": found["title"] if found else "",
            "carc": found["carc"] if found else "",
            "planted_dollars": planted_dollars, "found_dollars": found["drg_dollars"] if found else 0.0,
            # On a clean claim, these would be FALSE ALARMS:
            "missed_dx_flags": sum(f["type"] == "Missed diagnosis" for f in findings),
            "coding_errors": sum(f["type"] == "Coding edit" and f["severity"] == "HIGH" for f in findings),
            # Documentation findings (queries, clinical validation) are not errors on the claim itself
            "documentation_findings": sum(f["type"].startswith(("Query", "Denial")) for f in findings),
            "findings": len(findings)}


def summarize(results):
    planted = results[results["error_type"] != "None"]
    clean = results[results["error_type"] == "None"]
    by_type = planted.groupby("error_type")["caught"].agg(["sum", "count"])
    missed = results[results["error_type"] == "Missed diagnosis"]
    return {
        "what_this_measures": ("Every CleanClaim checker run end to end on fictional claims built from public "
                               "MTSamples notes, each with one planted error (or none). The claims are built with "
                               "CleanClaim's own note reader, so this does NOT measure how often the note reader "
                               "itself is right: that needs an expert (see make_review_sheet.py)."),
        "test_claims": len(results),
        "planted_errors": len(planted),
        "caught": int(planted["caught"].sum()),
        "detection_rate": round(planted["caught"].mean(), 3),
        "detection_by_type": {t: {"caught": int(r["sum"]), "planted": int(r["count"]),
                                  "rate": round(r["sum"] / r["count"], 3)} for t, r in by_type.iterrows()},
        "clean_claims": len(clean),
        "clean_claims_with_false_alarm": int(((clean["missed_dx_flags"] > 0) | (clean["coding_errors"] > 0)).sum()),
        "false_alarm_rate": round(((clean["missed_dx_flags"] > 0) | (clean["coding_errors"] > 0)).mean(), 3),
        "clean_claims_with_documentation_findings": int((clean["documentation_findings"] > 0).sum()),
        "missed_dx_dollars_planted": round(missed["planted_dollars"].sum(), 2),
        "missed_dx_dollars_found": round(missed["found_dollars"].sum(), 2),
    }


def print_summary(s):
    print(f"\n=== CleanClaim 2.0 on {s['test_claims']} test claims ===\n")
    print(f"{'PLANTED ERROR':28} {'CAUGHT':>8}  RATE")
    for error_type, r in s["detection_by_type"].items():
        print(f"{error_type:28} {r['caught']:>3} / {r['planted']:<3} {r['rate']:6.0%}")
    print(f"{'ALL PLANTED ERRORS':28} {s['caught']:>3} / {s['planted_errors']:<3} {s['detection_rate']:6.0%}")
    print(f"\nClean claims flagged by mistake (false alarms): {s['clean_claims_with_false_alarm']} of "
          f"{s['clean_claims']}  ({s['false_alarm_rate']:.0%})")
    print(f"Clean claims with a documentation finding (query / clinical validation): "
          f"{s['clean_claims_with_documentation_findings']} of {s['clean_claims']}")
    print(f"\nMissed diagnoses: the forgotten codes were worth ${s['missed_dx_dollars_planted']:,.0f} "
          f"in DRG payment; CleanClaim's suggestions are worth ${s['missed_dx_dollars_found']:,.0f}")


if __name__ == "__main__":
    from support_checker import load_support_model

    claims = pd.read_csv(TEST_CLAIMS, keep_default_na=False)
    notes = load_notes()
    codes = load_app_data()["codes"]
    tokenizer, model = load_support_model()

    start, rows = time.time(), []
    for number, (_, row) in enumerate(claims.iterrows(), start=1):
        rows.append(review_claim(row, notes.loc[int(row["note_index"]), "transcription"], codes, tokenizer, model))
        if number % 50 == 0:
            print(f"  reviewed {number} of {len(claims)} claims ({time.time() - start:.0f} seconds)")

    results = pd.DataFrame(rows)
    results.to_csv(RESULTS, index=False)
    summary = summarize(results)
    SUMMARY.write_text(json.dumps(summary, indent=2))
    print_summary(summary)
    print(f"\nSaved: {RESULTS} (every claim) and {SUMMARY} (the numbers)")

    not_caught = results[(results["error_type"] != "None") & ~results["caught"]]
    if len(not_caught):
        print("\nNot caught (look at these to improve CleanClaim):")
        print(not_caught[["claim_id", "error_type", "error_code"]].head(10).to_string(index=False))