# clinical_nlp.py
# Reads a WHOLE clinical note (not just the assessment), finds every condition
# that is mentioned, and decides its status:
#   present   - "Patient has pneumonia"
#   negated   - "Denies chest pain", "no fever", "PE was ruled out"
#   possible  - "possible sepsis", "rule out PE", "cannot exclude MI"
#   history   - "history of MI", "s/p stroke", or written under PAST MEDICAL HISTORY
#   family    - "mother had breast cancer", or written under FAMILY HISTORY
#   hypothetical - "high risk of DVT", "return if chest pain", "if she has swelling"
# The rules follow the idea of NegEx / ConText (Chapman et al.), kept small and readable.

import re

from note_reader import split_sections

# ---------------------------------------------------------------------------
# 1. The conditions CleanClaim looks for (name -> category, words that mean it)
#    "dx" = a diagnosis, "symptom" = a sign or symptom
# ---------------------------------------------------------------------------
CONDITIONS = {
    # Infection / sepsis
    "Sepsis": ("dx", ["sepsis", "septicemia", "urosepsis"]),
    "Septic shock": ("dx", ["septic shock"]),
    "Pneumonia": ("dx", ["pneumonia", "lobar pneumonia", "aspiration pneumonia"]),
    "Urinary tract infection": ("dx", ["urinary tract infection", "uti", "pyelonephritis", "cystitis"]),
    "Cellulitis": ("dx", ["cellulitis"]),
    # Lungs
    "Acute respiratory failure": ("dx", ["acute respiratory failure", "acute hypoxic respiratory failure",
                                         "acute hypoxemic respiratory failure", "acute hypercapnic respiratory failure",
                                         "acute on chronic respiratory failure",
                                         "acute on chronic hypoxic respiratory failure",
                                         "acute on chronic hypoxemic respiratory failure",
                                         "acute on chronic hypercapnic respiratory failure"]),
    "Chronic respiratory failure": ("dx", ["chronic respiratory failure", "chronic hypoxic respiratory failure"]),
    # Written without "acute" or "chronic" -> a CDI query opportunity (acuity not stated)
    "Respiratory failure (acuity not stated)": ("dx", ["respiratory failure", "hypoxic respiratory failure",
                                                       "hypoxemic respiratory failure"]),
    "COPD": ("dx", ["copd", "chronic obstructive pulmonary disease"]),
    "COPD exacerbation": ("dx", ["copd exacerbation", "exacerbation of copd", "aecopd"]),
    "Asthma": ("dx", ["asthma"]),
    "Pulmonary embolism": ("dx", ["pulmonary embolism", "pulmonary embolus"]),
    "Hypoxia": ("symptom", ["hypoxia", "hypoxemia", "hypoxic"]),
    # Heart / vessels
    "Heart failure": ("dx", ["heart failure", "chf", "hfref", "hfpef", "cardiomyopathy"]),
    "Atrial fibrillation": ("dx", ["atrial fibrillation", "afib", "a-fib", "a fib"]),
    "Myocardial infarction": ("dx", ["myocardial infarction", "nstemi", "stemi", "heart attack"]),
    "Coronary artery disease": ("dx", ["coronary artery disease", "cad"]),
    "Hypertension": ("dx", ["hypertension", "htn", "high blood pressure"]),
    "Pulmonary hypertension": ("dx", ["pulmonary hypertension", "pulmonary arterial hypertension"]),
    "Hypotension": ("symptom", ["hypotension", "hypotensive"]),
    "Deep vein thrombosis": ("dx", ["deep vein thrombosis", "deep venous thrombosis", "dvt"]),
    "Stroke": ("dx", ["stroke", "cerebrovascular accident", "cva", "cerebral infarction"]),
    # Kidneys / electrolytes
    "Acute kidney injury": ("dx", ["acute kidney injury", "aki", "acute renal failure", "acute renal insufficiency"]),
    "Chronic kidney disease": ("dx", ["chronic kidney disease", "ckd", "chronic renal insufficiency"]),
    "Hyponatremia": ("dx", ["hyponatremia"]),
    "Hypernatremia": ("dx", ["hypernatremia"]),
    "Hypokalemia": ("dx", ["hypokalemia"]),
    "Hyperkalemia": ("dx", ["hyperkalemia"]),
    "Dehydration": ("dx", ["dehydration", "volume depletion"]),
    "Lactic acidosis": ("dx", ["lactic acidosis"]),
    # Brain
    "Encephalopathy": ("dx", ["encephalopathy", "metabolic encephalopathy", "toxic encephalopathy",
                              "septic encephalopathy", "hepatic encephalopathy"]),
    "Delirium": ("dx", ["delirium"]),
    "Dementia": ("dx", ["dementia", "alzheimer disease", "alzheimer's disease"]),
    "Altered mental status": ("symptom", ["altered mental status", "ams", "confusion", "confused"]),
    "Depression": ("dx", ["depression", "major depressive disorder"]),
    # Metabolic / nutrition
    "Type 2 diabetes": ("dx", ["type 2 diabetes", "type ii diabetes", "type 2 diabetes mellitus", "t2dm", "dm2",
                               "diabetes mellitus type 2"]),
    "Diabetes (type not stated)": ("dx", ["diabetes", "diabetes mellitus", "dm"]),
    "Hyperglycemia": ("dx", ["hyperglycemia", "uncontrolled diabetes", "poorly controlled diabetes"]),
    "Hypoglycemia": ("dx", ["hypoglycemia"]),
    "Hyperlipidemia": ("dx", ["hyperlipidemia", "hld", "dyslipidemia", "hypercholesterolemia"]),
    "Hypothyroidism": ("dx", ["hypothyroidism"]),
    "Malnutrition": ("dx", ["malnutrition", "protein-calorie malnutrition", "protein calorie malnutrition",
                            "severe malnutrition", "cachexia"]),
    "Obesity": ("dx", ["obesity", "obese"]),
    "Morbid obesity": ("dx", ["morbid obesity", "morbidly obese", "severe obesity"]),
    # Blood
    "Anemia": ("dx", ["anemia", "anaemia"]),
    "Thrombocytopenia": ("dx", ["thrombocytopenia"]),
    "Leukocytosis": ("symptom", ["leukocytosis"]),
    # Stomach / skin / other
    "GERD": ("dx", ["gerd", "gastroesophageal reflux", "gastro-esophageal reflux", "acid reflux"]),
    "Pressure ulcer": ("dx", ["pressure ulcer", "pressure injury", "decubitus ulcer", "bedsore"]),
    "Cancer": ("dx", ["cancer", "carcinoma", "malignancy", "malignant neoplasm"]),
    # Common symptoms
    "Fever": ("symptom", ["fever", "febrile", "pyrexia"]),
    "Chills": ("symptom", ["chills", "rigors"]),
    "Cough": ("symptom", ["cough"]),
    "Shortness of breath": ("symptom", ["shortness of breath", "sob", "dyspnea", "short of breath"]),
    "Chest pain": ("symptom", ["chest pain"]),
    "Nausea": ("symptom", ["nausea"]),
    "Vomiting": ("symptom", ["vomiting", "emesis"]),
    "Diarrhea": ("symptom", ["diarrhea"]),
    "Abdominal pain": ("symptom", ["abdominal pain"]),
    "Headache": ("symptom", ["headache"]),
    "Edema": ("symptom", ["edema", "swelling"]),
    "Tachycardia": ("symptom", ["tachycardia", "tachycardic"]),
}

