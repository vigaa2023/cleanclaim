# load_cert.py
# Loads the Medicare CERT data: real claims that Medicare's reviewers checked.

from pathlib import Path

import pandas as pd

CERT_FILE = Path("data/raw/cert/cert_2025.csv")

# Short, simple names for the original column names
COLUMN_NAMES = {
    "claim_control_number": "claim_id",
    "Part": "part",
    "DRG": "drg",
    "HCPCS Procedure Code": "hcpcs",
    "Provider Type": "provider_type",
    "Type of Bill": "bill_type",
    "Review Decision": "decision",
    "Error Code": "error",
}


def load_cert(path=CERT_FILE):
    """Load the CERT data. Each row is one line (one service) of a claim."""
    cert = pd.read_csv(path, dtype=str)
    cert = cert.rename(columns=COLUMN_NAMES)
    return cert


if __name__ == "__main__":
    cert = load_cert()

    print("Rows (claim lines):", len(cert))
    print("Unique claims:", cert["claim_id"].nunique())
    print("Provider types:", cert["provider_type"].nunique())
    print()
    print(cert.head())
    print()

    print("--- Part ---")
    print(cert["part"].value_counts())
    print()

    print("--- Review decision vs error code ---")
    print(pd.crosstab(cert["error"], cert["decision"]))
    print()

    # A claim "had an error" if ANY of its lines was a Disagree
    line_has_error = cert["decision"] == "Disagree"
    claim_has_error = line_has_error.groupby(cert["claim_id"]).any()
    print("Claims with at least one error:", claim_has_error.sum())
    print(f"Claim error rate: {claim_has_error.mean():.1%}")