---
title: CleanClaim
emoji: 🩺
colorFrom: blue
colorTo: green
sdk: gradio
sdk_version: 6.33.0
python_version: "3.11"
app_file: app.py
pinned: false
license: mit
short_description: Checks ICD-10-CM codes before a claim is submitted
---

# CleanClaim demo

Checks a claim's ICD-10-CM codes before it is submitted:

- **Code support:** a fine-tuned BiomedBERT model ([Vigaa2023/cleanclaim-code-support](https://huggingface.co/Vigaa2023/cleanclaim-code-support)) checks whether the documentation supports each code
- **Coding rules:** official ICD-10-CM Excludes1 rules, patient age/sex fit and specificity checks
- **Doctor queries:** non-leading, multiple-choice questions for documentation gaps
- **Risk score:** a logistic regression trained on real Medicare CERT review outcomes, with explanations

Code and full documentation: [github.com/vigaa2023/cleanclaim](https://github.com/vigaa2023/cleanclaim)

⚠️ Learning project, not a medical device. Do not use for real clinical or billing decisions, and do not enter real patient information.