# ---------------------------------------------------------------------------
# 2. Trigger words that change a mention's status
# ---------------------------------------------------------------------------
# Checked FIRST, because they contain negation words but mean "maybe":
UNCERTAIN_PSEUDO = ["cannot rule out", "can not rule out", "cannot be ruled out", "not ruled out",
                    "cannot exclude", "cannot be excluded", "not excluded"]

NEGATION_BEFORE = ["no", "not", "denies", "denied", "deny", "without", "negative for", "free of",
                   "no evidence of", "no signs of", "no sign of", "absence of", "ruled out for",
                   "never had", "resolved"]
NEGATION_AFTER = ["was ruled out", "has been ruled out", "ruled out", "is negative", "was negative",
                  "not present", "resolved", "unlikely"]

UNCERTAIN_BEFORE = ["possible", "possibly", "probable", "probably", "likely", "suspected", "suspect",
                    "suspicious for", "concern for", "concerning for", "rule out", "r/o",
                    "questionable", "may have", "might have", "evaluate for", "evaluation for",
                    "workup for", "work-up for", "to rule out", "possibly due to", "versus", "vs"]
UNCERTAIN_AFTER = ["is suspected", "is possible", "is likely", "is questionable", "versus", "vs"]

# Not about the patient now: risks, warnings, instructions, "if" sentences
HYPOTHETICAL_BEFORE = ["if", "risk of", "risk for", "at risk", "high risk", "in case of", "return for",
                       "return if", "call if", "seek medical attention", "seek immediate medical attention",
                       "watch for", "warning signs", "signs of", "monitor for", "prevent", "prevention of",
                       "prophylaxis", "attendant complaints", "complications such as", "side effects"]

