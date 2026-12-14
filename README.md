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
- ✅ Phase 2: fine-tuned open-source code support model, [published on Hugging Face](https://huggingface.co/Vigaa2023/cleanclaim-code-support)
- ⏭️ Next: Phase 3, billing rule checks and documentation gap finder

## Model
**[CleanClaim Code Support Checker](https://huggingface.co/Vigaa2023/cleanclaim-code-support)**: BiomedBERT fine-tuned to answer *"Does this documentation support this ICD-10-CM code?"*

Results on the leak-free test set:

| Model | Precision | Recall | F1 |
|---|---|---|---|
| Rule-based baseline | 73.3 | 73.3 | 73.3 |
| **CleanClaim v3 (BiomedBERT fine-tuned)** | **77.8** | **70.0** | **73.7** |

See the [model card](MODEL_CARD.md) for training details, the full version history and limitations.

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
- **ICD-10-CM 2027 Index:** [CMS](https://www.cms.gov/medicare/coding-billing/icd-10-codes) (public domain), used to build training data
- **Clinical notes:** [MTSamples medical transcriptions](https://www.kaggle.com/datasets/tboyle10/medicaltranscriptions) (Kaggle, CC0), originally from mtsamples.com. The raw notes are not included in this repository.

No real patient data is used.

## How to run
```
conda create -n cleanclaim python=3.11 -y
conda activate cleanclaim
pip install -r requirements.txt
python src/load_icd10.py
python src/summarize_test_set.py
python src/baseline.py
python src/evaluate.py
python src/make_training_data.py
```
Download the datasets above into `data/raw/` first.

Model training runs in `notebooks/cleanclaim_train.ipynb` on Google Colab (free T4 GPU).

## Tech stack
Python · pandas · regular expressions · PyTorch · Hugging Face Transformers · BiomedBERT · Google Colab · Git · (coming: Gradio)

## Disclaimer
This is a learning project. It is not a medical device and must not be used for real clinical or billing decisions.