# CleanClaim

CleanClaim is an open-source tool that reviews a clinical note and its medical codes before a healthcare claim is submitted, catching mistakes that commonly lead to claim denials.

**🔗 Live demo: [cleanclaim.streamlit.app](https://cleanclaim.streamlit.app)** · **🤗 Model: [Vigaa2023/cleanclaim-code-support](https://huggingface.co/Vigaa2023/cleanclaim-code-support)**

![CleanClaim demo](docs/demo.png)

*The demo may take about a minute to wake up if nobody has used it recently.*

## The problem
Many healthcare insurance claims are denied because of preventable mistakes: documentation that is missing or too vague, codes that the clinical note does not actually support, and coding rule errors. Every denial creates extra work for billing and coding teams and delays payment for hospitals and clinics. With a shortage of trained medical coders, many of these mistakes are not caught before the claim goes out.

## The solution
CleanClaim checks a clinical note and its codes before the claim is submitted:
- **Code support checker:** checks whether each code is supported by the clinical documentation (a fine-tuned open-source model), and shows the sentence that supports it
- **Coding rule checks:** checks codes against official ICD-10-CM rules (Excludes1 conflicts, age/sex fit, redundant or unspecified codes)
- **Documentation gap finder:** flags unspecified diagnoses and drafts a neutral (non-leading) question for the doctor
- **Claim risk score:** estimates how likely a claim is to fail payment review, learned from real Medicare review outcomes, and explains the main reasons
- **Whole-note upload:** reads a PDF or text note (or just a list of diagnoses), finds the diagnosis section, the patient's age and sex, and any codes written in it
- **Code suggestions:** suggests ICD-10-CM codes for each diagnosis (search, then ranking by the fine-tuned model) and shows where the claim's codes differ

## Status
- ✅ Phase 0: project setup
- ✅ Phase 1: data pipeline and labelled test set
- ✅ Phase 2: fine-tuned open-source code support model, [published on Hugging Face](https://huggingface.co/Vigaa2023/cleanclaim-code-support)
- ✅ Phase 3: coding rule checks, doctor query generator and automated tests
- ✅ Phase 4: claim risk score trained on real Medicare review data, with explanations
- ✅ Phase 5: one pipeline for all checks, whole-note upload, code suggestions and a [live web demo](https://cleanclaim.streamlit.app)

## How it works
```
Clinical note (PDF, TXT, pasted note or a list of diagnoses)
        │
        ├─ note_reader.py      find the diagnosis section, the patient's age and sex,
        │                      and any codes written in the note
        ├─ code_suggester.py   suggest a code for each diagnosis: word search over 74,879
        │                      code descriptions → the fine-tuned model ranks the candidates
        │
        ├─ support_checker.py  split into diagnosis items → BiomedBERT checks each code
        │                      against each item → best match = evidence
        ├─ check_claim.py      Excludes1, patient age/sex fit, specificity rules
        ├─ risk_score.py       CERT risk model + the problems above → LOW / MEDIUM / HIGH
        └─ queries.py          non-leading questions for documented, unspecified conditions
                 │
                 ▼
        pipeline.py → one report: risk level, code support table, reasons, doctor questions
```

## Model
**[CleanClaim Code Support Checker](https://huggingface.co/Vigaa2023/cleanclaim-code-support)**: BiomedBERT fine-tuned to answer *"Does this documentation support this ICD-10-CM code?"*

Results on the leak-free test set:

| Model | Precision | Recall | F1 |
|---|---|---|---|
| Rule-based baseline | 73.3 | 73.3 | 73.3 |
| **CleanClaim v3 (BiomedBERT fine-tuned)** | **77.8** | **70.0** | **73.7** |

The published model gives exactly the same results on a laptop CPU as it did on the Colab GPU (TP 21, FP 6, FN 9, TN 123).

See the [model card](MODEL_CARD.md) for training details, the full version history and limitations.

### Finding from deployment: distribution shift
The model was trained on **one diagnosis phrase at a time**. Given a note with two diagnoses ("Acute cholecystitis. Hyperlipidemia."), its scores dropped (K81.0 from 1.00 to 0.64, E78.5 to 0.11), because it had never seen mixed input. The fix was to change the input, not the model: CleanClaim now splits the documentation into diagnosis items, checks each code against each item and keeps the best match as evidence. Both codes went back to 1.00, and the test-set F1 stayed at 73.7.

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
For each documentation gap, CleanClaim drafts a **non-leading, multiple-choice query** for the doctor, always including "Other" and "Clinically unable to determine", and checks queries for leading or improper phrases (such as "please confirm" or any mention of reimbursement). Queries are only written for conditions the documentation **supports**: CleanClaim never asks a doctor to specify a condition they did not document.

## Claim risk score
Real insurer denial data is private, so CleanClaim learns from the closest public source: Medicare's **CERT** (Comprehensive Error Rate Testing) program, where expert reviewers check a sample of real claims and record whether each one was paid correctly, and why not.

**Data (2025 report):** 163,940 claim lines grouped into **37,581 claims**. **6,827 claims (18.2%)** had at least one error. Errors that were overturned on appeal count as correct.

| Main error type | Claims |
|---|---|
| Insufficient Documentation | 2,838 |
| Incorrect Coding | 1,686 |
| Other | 930 |
| Medical Necessity | 879 |
| No Documentation | 494 |

Documentation problems are the biggest cause of errors, which is the problem CleanClaim focuses on.

**Features** (all known before a claim is sent): Medicare part, provider type, bill type, procedure code group, number of lines, number of different codes, inpatient (DRG) or not. The review decision and error type are never used as features (no data leakage).

**Results** on a held-out 20% test set (7,517 claims):

| Model | AUC (higher is better) | Brier score (lower is better) |
|---|---|---|
| Baseline: error rate of the provider type | 0.626 | 0.144 |
| **Logistic regression (used)** | **0.643** | **0.142** |
| Gradient boosting | 0.662 | 0.140 |

Gradient boosting scores slightly higher, but CleanClaim uses **logistic regression** because every prediction can be explained exactly: each feature's effect is *weight × (claim value − typical claim value)*, the same result SHAP gives for a linear model.

The risk numbers are well calibrated: claims the model puts under 15% had errors 10% of the time, 15–30% had 20%, and 30% or more had 36%.

### How `risk_score()` combines everything
1. The CERT model gives a **base risk** for this type of claim: under 15% = LOW, 15–30% = MEDIUM, 30% or more = HIGH.
2. CleanClaim's own checks look at **this** claim: invalid codes, rule checks and codes the documentation does not support.
3. Any ERROR makes the level **HIGH**. A WARNING or INFO raises LOW to **MEDIUM**.
4. The reasons list shows the claim's own problems first, then the CERT reasons.

Step 3 is a **designed rule, not learned from data**: CERT has no diagnosis codes, so it cannot measure how much each coding problem adds to the risk.

## Code suggestions
For each diagnosis, CleanClaim:
1. **Searches** the 74,879 official code descriptions for the diagnosis's words. Rare words count more (IDF weighting), and a candidate must contain the diagnosis's most telling word, so "Lobar pneumonia, right lower lobe" cannot drift into a lung cancer code just because it shares "right lower lobe". Common abbreviations (HTN, DM2, HLD, COPD, CHF, UTI, GERD, CKD, AFib, BPH) are expanded first.
2. **Ranks** up to 30 candidates with the fine-tuned model in one batch, and suggests the best one only if the model is at least 50% sure.

| Diagnosis | Suggested | Probability |
|---|---|---|
| Type 2 diabetes mellitus with hyperglycemia | E11.65 | 1.00 |
| HTN | I10 | 0.86 |
| Hyperlipidemia | E78.5 | 1.00 |
| Lobar pneumonia, right lower lobe | *no confident suggestion* | — |

If the note already has codes, they go on the claim and CleanClaim shows its own suggestions next to them, with a **Differences** box for a coder to review.

## Web demo
**[cleanclaim.streamlit.app](https://cleanclaim.streamlit.app)** (Streamlit Community Cloud, free). Type the diagnoses and codes, or upload a note and let CleanClaim fill in the form, then get one report with the risk level, a code support table with evidence, the reasons and any questions for the doctor.

**Try it yourself:** download the [fictional sample progress note](docs/Sample_Progress_Note_FICTIONAL.pdf) and upload it. It contains one deliberate coding mistake.

![Uploading a note](docs/demo_note.png)

Checks run on the live demo:

| Input | Codes | Result |
|---|---|---|
| Type 2 diabetes mellitus without complications. Essential hypertension. | E11.9, I10 | Both ✅ (1.00), each with its own evidence sentence |
| The same note, with another patient's codes | K81.0, K80.00, E78.5 | All ❌ (0.04, 0.00, 0.07) → HIGH |
| Acute bronchitis | J20.9, J18.9 | J20.9 ✅ (1.00), pneumonia J18.9 ❌ (0.10) → HIGH |
| HTN. DM2. (abbreviations) | I10, E11.9 | Both ✅ (0.86, 0.96): understood, with lower confidence than full words |
| A whole note with "ASSESSMENT AND PLAN: 1. Acute bronchitis (J20.9) 2. Essential hypertension - I10" | found automatically | Section and both codes found; codes removed from the text before the model reads it |
| A list of diagnoses only: "Essential hypertension", "Type 2 diabetes mellitus with hyperglycemia", "Acute bronchitis" | none given | Suggested I10, E11.65, J20.9 (all 1.00) and filled in the form |
| The fictional PDF progress note, with E11.9 written for "diabetes with hyperglycemia" | read from the note | Age 71 / F filled in; E11.9 ❌ (0.03); "Differences" flags E11.9 vs the suggested E11.65 |

A Gradio version (`app.py`) runs locally, and `deploy_space.py` with `space/` is ready for Hugging Face Spaces (Gradio Spaces currently need a paid plan).

## What's built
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
| `src/load_cert.py` | Loads and explores the Medicare CERT review data |
| `src/make_claims_table.py` | Turns claim lines into one row per claim, with features and labels |
| `src/claims_data.py` | Loads the claims table and makes the fixed 80/20 train/test split |
| `src/baseline_risk.py` | Baseline risk: the error rate of each provider type |
| `src/train_risk_model.py` | Trains and compares logistic regression and gradient boosting |
| `src/explain_risk.py` | Explains each prediction (SHAP-style feature effects) |
| `src/risk_score.py` | Combines the CERT risk model with CleanClaim's checks into one score with reasons |
| `src/support_checker.py` | Runs the Hugging Face model item by item and keeps the best evidence |
| `src/note_reader.py` | Reads PDF/TXT notes: diagnosis section, valid codes, patient age and sex |
| `src/code_suggester.py` | Suggests a code for each diagnosis (word search, then model ranking) |
| `src/pipeline.py` | `analyze_claim()` runs every check; `format_report()` builds the Markdown report |
| `src/app_data.py` | Exports the small data files the demo needs (`app_data/`) |
| `demo/streamlit_app.py` | The live web demo (Streamlit) |
| `app.py` | Gradio version of the demo (runs locally) |
| `deploy_space.py`, `space/` | Ready-made Hugging Face Space deployment |
| `docs/` | Screenshots and the fictional sample note |
| `tests/test_rules.py` | 9 automated tests for the coding rules |
| `tests/test_risk.py` | 7 automated tests for the risk score (16 tests in total) |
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
- **Medicare FFS CERT data (2025 report):** [CMS data.cms.gov](https://data.cms.gov/provider-compliance/fee-for-service-error-rate-improper-payment/medicare-fee-for-service-comprehensive-error-rate-testing) (U.S. government work), downloaded from the [DataLumos archive](https://www.datalumos.org/datalumos/project/247059/version/V1/view) (ICPSR). The raw data is not included in this repository.
  Citation: Centers for Medicare & Medicaid Services. *Medicare Fee-for-Service Comprehensive Error Rate Testing.* Ann Arbor, MI: ICPSR [distributor], 2026-03-21. https://doi.org/10.3886/E247059V1
- CleanClaim is an independent project and is not affiliated with or endorsed by CMS or Medicare.

No patient-identifiable data is used; the sample note in `docs/` is fictional. CleanClaim checks ICD-10-CM diagnosis codes only. CPT procedure codes are licensed by the AMA: the risk model uses only the *type* of procedure code (CPT or a HCPCS Level II letter), never CPT descriptions.

## How to run
```
conda create -n cleanclaim python=3.11 -y
conda activate cleanclaim
pip install -r requirements.txt

# Phases 1-4
python src/summarize_test_set.py
python src/evaluate.py
python src/check_claim.py
python src/queries.py
python src/make_claims_table.py
python src/baseline_risk.py
python src/train_risk_model.py
python src/explain_risk.py
python src/risk_score.py
python -m pytest

# Phase 5
python src/app_data.py                 # export the demo data
python src/support_checker.py          # run the Hugging Face model locally
python src/note_reader.py              # read a note: section, codes, age and sex
python src/code_suggester.py           # suggest codes for a list of diagnoses
python src/pipeline.py                 # full report in the terminal
streamlit run demo/streamlit_app.py    # web demo (Streamlit)
python app.py                          # web demo (Gradio)
```
Download the datasets above into `data/raw/` first (the CERT file goes in `data/raw/cert/cert_2025.csv`). The demo itself only needs `app_data/`, which is in the repository.

Model training runs in `notebooks/cleanclaim_train.ipynb` on Google Colab (free T4 GPU).

## Known limitations
- Excludes1 notes that give a code range (for example "J30.1-J30.9") are read as the two end codes only.
- Patient-fit rules are simplified versions of Medicare's age and sex edits.
- The code support model reads one diagnosis item at a time. Items are split on numbering, semicolons, full stops and new lines, so unusual note layouts may be split badly.
- Abbreviations (HTN, DM2) are understood, but with lower confidence than full words.
- The support model rejects some correct "unspecified organism" codes: "Lobar pneumonia, right lower lobe" vs J18.1 scores 0.00 (a false negative), so it is also never suggested.
- Suggested codes are scored by the same model that checks support, so they always show as supported. The rule checks are independent, but a coder should review every suggestion.
- The note reader needs a heading such as ASSESSMENT, IMPRESSION or DIAGNOSIS (otherwise it uses the whole text), finds age and sex only in common formats, and cannot read scanned PDFs (images).
- CERT measures whether Medicare paid a claim **correctly**, which is not the same as an insurer **denying** it. It is used as the closest public substitute.
- CERT samples some service types more than others, so the 18.2% error rate describes this sample, not all Medicare claims.
- The risk model only knows the type of claim, so its predictive power is modest (AUC 0.643). The rule that combines it with CleanClaim's checks is designed, not learned.
- The CERT data covers Medicare Fee-for-Service only, not private insurers or Medicare Advantage.

## Future work
- **Missed-code detection:** the suggester already finds a code for each diagnosis; next, flag documented diagnoses that are missing from the claim
- Fix the "unspecified organism" false negatives with more training examples
- Review of the test set by a certified medical coder
- Train the support model on longer, multi-diagnosis documentation
- More complete Medicare age and sex edits

## Tech stack
Python · pandas · regular expressions · XML parsing · scikit-learn (logistic regression, gradient boosting) · PyTorch · Hugging Face Transformers · BiomedBERT · Google Colab · Streamlit · Gradio · pypdf · pytest · Git

## Disclaimer
This is a learning project. It is not a medical device and must not be used for real clinical or billing decisions.