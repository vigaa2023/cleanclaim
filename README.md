# CleanClaim

CleanClaim is an open-source tool that reviews a clinical note and its medical codes before a healthcare claim is submitted, catching mistakes that commonly lead to claim denials.

## The problem
Many healthcare insurance claims are denied because of preventable mistakes: documentation that is missing or too vague, codes that the clinical note does not actually support, and coding rule errors. Every denial creates extra work for billing and coding teams and delays payment for hospitals and clinics. With a shortage of trained medical coders, many of these mistakes are not caught before the claim goes out.

## The solution
CleanClaim checks a clinical note and its codes before the claim is submitted:
- **Code support checker:** checks whether each code is supported by the clinical documentation (a fine-tuned open-source model)
- **Coding rule checks:** checks codes against official ICD-10-CM rules (Excludes1 conflicts, age/sex fit, redundant or unspecified codes)
- **Documentation gap finder:** flags unspecified diagnoses and drafts a neutral (non-leading) question for the doctor
- **Denial risk score:** predicts how likely the claim is to be denied and explains the main reasons (coming in Phase 4)

## Status
- ✅ Phase 0: project setup
- ✅ Phase 1: data pipeline and labelled test set
- ✅ Phase 2: fine-tuned open-source code support model, [published on Hugging Face](https://huggingface.co/Vigaa2023/cleanclaim-code-support)
- ✅ Phase 3: coding rule checks, doctor query generator and automated tests
- ⏭️ Next: Phase 4, denial risk score

## Model
**[CleanClaim Code Support Checker](https://huggingface.co/Vigaa2023/cleanclaim-code-support)**: BiomedBERT fine-tuned to answer *"Does this documentation support this ICD-10-CM code?"*

Results on the leak-free test set:

| Model | Precision | Recall | F1 |
|---|---|---|---|
| Rule-based baseline | 73.3 | 73.3 | 73.3 |
| **CleanClaim v3 (BiomedBERT fine-tuned)** | **77.8** | **70.0** | **73.7** |

See the [model card](MODEL_CARD.md) for training details, the full version history and limitations.

## Coding rule checks
`check_claim()` runs every rule check on a claim and returns one list of issues, each marked **ERROR** (definitely wrong), **WARNING** (unusual, a human should check) or **INFO** (a documentation improvement opportunity).

| Check | What it catches | Example |
|---|---|---|
| **Excludes1** | Two codes that must never be coded together (5,807 official rules) | K81.0 Acute cholecystitis + K80.00 gallstones with cholecystitis |
| **Patient fit** | Codes that do not fit the patient's age or sex (simplified rules) | A newborn code for an 82-year-old; a pregnancy code for a man |
| **Specificity** | An unspecified code next to a specific one, or an unspecified code where more detail could be documented | J02.0 + J02.9 on the same claim |

Example output for an 82-year-old man:

```
ERROR    K81.0    Conflicts with K80.00: K81 Excludes1: cholecystitis with cholelithiasis (K80.-)
WARNING  P74.1    Newborn (perinatal) code, but the patient is 82 years old
INFO     E78.5    'Hyperlipidemia, unspecified' - 2 more specific codes exist. Could the documentation be more specific?
```

### Doctor queries
For each documentation gap, CleanClaim drafts a **non-leading, multiple-choice query** for the doctor, always including "Other" and "Clinically unable to determine", and checks queries for leading or improper phrases (such as "please confirm" or any mention of reimbursement).

## What's built so far
| File | What it does |
|---|---|
| `src/load_icd10.py` | Loads the 74,879 official ICD-10-CM codes (FY2027) |
| `src/load_notes.py` | Loads and cleans the MTSamples clinical notes |
| `src/sections.py` | Splits a note into sections and finds the diagnosis |
| `src/match_codes.py` | Finds ICD-10 codes that match a diagnosis |
| `src/make_candidates.py` | Generates note + code pairs for labelling |
| `src/show_note.py` | Helper tool to read any note while labelling |
| `src/summarize_test_set.py` | Summarises the labelled test set |
| `src/baseline.py` | Rule-based baseline checker (the score to beat) |
| `src/evaluate.py` | Measures precision, recall and F1 |
| `src/load_index.py` | Loads 26,785 terms from the ICD-10-CM Index |
| `src/make_training_data.py` | Builds 150,881 training pairs (with hard negatives and leakage control) |
| `src/load_tabular.py` | Loads 5,807 Excludes1 rules from the ICD-10-CM Tabular List |
| `src/rules.py` | Excludes1, patient-fit and specificity checks |
| `src/queries.py` | Non-leading doctor query generator and leading-phrase check |
| `src/check_claim.py` | Runs all rule checks on one claim |
| `tests/test_rules.py` | 9 automated tests (pytest) |
| `notebooks/cleanclaim_train.ipynb` | Fine-tunes BiomedBERT on Google Colab (T4 GPU) |
| `MODEL_CARD.md` | Model card: data, training, results and limitations |

## Test set
`data/test_set/labels.csv` contains **167 note-code pairs** across **40 diagnoses**, each labelled `yes`, `no` or `unsure` with a written reason.

| Label | Count |
|---|---|
| no | 129 |
| yes | 30 |
| unsure | 8 |

Labels follow one rule: *does the documentation support this exact code?* Codes that add detail not written in the note (a cause, a body side, "with hematuria", "newborn") are labelled `no`.

**Note:** the labels were created with AI assistance and have not yet been reviewed by a certified medical coder.

## Data sources
- **ICD-10-CM 2027 code descriptions:** [CMS](https://www.cms.gov/medicare/coding-billing/icd-10-codes) (public domain)
- **ICD-10-CM 2027 Index and Tabular List:** [CMS](https://www.cms.gov/medicare/coding-billing/icd-10-codes) (public domain), used for training data and coding rules
- **Clinical notes:** [MTSamples medical transcriptions](https://www.kaggle.com/datasets/tboyle10/medicaltranscriptions) (Kaggle, CC0), originally from mtsamples.com. The raw notes are not included in this repository.

No real patient data is used. CleanClaim uses ICD-10-CM diagnosis codes only; CPT procedure codes are licensed by the AMA and are not included.

## How to run
```
conda create -n cleanclaim python=3.11 -y
conda activate cleanclaim
pip install -r requirements.txt
python src/summarize_test_set.py
python src/evaluate.py
python src/check_claim.py
python src/queries.py
python -m pytest
```
Download the datasets above into `data/raw/` first.

Model training runs in `notebooks/cleanclaim_train.ipynb` on Google Colab (free T4 GPU).

## Known limitations
- Excludes1 notes that give a code range (for example "J30.1-J30.9") are read as the two end codes only.
- Patient-fit rules are simplified versions of Medicare's age and sex edits.
- The code support model only sees a short diagnosis phrase, not the whole note.

## Tech stack
Python · pandas · regular expressions · XML parsing · PyTorch · Hugging Face Transformers · BiomedBERT · Google Colab · pytest · Git · (coming: Gradio)

## Disclaimer
This is a learning project. It is not a medical device and must not be used for real clinical or billing decisions.