# app_data.py
# Saves everything the web demo needs into one small folder (app_data/),
# so the demo does not need the raw CMS files or the CERT data.

from pathlib import Path

import joblib
import pandas as pd

from load_icd10 import load_icd10_codes
from load_tabular import load_excludes1
from risk_score import load_risk_model
from train_risk_model import CATEGORY_FEATURES

# The app_data folder next to src/ (works from any folder, also on the cloud)
APP_DATA = Path(__file__).resolve().parent.parent / "app_data"
CODES_FILE = APP_DATA / "icd10_codes.csv"
RULES_FILE = APP_DATA / "excludes1.csv"
RISK_FILE = APP_DATA / "risk_model.joblib"


def export_app_data():
    """Create the app_data/ folder from the full project data."""
    APP_DATA.mkdir(exist_ok=True)

    load_icd10_codes().to_csv(CODES_FILE, index=False)
    load_excludes1().to_csv(RULES_FILE, index=False)

    model, background = load_risk_model()

    # The values the model knows for each category feature (for the app's dropdown menus)
    encoder = model.named_steps["prepare"].named_transformers_["categories"]
    choices = {feature: sorted(values.tolist())
               for feature, values in zip(CATEGORY_FEATURES, encoder.categories_)}

    joblib.dump({"model": model, "background": background, "choices": choices}, RISK_FILE)


def load_app_data():
    """Load everything the app needs from app_data/."""
    risk = joblib.load(RISK_FILE)
    return {
        "codes": pd.read_csv(CODES_FILE, dtype=str, keep_default_na=False),
        "rules": pd.read_csv(RULES_FILE, dtype=str, keep_default_na=False),
        "model": risk["model"],
        "background": risk["background"],
        "choices": risk["choices"],
    }


if __name__ == "__main__":
    export_app_data()

    for path in [CODES_FILE, RULES_FILE, RISK_FILE]:
        print(f"{str(path):28} {path.stat().st_size / 1_000_000:.1f} MB")
    print()

    data = load_app_data()
    print("Codes:", len(data["codes"]), "| Excludes1 rules:", len(data["rules"]))
    for feature, values in data["choices"].items():
        print(f"{feature:14} {len(values):3} choices, e.g. {values[:3]}")