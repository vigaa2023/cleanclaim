# make_worklist.py
# Builds the CDI WORKLIST for the app: every test claim (from make_test_claims.py) reviewed by
# CleanClaim, one row per claim, so the team can work the claims with the most money first.
# Only codes and numbers are saved (no note text), so app_data/worklist.csv is safe to push.
# Run it from the main cleanclaim folder:  python src/make_worklist.py   (takes a few minutes)

import time
from pathlib import Path

import pandas as pd

from app_data import APP_DATA, load_app_data
from full_review import full_review
from load_notes import load_notes

TEST_CLAIMS = Path("data/processed/test_claims.csv")
WORKLIST = APP_DATA / "worklist.csv"


def worklist_row(row, review):
    """One worklist line: what the claim is, how much is at stake, and what to do first."""
    s, findings = review["summary"], review["findings"]
    queries = [f for f in findings if f["potential"]]
    top = findings[0] if findings else None
    return {
        "claim_id": row["claim_id"], "specialty": row["specialty"], "age": row["age"], "sex": row["sex"],
        "claim_codes": row["claim_codes"].replace("|", ", "),
        "drg_now": s["drg_now"]["drg"] if s["drg_now"] else "",
        "drg_after_fixes": s["drg_after_fixes"]["drg"] if s["drg_after_fixes"] else "",
        "dollars_to_gain": s["dollars_to_gain"],                         # confirmed: coding fixes
        "dollars_at_risk": s["dollars_at_risk"],                         # clinical validation risk
        "best_query_dollars": max([f["drg_dollars"] for f in queries], default=0.0),   # only IF confirmed
        "raf_change": s["raf_change"],
        "findings": s["findings"], "high": s["high"], "queries": s["queries"],
        "coding_errors": s["coding_errors"],
        "missed_diagnoses": sum(f["type"] == "Missed diagnosis" for f in findings),
        "denial_risks": sum(f["type"] == "Denial risk" for f in findings),
        "clean": s["coding_errors"] == 0 and not any(f["type"] == "Missed diagnosis" for f in findings),
        "first_action": f"{top['action']}: {top['title']}" if top else "",
        "planted_error": row["error_type"],                              # the test answer (for the demo)
    }


if __name__ == "__main__":
    from support_checker import load_support_model

    claims = pd.read_csv(TEST_CLAIMS, keep_default_na=False)
    notes = load_notes()
    codes = load_app_data()["codes"]
    tokenizer, model = load_support_model()

    start, rows = time.time(), []
    for number, (_, row) in enumerate(claims.iterrows(), start=1):
        note = notes.loc[int(row["note_index"]), "transcription"]
        review = full_review(note, row["claim_codes"].split("|"), row["age"], row["sex"], codes, tokenizer, model)
        rows.append(worklist_row(row, review))
        if number % 50 == 0:
            print(f"  reviewed {number} of {len(claims)} claims ({time.time() - start:.0f} seconds)")

    worklist = pd.DataFrame(rows)
    worklist["priority_dollars"] = worklist["dollars_to_gain"] + worklist["dollars_at_risk"]
    worklist = worklist.sort_values(["priority_dollars", "high"], ascending=False)
    worklist.to_csv(WORKLIST, index=False)

    print(f"\nWorklist: {len(worklist)} claims   saved to {WORKLIST}")
    print(f"Clean claims (no coding error, no missed diagnosis): {worklist['clean'].mean():.0%}")
    print(f"Claims with at least one query: {(worklist['queries'] > 0).mean():.0%}")
    print(f"Claims with a clinical validation risk: {(worklist['denial_risks'] > 0).mean():.0%}")
    print(f"To gain from coding fixes: ${worklist['dollars_to_gain'].sum():,.0f}"
          f"   At risk: ${worklist['dollars_at_risk'].sum():,.0f}")
    print("\nTop 5 claims to work first:")
    print(worklist[["claim_id", "specialty", "priority_dollars", "high", "first_action"]]
          .head(5).to_string(index=False))