HISTORY_BEFORE = ["history of", "h/o", "hx of", "past history of", "status post", "s/p",
                  "previous", "prior", "remote"]

# A relative counts only when followed by "has / had / with / died of ...": "Mother had breast cancer"
RELATIVES = ["mother", "father", "brother", "sister", "son", "daughter", "grandmother", "grandfather",
             "aunt", "uncle", "sibling", "siblings", "parents", "mom", "dad"]
RELATIVE_VERBS = ["has", "had", "have", "with", "died", "died of", "died from", "passed away",
                  "diagnosed with", "history of", "suffers from", "suffered from"]
FAMILY_BEFORE = (["family history of", "family hx of", "fh of"]
                 + [f"{who}{s} {verb}" for who in RELATIVES for s in ("", "'s") for verb in RELATIVE_VERBS])

# Words that END a trigger's reach ("no fever BUT has a cough" -> cough is present)
TERMINATORS = ["but", "however", "although", "though", "except", "aside from", "apart from", "because",
               "which", "who", "presents", "presented", "now has", "now with", "secondary to"]

# How many words a "before" trigger reaches (enough for "denies fever, chills, nausea or vomiting")
MAX_WORDS_BEFORE = 8
MAX_WORDS_IN_LIST = 25     # ...but further along a list of short items: "denies A, B, C, D, E or F"
MAX_WORDS_AFTER = 4

# A family word only counts when it is right before the condition ("mother had breast cancer"),
# so "lives with her daughter, has diabetes" is NOT family history
MAX_WORDS_FAMILY = 6

# Long-term conditions: when listed under PAST MEDICAL HISTORY they are still current
# (a coder reports them if they affect care), unlike a past event such as a stroke
CHRONIC = {"Hypertension", "Hyperlipidemia", "Type 2 diabetes", "Diabetes (type not stated)", "COPD",
           "Asthma", "Chronic kidney disease", "Heart failure", "Atrial fibrillation",
           "Coronary artery disease", "Hypothyroidism", "Dementia", "Depression", "Obesity",
           "Morbid obesity", "GERD", "Chronic respiratory failure", "Anemia"}

# Sections that decide the status by themselves
FAMILY_SECTIONS = {"FAMILY HISTORY", "FAMILY HX", "FH"}
HISTORY_SECTIONS = {"PAST MEDICAL HISTORY", "PAST HISTORY", "PMH", "PAST SURGICAL HISTORY",
                    "PSH", "PAST MEDICAL/SURGICAL HISTORY"}


def words_to_regex(phrases):
    """['no', 'negative for'] -> one regex that matches any phrase as whole words."""
    phrases = sorted(phrases, key=len, reverse=True)      # longest first: "rule out" before "out"
    return re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(p) for p in phrases) + r")(?![\w-])")


UNCERTAIN_PSEUDO_RE = words_to_regex(UNCERTAIN_PSEUDO)
NEGATION_BEFORE_RE = words_to_regex(NEGATION_BEFORE)
NEGATION_AFTER_RE = words_to_regex(NEGATION_AFTER)
UNCERTAIN_BEFORE_RE = words_to_regex(UNCERTAIN_BEFORE)
UNCERTAIN_AFTER_RE = words_to_regex(UNCERTAIN_AFTER)
HISTORY_BEFORE_RE = words_to_regex(HISTORY_BEFORE)
# "a 1-week history of fever" / "3 day history of cough" = happening NOW, not a past condition
DURATION_HISTORY_RE = re.compile(
    r"(?:\d+|one|two|three|four|five|six|seven|several|few|a)[- ]?(?:hour|day|week|month|year)s?[- ]"
    r"(?:history|hx) of")
HYPOTHETICAL_BEFORE_RE = words_to_regex(HYPOTHETICAL_BEFORE)
FAMILY_BEFORE_RE = words_to_regex(FAMILY_BEFORE)
TERMINATOR_RE = words_to_regex(TERMINATORS)

# Every synonym -> its condition, longest first, so "septic shock" wins over "sepsis"
SYNONYMS = sorted(((syn, name) for name, (_, syns) in CONDITIONS.items() for syn in syns),
                  key=lambda pair: len(pair[0]), reverse=True)
CONDITION_RE = re.compile(r"(?<![\w-])(" + "|".join(re.escape(s) for s, _ in SYNONYMS) + r")(?![\w-])")
SYNONYM_TO_CONDITION = {syn: name for syn, name in SYNONYMS}


