# train_risk_model.py
# Trains models that predict the risk that a claim has an error, and compares them.

from pathlib import Path

import joblib
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from baseline_risk import fit_baseline, predict_baseline
from claims_data import load_claims, split_claims

MODEL_FILE = Path("models/risk_model.joblib")

CATEGORY_FEATURES = ["part", "provider_type", "bill_type", "hcpcs_kind"]
NUMBER_FEATURES = ["n_lines", "n_codes", "has_drg"]
FEATURES = CATEGORY_FEATURES + NUMBER_FEATURES


def make_prepare():
    """Turn the features into numbers a model can use."""
    return ColumnTransformer([
        ("categories",
         OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=30, sparse_output=False),
         CATEGORY_FEATURES),
        ("numbers", StandardScaler(), NUMBER_FEATURES),
    ])


def make_logistic():
    return Pipeline([("prepare", make_prepare()),
                     ("model", LogisticRegression(max_iter=1000))])


def make_boosting():
    return Pipeline([("prepare", make_prepare()),
                     ("model", HistGradientBoostingClassifier(random_state=42))])


def report(name, truth, risk):
    """Print AUC (higher is better) and Brier score (lower is better)."""
    print(f"{name:22}{roc_auc_score(truth, risk):8.3f}{brier_score_loss(truth, risk):8.3f}")


if __name__ == "__main__":
    claims = load_claims()
    train, test = split_claims(claims)
    truth = test["has_error"]

    rates, overall_rate = fit_baseline(train)

    logistic = make_logistic().fit(train[FEATURES], train["has_error"])
    boosting = make_boosting().fit(train[FEATURES], train["has_error"])

    print(f"{'':22}{'AUC':>8}{'Brier':>8}")
    report("Baseline", truth, predict_baseline(test, rates, overall_rate))
    report("Logistic regression", truth, logistic.predict_proba(test[FEATURES])[:, 1])
    report("Gradient boosting", truth, boosting.predict_proba(test[FEATURES])[:, 1])

    MODEL_FILE.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(logistic, MODEL_FILE)
    print()
    print("Saved the logistic regression to", MODEL_FILE)