# risk_score.py
# Combines the CERT risk model with CleanClaim's own checks into one risk result with reasons.

import joblib
import pandas as pd

from check_claim import check_claim
from claims_data import load_claims, split_claims
from explain_risk import background_mean, explain
from load_icd10 import load_icd10_codes
from load_tabular import load_excludes1
from train_risk_model import FEATURES, MODEL_FILE

LOW_BELOW = 0.15    # base risk under 15% is LOW
HIGH_FROM = 0.30    # base risk of 30% or more is HIGH

FEATURE_REASONS = {
    "provider_type": "Provider type '{}' has a high historical error rate",
    "part": "Claims billed under '{}' have a higher error rate",
    "hcpcs_kind": "Procedure code group '{}' has a higher error rate",
    "bill_type": "Bill type '{}' has a higher error rate",
    "n_lines": "Many service lines on the claim ({})",
    "n_codes": "Many different procedure codes on the claim ({})",
    "has_drg": "Inpatient stay (DRG) = {}",
}


def load_risk_model():
    """Load the saved model and the 'typical claim' used for explanations."""
    model = joblib.load(MODEL_FILE)
    train, _ = split_claims(load_claims())
    return model, background_mean(model, train)


def base_level(risk):
    """Turn the base risk number into LOW / MEDIUM / HIGH."""
    if risk < LOW_BELOW:
        return "LOW"
    if risk < HIGH_FROM:
        return "MEDIUM"
    return "HIGH"


def risk_score(claim_info, claim_codes, age, sex, rules, codes, model, background,
               unsupported_codes=()):
    """Score one claim and list the reasons behind the score."""
    claim = pd.DataFrame([claim_info])
    base_risk = model.predict_proba(claim[FEATURES])[0, 1]
    level = base_level(base_risk)
    reasons = []

    # 1. CleanClaim's own checks: specific problems found in THIS claim
    issues = check_claim(claim_codes, age, sex, rules, codes)
    for issue in issues:
        reasons.append(f"{issue['level']}: {issue['code']} - {issue['message']}")
    for code in unsupported_codes:
        reasons.append(f"ERROR: {code} - not supported by the documentation")

    # 2. Problems raise the level: an ERROR means HIGH, anything else at least MEDIUM
    has_error = any(i["level"] == "ERROR" for i in issues) or len(unsupported_codes) > 0
    if has_error:
        level = "HIGH"
    elif issues and level == "LOW":
        level = "MEDIUM"

    # 3. Why this TYPE of claim is risky (the 2 biggest effects from the CERT model)
    effects = explain(model, background, claim)
    for feature, effect in effects.head(2).items():
        if effect > 0.2:
            reasons.append("CERT: " + FEATURE_REASONS[feature].format(claim_info[feature]))

    return {"level": level, "base_risk": base_risk, "reasons": reasons}


if __name__ == "__main__":
    model, background = load_risk_model()
    rules = load_excludes1()
    codes = load_icd10_codes()

    examples = [
        # (title, provider type, codes on the claim, codes the documentation does not support)
        ("Clean claim", "Ophthalmology", ["H25.11"], []),
        ("Unspecified code", "Ophthalmology", ["E78.5"], []),
        ("Excludes1 conflict + unsupported code", "Ophthalmology", ["K81.0", "K80.00"], ["K80.00"]),
        ("Clean claim, high-risk provider type", "Emergency Medicine", ["H25.11"], []),
    ]

    for title, provider_type, claim_codes, unsupported in examples:
        claim_info = {
            "part": "1. Part B",
            "provider_type": provider_type,
            "bill_type": "none",
            "hcpcs_kind": "CPT",
            "n_lines": 2,
            "n_codes": 2,
            "has_drg": False,
        }
        result = risk_score(claim_info, claim_codes, 70, "F", rules, codes,
                            model, background, unsupported)
        print(f"{title}: {provider_type} {claim_codes}")
        print(f"  Risk level: {result['level']}  "
              f"(similar claims had errors {result['base_risk']:.0%} of the time)")
        for reason in result["reasons"]:
            print("   -", reason)
        print()