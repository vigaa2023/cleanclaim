---
license: mit
language:
- en
base_model: microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext
pipeline_tag: text-classification
tags:
- medical-coding
- icd-10-cm
- clinical-nlp
- healthcare
- revenue-cycle
---

# CleanClaim Code Support Checker (v3)

A small open-source model that answers one question:

> **Does this clinical documentation support this ICD-10-CM code?** (yes / no)

It is part of [CleanClaim](https://github.com/vigaa2023/cleanclaim), a learning project that checks clinical documentation and codes before a healthcare claim is submitted.

**Example**

| Documentation | Code | Supported? |
|---|---|---|
| Allergic rhinitis | J30.9 Allergic rhinitis, unspecified | yes |
| Allergic rhinitis | J30.1 Allergic rhinitis due to pollen | no (the note does not say "pollen") |

## Model details

- **Base model:** [BiomedBERT](https://huggingface.co/microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext) (MIT licence), pretrained on PubMed abstracts and PubMed Central full-text articles
- **Task:** binary text-pair classification (documentation, code description) -> supported / not supported
- **Labels:** `0` = not supported, `1` = supported
- **Size:** about 110 million parameters
- **Licence:** MIT
- **Author:** Vigaa (BSc Computer Science student, University of West London)

## Intended use

- Learning and research on AI-assisted medical coding and clinical documentation integrity (CDI)
- A first-pass helper that flags codes for a **human coder to review**

## Not intended for

- Making real coding, billing or clinical decisions without review by a qualified professional
- Use as a medical device
- Reading whole clinical notes: the model only sees a **short diagnosis phrase** and **one code description**

## Training data

All training data was generated automatically from free, public-domain sources. **No patient data** was used.

- **ICD-10-CM FY2027 code descriptions** (CMS)
- **ICD-10-CM FY2027 Index** (CMS), the A-Z list coders use to look up codes

150,881 training pairs (50,284 yes / 100,597 no), built in four ways:

| Type | Example documentation | Correct code (yes) | Wrong code (no) |
|---|---|---|---|
| A. Exact description | Allergic rhinitis due to pollen | J30.1 | J30.5 (due to food) |
| B. Unspecified default | Allergic rhinitis | J30.9 (unspecified) | J30.1 (due to pollen) |
| C. Index term | Syncope | R55 (Syncope and collapse) | - |
| D. Hard negatives | Laryngitis | J04.0 | J37.0 (Chronic laryngitis) |

The tables above show one example per type. The model was trained on **26,181 different ICD-10-CM codes** (99.8% of all diagnosis codes) across all 20 diagnosis chapters, with **50,270 different documentation phrases**.

Injury and external-cause codes (chapters S, T, V, W, X, Y; 48,648 codes, about 65% of ICD-10-CM) were excluded, because their many encounter and laterality variants would have dominated the data. The model has **not** been trained on them.

**Leakage control:** any training example whose documentation matched a diagnosis in the test set was removed (97 rows), so the test measures performance on terms the model has never seen.

## Training procedure

- 1 epoch, batch size 32, learning rate 2e-5 (AdamW), max length 64 tokens
- Trained on a single NVIDIA T4 GPU (Google Colab), about 19 minutes

## Evaluation

**Test set:** 159 note-code pairs from 40 diagnoses in [MTSamples](https://www.kaggle.com/datasets/tboyle10/medicaltranscriptions) clinical notes (30 supported, 129 not supported; 8 "unsure" pairs excluded).

| Model | Precision | Recall | F1 |
|---|---|---|---|
| Always "no" | 0.0 | 0.0 | 0.0 |
| Rule-based baseline | 73.3 | 73.3 | 73.3 |
| v1: exact descriptions only | 94.1 | 53.3 | 68.1 |
| v2: + Index terms (some test leakage) | 61.0 | 83.3 | 70.4 |
| **v3: + hard negatives, no leakage (this model)** | **77.8** | **70.0** | **73.7** |

**How to read this:** v3 matches the rule-based baseline overall, with higher precision. The test set is small (30 positive pairs), so a single example moves F1 by about 3 points; a larger test set is needed to show a clear difference.

**What we learned along the way**

- v1 learned a shortcut ("yes only if the words are identical") because every training positive was copied word for word.
- v2 fixed recall with Index terms, but became too eager and its score was inflated by overlap with the test set.
- v3 added hard negatives and removed the overlap, giving an honest, balanced result.

## Limitations

- **Small test set:** 159 pairs from 40 diagnoses. Results are indicative, not conclusive.
- **Test labels were created with AI assistance** and have not yet been reviewed by a certified medical coder.
- **Only sees a short phrase.** Some decisions need the whole note (for example, gallstones found during surgery change the correct cholecystitis code). The model cannot see that context.
- **Synthetic training data:** training text comes from ICD-10-CM wording, not real doctors' writing, so unusual phrasing, abbreviations and spelling mistakes may confuse it.
- **"Unspecified" defaults:** it still sometimes rejects correct "unspecified" codes when the code adds default words such as "Acute" or "Pure".
- **US ICD-10-CM diagnosis codes only.** No injury codes, and not tested on other code systems (such as ICD-10-AM or CPT procedure codes).

## How to use

```python
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

model_id = "YOUR_HF_USERNAME/cleanclaim-code-support"
tokenizer = AutoTokenizer.from_pretrained(model_id)
model = AutoModelForSequenceClassification.from_pretrained(model_id)

documentation = "Allergic rhinitis"
code_description = "Allergic rhinitis, unspecified"

inputs = tokenizer(documentation, code_description, return_tensors="pt")
with torch.no_grad():
    probability = model(**inputs).logits.softmax(dim=-1)[0, 1].item()

print("supported" if probability > 0.5 else "not supported", round(probability, 3))
```

## Citation and sources

- ICD-10-CM code descriptions and Index: Centers for Medicare & Medicaid Services (CMS), public domain
- Test notes: MTSamples medical transcriptions (Kaggle, CC0), originally from mtsamples.com
- Base model: Microsoft BiomedBERT (MIT)