# ---------------------------------------------------------------------------
# 3. Splitting the note
# ---------------------------------------------------------------------------
def split_sentences(text):
    """Split on . ! ? ; and list items (but not inside numbers such as 'E11.9' or '7.4')."""
    # A line that wraps onto the next line is still the same sentence,
    # unless the next line starts a new list item ("2.", "-", "*")
    text = re.sub(r"\n(?!\s*(?:\d+[.)]|[-*\u2022]))", " ", text)
    parts = re.split(r"(?<=[.!?;])\s+|\n+", text)
    return [p.strip() for p in parts if p and p.strip(" .,;-")]


def note_sentences(note):
    """[(section heading, sentence), ...] for the whole note."""
    sections = split_sections(note) or {"NOTE": note}
    return [(heading, sentence)
            for heading, text in sections.items()
            for sentence in split_sentences(text)]


# ---------------------------------------------------------------------------
# 4. Deciding the status of one mention
# ---------------------------------------------------------------------------
def clause_around(sentence, start, end):
    """The part of the sentence between the nearest terminators around the mention."""
    clause_start, clause_end = 0, len(sentence)
    for match in TERMINATOR_RE.finditer(sentence):
        if match.end() <= start:
            clause_start = match.end()
        elif match.start() >= end and clause_end == len(sentence):
            clause_end = match.start()
    return clause_start, clause_end


def word_count(text):
    return len(re.findall(r"[\w/-]+", text))


def is_short_list(text):
    """'chills, nausea, vomiting or' -> True: only short items between commas / 'or' / 'and'."""
    items = re.split(r",|\bor\b|\band\b|\bnor\b", text)
    return word_count(text) <= MAX_WORDS_IN_LIST and all(word_count(item) <= 4 for item in items)


def trigger_before(regex, sentence, clause_start, start, max_words=MAX_WORDS_BEFORE):
    """The CLOSEST trigger in the clause before the mention: (word, position), or (None, -1)."""
    best = (None, -1)
    for match in regex.finditer(sentence, clause_start, start):
        between = sentence[match.end():start]
        if word_count(between) <= max_words or (max_words == MAX_WORDS_BEFORE and is_short_list(between)):
            best = (match.group(0), match.end())      # later matches are closer to the mention
    return best


def trigger_after(regex, sentence, end, clause_end, max_words=MAX_WORDS_AFTER):
    """The closest trigger in the clause after the mention: (word, distance), or (None, -1)."""
    for match in regex.finditer(sentence, end, clause_end):
        if word_count(sentence[end:match.start()]) <= max_words:
            return match.group(0), match.start() - end
    return None, -1


def mention_status(sentence, start, end, section, condition):
    """Return (status, trigger word) for the mention at sentence[start:end]."""
    clause_start, clause_end = clause_around(sentence, start, end)

    # 1. Family history: by section, or "mother had ..." right before the condition
    if section in FAMILY_SECTIONS:
        return "family", section
    trigger, _ = trigger_before(FAMILY_BEFORE_RE, sentence, clause_start, start, max_words=MAX_WORDS_FAMILY)
    if trigger:
        return "family", trigger

    # 2. "cannot rule out PE" contains a negation word, but means the PE is POSSIBLE
    trigger = (trigger_before(UNCERTAIN_PSEUDO_RE, sentence, clause_start, start)[0]
               or trigger_after(UNCERTAIN_PSEUDO_RE, sentence, end, clause_end)[0])
    if trigger:
        return "possible", trigger

    # 3. Triggers BEFORE the condition: the closest one wins
    #    ("without cardiac history, possibly due to sepsis" -> "possibly" is closer -> possible)
    candidates = []
    is_duration = trigger_before(DURATION_HISTORY_RE, sentence, clause_start, start)[0] is not None
    for status, regex, max_words in [("negated", NEGATION_BEFORE_RE, MAX_WORDS_BEFORE),
                                     ("possible", UNCERTAIN_BEFORE_RE, MAX_WORDS_BEFORE),
                                     ("hypothetical", HYPOTHETICAL_BEFORE_RE, MAX_WORDS_BEFORE),
                                     ("history", HISTORY_BEFORE_RE, 4)]:
        trigger, position = trigger_before(regex, sentence, clause_start, start, max_words)
        if trigger and not (status == "history" and is_duration):
            candidates.append((position, status, trigger))
    # "history of" only describes WHEN; a negation or "possible" in front of it still decides
    # ("no history of DVT" -> negated). Otherwise the closest trigger wins; on a tie, the order
    # negated > possible > hypothetical > history decides.
    priority = {"negated": 3, "possible": 2, "hypothetical": 1, "history": 0}
    others = [c for c in candidates if c[1] != "history"]
    if others:
        _, status, trigger = max(others, key=lambda c: (c[0], priority[c[1]]))
        return status, trigger
    if candidates:
        if condition in CHRONIC:          # "history of CAD": a long-term condition is still current
            return "present", "chronic, " + candidates[0][2]
        return "history", candidates[0][2]

    # 4. Triggers AFTER the condition: "PE was ruled out", "sepsis is suspected"
    for status, regex in [("negated", NEGATION_AFTER_RE), ("possible", UNCERTAIN_AFTER_RE)]:
        trigger, _ = trigger_after(regex, sentence, end, clause_end)
        if trigger:
            return status, trigger

    # 5. Under PAST MEDICAL HISTORY: long-term conditions are still current, past events are history
    if section in HISTORY_SECTIONS:
        if condition in CHRONIC:
            return "present", "chronic, from " + section
        return "history", section

    return "present", None


