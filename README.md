# CleanClaim

CleanClaim is an open-source tool that reviews a clinical note and its medical codes before a healthcare claim is submitted, catching mistakes that commonly lead to claim denials.

## The problem
Many healthcare insurance claims are denied because of preventable mistakes: documentation that is missing or too vague, codes that the clinical note does not actually support, and billing rule errors. Every denial creates extra work for billing and coding teams and delays payment for hospitals and clinics. With a shortage of trained medical coders, many of these mistakes are not caught before the claim goes out.

## The solution
CleanClaim checks a clinical note and its codes before the claim is submitted:
- **Code support checker:** checks whether each code is supported by the clinical note and shows the sentence that supports it
- **Documentation gap finder:** flags missing or unclear diagnoses and drafts a neutral (non-leading) question for the doctor
- **Billing rule checks:** checks code combinations against public CMS billing rules (NCCI edits)
- **Denial risk score:** predicts how likely the claim is to be denied and explains the main reasons

## Status
- ✅ Phase 0: project setup
- ✅ Phase 1: data pipeline and labelled test set
- ⏭️ Next: Phase 2, fine-tuning an open-source code support model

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
- **Clinical notes:** [MTSamples medical transcriptions](https://www.kaggle.com/datasets/tboyle10/medicaltranscriptions) (Kaggle, CC0), originally from mtsamples.com. The raw notes are not included in this repository.

No real patient data is used.

## How to run
```
conda create -n cleanclaim python=3.11 -y
conda activate cleanclaim
pip install -r requirements.txt
python src/load_icd10.py
python src/summarize_test_set.py
```
Download the two datasets above into `data/raw/` first.

## Tech stack
Python · pandas · regular expressions · Git · (coming: Hugging Face Transformers · Google Colab · Gradio)

## Disclaimer
This is a learning project. It is not a medical device and must not be used for real clinical or billing decisions.