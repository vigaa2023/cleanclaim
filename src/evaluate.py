# evaluate.py
# Measures how good a set of yes/no predictions is.

import pandas as pd

from baseline import baseline_predict

LABELS_FILE = "data/test_set/labels.csv"


def evaluate(truth, prediction):
    """Compare predictions with the true labels. Both are columns of 'yes'/'no'."""
    tp = ((truth == "yes") & (prediction == "yes")).sum()
    fp = ((truth == "no") & (prediction == "yes")).sum()
    fn = ((truth == "yes") & (prediction == "no")).sum()
    tn = ((truth == "no") & (prediction == "no")).sum()

    accuracy = (tp + tn) / len(truth)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

    return {
        "TP": tp, "FP": fp, "FN": fn, "TN": tn,
        "accuracy": round(accuracy * 100, 1),
        "precision": round(precision * 100, 1),
        "recall": round(recall * 100, 1),
        "F1": round(f1 * 100, 1),
    }


if __name__ == "__main__":
    labels = pd.read_csv(LABELS_FILE)
    labels = labels[labels["supported"] != "unsure"]
    truth = labels["supported"]

    # Model 1: the lazy model that always says "no"
    always_no = pd.Series("no", index=labels.index)

    # Model 2: our rule-based baseline
    baseline = labels.apply(
        lambda row: baseline_predict(row["diagnosis_item"], row["code_description"]),
        axis=1,
    )

    results = pd.DataFrame({
        "always no": evaluate(truth, always_no),
        "baseline": evaluate(truth, baseline),
    })
    print(results)