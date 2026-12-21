# The 3 documentation problems coding & CDI teams face most (2025–2026)

*Research behind CleanClaim 2.0. Compiled December 2026 from industry surveys. Every number below links to its source.*

CleanClaim 2.0 is designed around the three problems that coding and clinical documentation integrity (CDI) teams report most often. Each section explains the problem, shows the evidence, and says how CleanClaim addresses it.

---

## Problem 1 — Clinical validation denials: the diagnosis is written, but the evidence isn't

**What it is.** A clinician documents a diagnosis (for example sepsis or acute respiratory failure), and the coder codes it correctly. After the claim is paid or during review, the payer removes the diagnosis because the record does not contain enough clinical evidence (vitals, labs, treatment). Because these diagnoses are often CC/MCCs, the DRG drops and the hospital loses money.

**Evidence**
- Clinical validation is the most common type of denial that CDI programs work on: **87.73%** of respondents in 2025, up from 85.54% in 2024. DRG validation came second at **64.11%**, up from 54.66%. ([ACDIS CDI Week Industry Survey 2025](https://acdis.org/sites/acdis/files/cdi-week/Industry-Report-CDI-Week-2025.pdf))
- Most often denied diagnoses ([ACDIS 2025 denials Q&A](https://acdis.org/sites/acdis/files/cdi-week/CDI-Week-2025_Denials.pdf); [Norwood, *Eye on Denials*, 2026](https://www.norwood.com/wp-content/uploads/2026/03/Eye-on-Denials.pdf)):

  | Diagnosis | % of CDI programs naming it in their top-5 denied |
  |---|---|
  | Sepsis | ~85% |
  | Acute respiratory failure | 77.61% (74.02% in 2024) |
  | Encephalopathy | 57.36% (48.77% in 2024) |
  | Malnutrition | ~52% |
  | Acute kidney injury | also in the top 5 |

- **Why sepsis keeps getting denied:** many clinicians still diagnose with Sepsis-2 (infection plus inflammatory response). Many payers judge it by Sepsis-3, which requires documented organ dysfunction, usually scored with SOFA. A correct diagnosis can therefore still fail the payer's test. The OIG is also auditing Medicare sepsis billing. ([Optum Advisory / Advisory Board, May 2026](https://www.advisory.com/content/dam/advisory/en/public/content-resources/2026/clinical-criteria-gaps-ei.pdf.coredownload.pdf))
- Hospitals spent nearly **$18 billion** overturning denials in 2025, according to the AHA, as reported by [HIT Consultant, Oct 2026](https://hitconsultant.net/2026/10/28/clinical-validation-audits-are-putting-hospital-reimbursement-at-risk/).

**How CleanClaim 2.0 helps → Clinical Validation Checker**
- Pulls vitals and labs from the note (respiratory rate, SpO₂, pO₂, lactate, creatinine, platelets, bilirubin, MAP, GCS, albumin, BMI and others).
- For each high-risk diagnosis on the claim, it checks the evidence against published criteria: SOFA organ dysfunction for sepsis, respiratory indicators for acute respiratory failure, KDIGO creatinine change for AKI, and ASPEN/GLIM indicators for malnutrition.
- **Before the claim goes out**, it marks each diagnosis 🟢 *supported*, 🟡 *weak* or 🔴 *denial risk*, lists the missing indicators, and drafts a compliant, non-leading **clinical validation query** to the provider.

---

## Problem 2 — Missing, incomplete or unspecific documentation

**What it is.** The note doesn't state the diagnosis to the level of detail that coding requires: an unspecified code where a specific one exists, a condition treated but never named, or a dietitian's malnutrition assessment the physician never confirmed. The result is denials, a missed CC/MCC (a lower DRG), and missed HCCs (a lower risk score).

**Evidence**
- In a survey of 210 revenue cycle leaders (Jan–Feb 2026), **missing or incomplete documentation** was the most preventable cause of denials, named by **53%**. **Coding errors** came second at **45%**. ([Experian Health, 2026](https://www.experian.com/blogs/healthcare/data-accuracy-in-healthcare-why-it-matters-for-claims/))
- In the 2025 State of Claims survey, missing or inaccurate claim data was the top denial trigger at **50%**, up from 46%. ([Becker's on Experian State of Claims 2025](https://www.beckershospitalreview.com/finance/whats-to-blame-for-claim-denials/))
- **CMS-HCC V28** has applied in full since 2026. It removed more than 2,000 codes from the model and raised the bar for specificity. Most unspecified codes do not risk-adjust. ([Becker's, 2026](https://www.beckershospitalreview.com/strategy/retrospective-risk-adjustment-is-running-out-of-road/); [AAFP FPM](https://www.aafp.org/fpm/2021/1100/p6.html))
- For malnutrition, the provider must state the diagnosis explicitly, because a dietitian's assessment alone doesn't support it. ([Optum Advisory, 2026](https://www.advisory.com/content/dam/advisory/en/public/content-resources/2026/clinical-criteria-gaps-ei.pdf.coredownload.pdf))

**How CleanClaim 2.0 helps → Missed-Diagnosis & Specificity Engine**
- Reads the **whole note**, not just the assessment, and handles negation ("no fever", "denies chest pain", "rule out PE").
- **Missed codes:** finds diagnoses documented in the note but missing from the claim.
- **Query opportunities:** finds clinical indicators with no diagnosis documented (for example sodium 126 with no "hyponatremia", or creatinine doubled with no "AKI") and drafts a non-leading query.
- **Specificity:** flags unspecified codes when the note supports a more specific one (E11.9 → E11.65 already works in v1).
- **Money impact:** labels every finding as CC, MCC or HCC (V28), so the team can see what each one is worth.

---

## Problem 3 — Errors are found too late, by too few people

**What it is.** Most documentation and coding errors are still found **after** the claim goes out, through denials, audits and appeals, by teams that are already short-staffed. Work is spread evenly instead of going to the claims where the most money is at risk.

**Evidence**
- About half of CDI and revenue cycle professionals say they spend too much time fixing documentation errors after the fact. More than 90% want to fix documentation at or before the point of care. ([HFMA & Regard survey, Nov 2025](https://hfma.org/revenue-cycle/survey-of-revenue-cycle-executives-points-to-the-need-to-move-from-reactive-to-proactive-clinical-documentation); note that the survey was sponsored by a CDI vendor)
- **40%** of providers report denial rates of 10% or more, still 9 percentage points above 2022. ([Experian State of Claims 2026](https://www.experian.com/blogs/healthcare/state-of-claims-2026/))
- Providers report understaffing, and while **67%** think AI could help with claims, only **14%** used it in 2025. ([AJMC on Experian 2025](https://www.ajmc.com/view/ai-seen-as-key-to-reducing-health-care-claim-denials-survey-finds); [HMP on Experian 2025](https://www.hmpgloballearningnetwork.com/site/ihe/news/claim-denials-increasing-providers-struggle-staffing-and-data-issues-survey-finds))

**How CleanClaim 2.0 helps → Pre-bill CDI Worklist**
- Checks a **batch** of claims before billing, not after denial.
- Ranks the worklist by **dollars at risk** (denial risk × claim value + missed CC/MCC/HCC opportunity), so reviewers start with the claims that matter most.
- Maps each problem to the **denial reason code (CARC)** it would probably trigger.
- Tracks KPIs: clean-claim rate, query rate, CC/MCC capture rate, and dollars protected.
- **Explains every flag** with the exact sentence or lab value behind it. The human makes the final decision.

---

## One-line summary for a conversation

> *"Surveys from ACDIS, Experian and HFMA all point to the same three problems: clinical validation denials (sepsis, respiratory failure, encephalopathy, malnutrition), missing or unspecific documentation, and errors that are found only after the claim is denied. CleanClaim 2.0 checks the clinical evidence behind each diagnosis, finds missed and unspecific codes, and gives the team a pre-bill worklist ranked by dollars at risk, with the evidence behind every flag."*

## Questions to ask the client (to check that this fits *his* team)
1. Which diagnoses does your team see denied or downgraded most often, and does that match the list above?
2. Which payers cause most of your clinical validation denials, and do they use Sepsis-3?
3. Is your CDI review concurrent, retrospective, or pre-bill?
4. How do you decide which charts get reviewed first today?
5. If a tool flagged 50 of your claims, what would it have to show you to make it worth your team's time?

---

### Limits and honesty
- CleanClaim is a **decision-support** tool. It doesn't replace coders, CDI specialists or physicians, and it never adds a diagnosis by itself.
- Clinical criteria vary by payer and organization. The thresholds in CleanClaim are configurable, and each one cites the published source it comes from.
- Only synthetic or public, de-identified notes are used. No real patient data.
- Some of the sources above are vendor-sponsored (Regard, Optum Advisory, Experian). Figures are reported as published.
