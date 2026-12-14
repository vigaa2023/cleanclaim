# explain_risk.py
# Explains a risk prediction: which features pushed the risk up or down.

import joblib
import pandas as pd

from claims_data import load_claims, split_claims
from train_risk_model import FEATURES, MODEL_FILE


def background_mean(model, train):
    """The average prepared claim in the training data (the 'typical claim')."""
    prepare = model.named_steps["prepare"]
    return prepare.transform(train[FEATURES]).mean(axis=0)


def explain(model, background, claim):
    """Return how much each feature moved this claim's risk away from a typical claim."""
    prepare = model.named_steps["prepare"]
    weights = model.named_steps["model"].coef_[0]
    names = prepare.get_feature_names_out()

    x = prepare.transform(claim[FEATURES])[0]
    effects = weights * (x - background)

    # Add up the one-hot columns that belong to the same original feature
    totals = {}
    for feature in FEATURES:
        total = 0.0
        for name, effect in zip(names, effects):
            if name.startswith(f"categories__{feature}_") or name == f"numbers__{feature}":
                total += effect
        totals[feature] = total

    return pd.Series(totals).sort_values(ascending=False)


if __name__ == "__main__":
    model = joblib.load(MODEL_FILE)
    claims = load_claims()
    train, test = split_claims(claims)
    background = background_mean(model, train)

    # Look at the 3 riskiest claims in the test set
    test = test.copy()
    test["risk"] = model.predict_proba(test[FEATURES])[:, 1]
    riskiest = test.sort_values("risk", ascending=False).head(3)

    for _, row in riskiest.iterrows():
        claim = row.to_frame().T
        print(f"Claim {row['claim_id']} | risk {row['risk']:.0%} | "
              f"actual error: {row['has_error']} ({row['main_error']})")
        print(f"  {row['part']} | {row['provider_type']} | {row['n_lines']} lines")
        for feature, effect in explain(model, background, claim).items():
            arrow = "raises risk" if effect > 0 else "lowers risk"
            print(f"    {feature:15} {effect:+.2f}  {arrow}")
        print()