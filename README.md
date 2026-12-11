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

All modules are planned to use free, open-source models and public data only. No real patient data is used.

## Status
🚧 Phase 0 complete: project setup
⏭️ Next: Phase 1, data collection and test set

## Tech stack
Python · pandas · Hugging Face Transformers · Google Colab · Gradio

## Disclaimer
This is a learning project. It is not a medical device and must not be used for real clinical or billing decisions.