# ---------------------------------------------------------------------------
# 5. The main functions
# ---------------------------------------------------------------------------
def find_mentions(note):
    """Every condition mentioned anywhere in the note, with its status and evidence."""
    mentions = []
    for section, sentence in note_sentences(note):
        lower = sentence.lower()
        for match in CONDITION_RE.finditer(lower):
            name = SYNONYM_TO_CONDITION[match.group(1)]
            status, trigger = mention_status(lower, match.start(), match.end(), section, name)
            mentions.append({
                "condition": name,
                "category": CONDITIONS[name][0],
                "status": status,
                "trigger": trigger,
                "section": section,
                "text": sentence[match.start():match.end()],
                "sentence": sentence,
            })
    return mentions


# When the same condition is mentioned several times, the strongest status wins
STATUS_RANK = {"present": 0, "possible": 1, "history": 2, "hypothetical": 3, "negated": 4, "family": 5}


def summarize_conditions(mentions):
    """One row per condition: its best status and every sentence that mentions it."""
    summary = {}
    for m in mentions:
        row = summary.setdefault(m["condition"], {
            "condition": m["condition"], "category": m["category"],
            "status": m["status"], "evidence": m["sentence"], "mentions": 0})
        row["mentions"] += 1
        if STATUS_RANK[m["status"]] < STATUS_RANK[row["status"]]:
            row["status"], row["evidence"] = m["status"], m["sentence"]
    return sorted(summary.values(), key=lambda r: (STATUS_RANK[r["status"]], r["condition"]))


def documented_diagnoses(note):
    """The diagnoses a coder should consider: present (and possible) diagnoses, not symptoms."""
    return [row for row in summarize_conditions(find_mentions(note))
            if row["category"] == "dx" and row["status"] in ("present", "possible")]


if __name__ == "__main__":
    note = """CHIEF COMPLAINT: Shortness of breath and confusion.

HISTORY OF PRESENT ILLNESS: 78-year-old man with COPD and type 2 diabetes presents with 3 days of
worsening shortness of breath, productive cough and fever. Denies chest pain, nausea or vomiting.
No history of DVT. He is more confused than usual per his daughter.

PAST MEDICAL HISTORY: Hypertension, hyperlipidemia, prior stroke in 2019.

FAMILY HISTORY: Mother had breast cancer. Father with coronary artery disease.

LABS: Sodium 128, creatinine 2.1 (baseline 1.0), WBC 16.2, lactate 3.1.

ASSESSMENT AND PLAN:
1. Pneumonia, right lower lobe - start ceftriaxone and azithromycin.
2. Acute on chronic hypoxic respiratory failure - BiPAP, wean as tolerated.
3. Possible sepsis. Pulmonary embolism was ruled out by CT.
4. Acute metabolic encephalopathy, likely due to infection.
5. Type 2 diabetes with hyperglycemia - insulin sliding scale.
6. No evidence of heart failure.
"""
    print(f"{'CONDITION':28} {'TYPE':8} {'STATUS':9} {'TRIGGER':16} SECTION")
    for m in find_mentions(note):
        print(f"{m['condition']:28} {m['category']:8} {m['status']:9} {str(m['trigger']):16} {m['section']}")

    print("\nDiagnoses a coder should consider:")
    for row in documented_diagnoses(note):
        print(f"  {row['status']:9} {row['condition']:28} <- \"{row['evidence']}\"")
