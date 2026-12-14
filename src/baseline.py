# baseline.py
# A simple rule-based checker: our first "model" to beat.

import pandas as pd

LABELS_FILE = "data/test_set/labels.csv"


def baseline_predict(diagnosis_item, code_description):
    """Guess 'yes' or 'no' using one simple rule."""
    diagnosis = diagnosis_item.lower()
    description = code_description.lower()

    # Rule: the code is supported if it adds nothing extra:
    # either it says "unspecified", or it is exactly the diagnosis
    if "unspecified" in description or description == diagnosis:
        return "yes"
    return "no"


if __name__ == "__main__":
    labels = pd.read_csv(LABELS_FILE)

    # Leave out the 'unsure' rows - there is no right answer to compare with
    labels = labels[labels["supported"] != "unsure"]

    # Run the rule on every row
    labels["prediction"] = labels.apply(
        lambda row: baseline_predict(row["diagnosis_item"], row["code_description"]),
        axis=1,
    )

    # How many did it get right?
    correct = (labels["prediction"] == labels["supported"]).sum()
    print("Pairs checked:", len(labels))
    print("Correct:", correct)
    print("Accuracy:", round(correct / len(labels) * 100, 1), "%")
    print()

    # Show the mistakes
    mistakes = labels[labels["prediction"] != labels["supported"]]
    print("Mistakes:", len(mistakes))
    print(mistakes[["note_id", "code", "code_description", "supported", "prediction"]].to_string(index=False))