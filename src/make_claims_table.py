# make_claims_table.py
# Turns the CERT claim lines into ONE row per claim, with features and labels.

from pathlib import Path

import pandas as pd

from load_cert import load_cert

OUTPUT_FILE = Path("data/processed/cert_claims.csv")


def hcpcs_kind(code):
    """Describe a HCPCS code by its type instead of the exact code."""
    if pd.isna(code):
        return "none"        # no procedure code on this line
    if code[0].isdigit():
        return "CPT"         # numeric codes are CPT (Level I)
    return code[0]           # Level II codes: the letter shows the group (J = drugs, E = equipment...)


def most_common(values):
    """Return the most common value in a column (used inside groupby)."""
    return values.mode()[0]


def make_claims_table(cert):
    """Group the claim lines into one row per claim."""
    cert = cert.copy()
    cert["hcpcs_kind"] = cert["hcpcs"].apply(hcpcs_kind)
    cert["is_error"] = cert["decision"] == "Disagree"

    claims = cert.groupby("claim_id").agg(
        part=("part", "first"),
        provider_type=("provider_type", "first"),
        bill_type=("bill_type", "first"),
        has_drg=("drg", lambda s: s.notna().any()),
        hcpcs_kind=("hcpcs_kind", most_common),
        n_lines=("decision", "size"),
        n_codes=("hcpcs", "nunique"),
        has_error=("is_error", "any"),
    )

    # Bill type: keep the first 2 digits (type of facility + type of care)
    claims["bill_type"] = claims["bill_type"].str[:2].fillna("none")

    # The main error type of each claim (only claims with an error have one)
    errors = cert[cert["is_error"]]
    claims["main_error"] = errors.groupby("claim_id")["error"].agg(most_common)
    claims["main_error"] = claims["main_error"].fillna("none")

    return claims.reset_index()


if __name__ == "__main__":
    cert = load_cert()
    claims = make_claims_table(cert)

    print("Claims:", len(claims))
    print()
    print(claims.head())
    print()
    print("--- has_error ---")
    print(claims["has_error"].value_counts())
    print()
    print("--- main_error ---")
    print(claims["main_error"].value_counts())
    print()
    print("--- Error rate by part ---")
    print(claims.groupby("part")["has_error"].mean().sort_values(ascending=False))

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    claims.to_csv(OUTPUT_FILE, index=False)
    print()
    print("Saved", OUTPUT_FILE)