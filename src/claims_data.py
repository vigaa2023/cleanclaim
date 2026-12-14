# claims_data.py
# Loads the claims table and splits it into a training set and a test set.

from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

CLAIMS_FILE = Path("data/processed/cert_claims.csv")


def load_claims(path=CLAIMS_FILE):
    """Load the one-row-per-claim table made by make_claims_table.py."""
    return pd.read_csv(path, dtype={"claim_id": str, "bill_type": str})


def split_claims(claims):
    """Split claims 80/20. The same random_state always gives the same split."""
    train, test = train_test_split(
        claims,
        test_size=0.2,
        random_state=42,
        stratify=claims["has_error"],
    )
    return train, test