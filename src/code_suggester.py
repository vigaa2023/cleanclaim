# code_suggester.py
# Suggests ICD-10-CM codes for diagnoses that have no code yet.
# Step 1 (search): find candidate codes whose descriptions share the diagnosis's words.
# Step 2 (rank):   the fine-tuned model scores each candidate; the best one wins.

import math
import re

import torch

from support_checker import THRESHOLD, split_items

# Common clinical abbreviations, written out so the word search can find them
ABBREVIATIONS = {
    "htn": "essential hypertension", "dm2": "type 2 diabetes mellitus", "t2dm": "type 2 diabetes mellitus",
    "dm": "diabetes mellitus", "hld": "hyperlipidemia", "cad": "coronary artery disease",
    "chf": "heart failure", "copd": "chronic obstructive pulmonary disease",
    "uti": "urinary tract infection", "gerd": "gastro-esophageal reflux disease",
    "ckd": "chronic kidney disease", "afib": "atrial fibrillation", "bph": "benign prostatic hyperplasia",
}

# Words that do not help to find a code
STOPWORDS = {"the", "and", "with", "without", "of", "in", "on", "to", "for", "a", "an", "or",
             "due", "plan", "continue", "start", "patient", "by", "at", "as", "is", "was", "has"}

MAX_CANDIDATES = 30


def expand_abbreviations(text):
    """'HTN' -> 'essential hypertension' (whole words only)."""
    return re.sub(r"\b[A-Za-z0-9]+\b",
                  lambda m: ABBREVIATIONS.get(m.group(0).lower(), m.group(0)), text)


def candidate_codes(item, codes):
    """Codes whose descriptions share the most (and the rarest) words with the item."""
    words = [w for w in re.findall(r"[a-z0-9]+", expand_abbreviations(item).lower())
             if (len(w) > 2 or w.isdigit()) and w not in STOPWORDS]
    descriptions = codes["description"].str.lower()

    score = 0
    rarest_word, rarest_value = None, 0
    for word in set(words):
        has_word = descriptions.str.contains(r"\b" + re.escape(word), regex=True)
        if has_word.sum() == 0:
            continue
        rarity = math.log(len(codes) / (1 + has_word.sum()))   # rare words count more
        score = score + has_word * rarity
        if rarity > rarest_value:
            rarest_word, rarest_value = has_word, rarity

    if rarest_word is None:             # none of the words were found
        return codes.iloc[0:0]

    # Keep codes that contain the item's rarest (most telling) word and score close to the best
    ranked = codes.assign(score=score, length=descriptions.str.len())[rarest_word]
    ranked = ranked[ranked["score"] >= 0.6 * ranked["score"].max()]
    return ranked.sort_values(["score", "length"], ascending=[False, True]).head(MAX_CANDIDATES)


def batch_probabilities(item, descriptions, tokenizer, model):
    """Support probability of every description for one item, in one model call."""
    inputs = tokenizer([item] * len(descriptions), list(descriptions),
                       padding=True, truncation=True, max_length=64, return_tensors="pt")
    with torch.no_grad():
        logits = model(**inputs).logits
    return torch.softmax(logits, dim=1)[:, 1].tolist()


def suggest_codes(documentation, codes, tokenizer, model):
    """One suggested code per diagnosis item (only when the model is confident)."""
    suggestions = []
    for item in split_items(documentation):
        if item.lower().startswith("plan"):
            continue
        candidates = candidate_codes(item, codes)
        if candidates.empty:
            continue

        probabilities = batch_probabilities(item, candidates["description"], tokenizer, model)
        best = max(range(len(probabilities)), key=lambda i: probabilities[i])
        code = candidates["code_dotted"].iloc[best]
        if probabilities[best] >= THRESHOLD and code not in [s["code"] for s in suggestions]:
            suggestions.append({"item": item, "code": code,
                                "description": candidates["description"].iloc[best],
                                "probability": probabilities[best]})
    return suggestions


if __name__ == "__main__":
    from app_data import load_app_data
    from support_checker import load_support_model

    codes = load_app_data()["codes"]
    tokenizer, model = load_support_model()

    documentation = """1. Lobar pneumonia, right lower lobe
Plan: continue ceftriaxone and azithromycin.
2. Type 2 diabetes mellitus with hyperglycemia
3. HTN
4. Hyperlipidemia"""

    for s in suggest_codes(documentation, codes, tokenizer, model):
        print(f"{s['item']:45} -> {s['code']:8} {s['probability']:.2f}  {s['description']}")