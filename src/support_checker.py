# support_checker.py
# Uses the fine-tuned CleanClaim model from Hugging Face to check
# whether the documentation supports each code on a claim.

import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from evaluate import evaluate
from load_icd10 import load_icd10_codes

MODEL_NAME = "Vigaa2023/cleanclaim-code-support"
THRESHOLD = 0.5   # probability of 0.5 or more = supported


def load_support_model(name=MODEL_NAME):
    """Download (the first time) and load the model and its tokenizer."""
    tokenizer = AutoTokenizer.from_pretrained(name)
    model = AutoModelForSequenceClassification.from_pretrained(name)
    model.eval()
    return tokenizer, model


def find_description(code, codes):
    """Look up a code's official description. 'E78.5' and 'E785' both work."""
    plain = code.replace(".", "").strip().upper()
    match = codes.loc[codes["code"] == plain, "description"]
    if match.empty:
        return None
    return match.iloc[0]


def support_probability(documentation, description, tokenizer, model):
    """The probability (0 to 1) that the documentation supports this code description."""
    inputs = tokenizer(documentation, description,
                       truncation=True, max_length=64, return_tensors="pt")
    with torch.no_grad():
        logits = model(**inputs).logits
    return torch.softmax(logits, dim=1)[0, 1].item()


def check_support(documentation, claim_codes, codes, tokenizer, model):
    """Check every code on the claim. Returns one result per code."""
    results = []
    for code in claim_codes:
        description = find_description(code, codes)
        if description is None:
            results.append({"code": code, "valid": False, "description": None,
                            "probability": None, "supported": False})
            continue

        probability = support_probability(documentation, description, tokenizer, model)
        results.append({"code": code, "valid": True, "description": description,
                        "probability": probability, "supported": probability >= THRESHOLD})
    return results


if __name__ == "__main__":
    tokenizer, model = load_support_model()
    codes = load_icd10_codes()

    # 1. A quick example
    documentation = "Acute cholecystitis"
    for result in check_support(documentation, ["K81.0", "K80.00", "E78.5", "XYZ"],
                                codes, tokenizer, model):
        if not result["valid"]:
            print(f"{result['code']:8} not a valid ICD-10-CM code")
        else:
            verdict = "supported" if result["supported"] else "NOT supported"
            print(f"{result['code']:8} {result['probability']:.2f}  {verdict:14} {result['description']}")
    print()

    # 2. Check that the model gives the same results on this laptop as on Colab
    labels = pd.read_csv("data/test_set/labels.csv")
    labels = labels[labels["supported"] != "unsure"]

    predictions = []
    for row in labels.itertuples():
        probability = support_probability(row.diagnosis_item, row.code_description,
                                          tokenizer, model)
        predictions.append("yes" if probability >= THRESHOLD else "no")

    print("Test set:", evaluate(labels["supported"], pd.Series(predictions, index=labels.index)))