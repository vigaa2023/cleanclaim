# baseline_risk.py
# Baseline risk: the historical error rate of the claim's provider type.

from sklearn.metrics import roc_auc_score

from claims_data import load_claims, split_claims

MIN_CLAIMS = 30   # provider types with fewer training claims use the overall rate


def fit_baseline(train):
    """Learn the error rate of each provider type from the training claims."""
    overall_rate = train["has_error"].mean()
    by_type = train.groupby("provider_type")["has_error"].agg(["mean", "size"])
    rates = by_type.loc[by_type["size"] >= MIN_CLAIMS, "mean"]
    return rates, overall_rate


def predict_baseline(claims, rates, overall_rate):
    """Give each claim the error rate of its provider type."""
    return claims["provider_type"].map(rates).fillna(overall_rate)


if __name__ == "__main__":
    claims = load_claims()
    train, test = split_claims(claims)
    print("Training claims:", len(train), "| Test claims:", len(test))
    print(f"Error rate - train: {train['has_error'].mean():.1%}, test: {test['has_error'].mean():.1%}")
    print()

    rates, overall_rate = fit_baseline(train)
    print("Provider types with their own rate:", len(rates))
    print()
    print("--- Highest-risk provider types ---")
    print(rates.sort_values(ascending=False).head(5).round(3))
    print()

    risk = predict_baseline(test, rates, overall_rate)
    auc = roc_auc_score(test["has_error"], risk)
    print(f"Baseline AUC on the test set: {auc:.3f}")