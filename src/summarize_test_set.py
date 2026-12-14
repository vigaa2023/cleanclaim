# summarize_test_set.py
# Prints a quick summary of the labelled test set.

import pandas as pd

LABELS_FILE = "data/test_set/labels.csv"


def summarize(labels):
    """Print counts and checks for the labelled test set."""
    print("Total pairs:", len(labels))
    print()

    print("Labels:")
    print(labels["supported"].value_counts())
    print()

    # Group the rows by note + diagnosis
    groups = labels.groupby(["note_id", "diagnosis_item"])
    print("Diagnosis groups:", groups.ngroups)

    # Count how many 'yes' codes each group has
    yes_per_group = groups["supported"].apply(lambda s: (s == "yes").sum())
    print("Groups by number of 'yes' codes:")
    print(yes_per_group.value_counts().sort_index())
    print()

    print("Pairs per specialty:")
    print(labels["specialty"].value_counts())
    print()

    print("Unsure pairs:")
    unsure = labels[labels["supported"] == "unsure"]
    print(unsure[["note_id", "code", "reason"]].to_string(index=False))


if __name__ == "__main__":
    labels = pd.read_csv(LABELS_FILE)
    summarize(labels)