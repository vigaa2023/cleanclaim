# pipeline.py
# Runs every CleanClaim check on one claim and builds a readable report.

import re

from app_data import load_app_data
from load_icd10 import add_dot
from queries import make_query
from risk_score import risk_score
from rules import check_specificity
from support_checker import check_support, load_support_model

LEVEL_ICONS = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🔴"}


def clean_codes(codes_text):
    """Turn text like 'e785, K81.0  k8000' into ['E78.5', 'K81.0', 'K80.00']."""
    claim_codes = []
    for piece in re.split(r"[,;\s]+", codes_text):
        plain = piece.replace(".", "").strip().upper()
        if plain and add_dot(plain) not in claim_codes:
            claim_codes.append(add_dot(plain))
    return claim_codes


def analyze_claim(documentation, codes_text, age, sex, claim_info, data, tokenizer, support_model):
    """Run all checks on one claim and return the results."""
    claim_codes = clean_codes(codes_text)

    # 1. Does the documentation support each code? (the fine-tuned BiomedBERT model)
    support = check_support(documentation, claim_codes, data["codes"], tokenizer, support_model)
    invalid = [r["code"] for r in support if not r["valid"]]
    valid_codes = [r["code"] for r in support if r["valid"]]
    unsupported = [r["code"] for r in support if r["valid"] and not r["supported"]]

    # 2. Rule checks + CERT risk model, combined into one risk level
    risk = risk_score(claim_info, valid_codes, age, sex, data["rules"], data["codes"],
                      data["model"], data["background"], unsupported)
    if invalid:
        risk["level"] = "HIGH"
        risk["reasons"] = [f"ERROR: {code} - not a valid ICD-10-CM code" for code in invalid] \
                          + risk["reasons"]

        # 3. Non-leading questions for the doctor, one per specificity opportunity.
    #    Only for SUPPORTED codes: never ask about a condition the doctor did not document.
    supported_codes = [r["code"] for r in support if r["valid"] and r["supported"]]
    descriptions = dict(zip(data["codes"]["code_dotted"], data["codes"]["description"]))
    queries = [make_query(problem, descriptions)
               for problem in check_specificity(supported_codes, data["codes"])
               if problem["level"] == "INFO"]

    return {"codes": claim_codes, "support": support, "risk": risk, "queries": queries}


def format_report(result):
    """Turn the results into a Markdown report (used by the terminal and the web app)."""
    risk = result["risk"]
    lines = [
        f"## {LEVEL_ICONS[risk['level']]} Risk level: {risk['level']}",
        f"Similar Medicare claims had errors **{risk['base_risk']:.0%}** of the time.",
        "",
        "### Code support",
        "| Code | Description | Supported? | Probability | Evidence |",
        "|---|---|---|---|---|",
    ]
    for r in result["support"]:
        if not r["valid"]:
            lines.append(f"| {r['code']} | *not a valid ICD-10-CM code* | ❌ | - | - |")
        else:
            verdict = "✅ Yes" if r["supported"] else "❌ No"
            evidence = r["evidence"] if r["supported"] else "*no matching diagnosis*"
            lines.append(f"| {r['code']} | {r['description']} | {verdict} "
                         f"| {r['probability']:.2f} | {evidence} |")

    lines += ["", "### Reasons"]
    lines += [f"- {reason}" for reason in risk["reasons"]] or ["- No problems found"]

    if result["queries"]:
        lines += ["", "### Questions for the doctor"]
        for query in result["queries"]:
            lines += ["```", query, "```"]

    return "\n".join(lines)


if __name__ == "__main__":
    data = load_app_data()
    tokenizer, support_model = load_support_model()

    claim_info = {"part": "1. Part B", "provider_type": "Internal Medicine", "bill_type": "none",
                  "hcpcs_kind": "CPT", "n_lines": 2, "n_codes": 2, "has_drg": False}

    result = analyze_claim(
        documentation="Acute cholecystitis. Hyperlipidemia.",
        codes_text="K81.0, k8000, E78.5, XYZ",
        age=82, sex="M", claim_info=claim_info,
        data=data, tokenizer=tokenizer, support_model=support_model,
    )
    print(format_report(result))