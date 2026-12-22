# cleanclaim_v2.py
# CleanClaim 2.0 web app: a pre-bill CDI review of a clinical note + its ICD-10-CM codes.
#   Tab 1  CDI Review    paste a note and a claim -> findings ranked by money, with evidence
#   Tab 2  Worklist      300 reviewed test claims, the most money first, with team KPIs
#   Tab 3  How we tested the numbers from day 8, and what they do NOT prove
# Run it locally with:  streamlit run demo/cleanclaim_v2.py

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# So Python can find our src/ files (src is one folder up from demo/)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from app_data import APP_DATA
from clinical_validation import find_indicator_queries
from coding_edits import CODES, TITLES
from demo_cases import DEMO_CASES
from full_review import full_review
from note_reader import extract_from_note, read_upload
from specificity import find_query_opportunities
from support_checker import load_support_model

st.set_page_config(page_title="CleanClaim 2.0", page_icon="🩺", layout="wide")
GITHUB = "https://github.com/vigaa2023/cleanclaim"
SEVERITY_ICON = {"HIGH": "🔴 High", "MEDIUM": "🟠 Medium", "LOW": "⚪ Low"}
VALID_CODES = set(TITLES)


@st.cache_resource
def load_model():
    """Load the Hugging Face model ONCE, then reuse it for every visitor."""
    return load_support_model()


@st.cache_data
def load_worklist():
    return pd.read_csv(APP_DATA / "worklist.csv", keep_default_na=False)


@st.cache_data
def load_evaluation():
    return json.loads((APP_DATA / "evaluation_v2.json").read_text())


def money(value, potential=False):
    """$+4,631 for a gain, $-1,408 for money at risk; ~ in front when it is only potential."""
    if not value:
        return ""
    return ("~" if potential else "") + f"${value:+,.0f}"


# --- Tab 1: CDI Review -----------------------------------------------------------------
def use_example():
    """When the example changes, put its note, claim, age and sex into the form."""
    case = DEMO_CASES[st.session_state["example"]]
    st.session_state["note"] = case["note"]
    st.session_state["claim"] = ", ".join(case["claim"])
    st.session_state["age"] = case["age"]
    st.session_state["sex"] = case["sex"]
    st.session_state.pop("review", None)
    st.session_state.pop("upload_message", None)


def use_upload():
    """When a note is uploaded: put its text in the note box, and fill in the codes, age and sex
    if the note has them (codes written in the assessment, 'Age / Sex: 71 / F', '71-year-old woman')."""
    uploaded = st.session_state.get("upload")
    if uploaded is None:                    # the file was removed: keep what is in the form
        return
    note = read_upload(uploaded.name, uploaded.getvalue())
    found = extract_from_note(note, VALID_CODES)
    st.session_state["note"] = note
    st.session_state.pop("review", None)

    message = [f"Read **{uploaded.name}**."]
    if found["codes"]:
        st.session_state["claim"] = ", ".join(found["codes"])
        message.append(f"Codes written in the note: {', '.join(found['codes'])} (check the order: principal first).")
    else:
        st.session_state["claim"] = ""
        message.append("No ICD-10-CM codes are written in the note: type the claim's codes.")
    if found["age"] is not None:
        st.session_state["age"] = min(found["age"], 120)
    if found["sex"] is not None:
        st.session_state["sex"] = found["sex"]
    message.append(f"Patient: {found['age']}, {found['sex']}." if found["age"] is not None and found["sex"]
                   else "Age or sex not found in the note: please check them.")
    st.session_state["upload_message"] = " ".join(message)


def findings_table(findings):
    return pd.DataFrame([{
        "Priority": SEVERITY_ICON[f["severity"]],
        "$ per stay": money(f["drg_dollars"], f["potential"]),
        "Type": f["type"],
        "What": f["title"] + (f" ({f['code']})" if f["code"] and f["code"] not in f["title"] else ""),
        "Denial code": f"CARC {f['carc']}" if f["carc"] else "",
        "Action": f["action"],
        "Detail": f["detail"],
        "Note says": f["evidence"],
    } for f in findings])


def show_summary(summary, findings):
    drg_now, drg_after = summary["drg_now"], summary["drg_after_fixes"]
    best_query = max([f["drg_dollars"] for f in findings if f["potential"]], default=0.0)
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("To gain: coding fixes", f"${summary['dollars_to_gain']:,.0f}", help="Missed diagnoses and "
              "vague codes the note already supports. Per inpatient stay (MS-DRG).")
    c2.metric("At risk: clinical validation", f"${summary['dollars_at_risk']:,.0f}", help="What a payer "
              "could take back if a diagnosis without enough clinical evidence is denied.")
    c3.metric("Best query: if confirmed", f"~${best_query:,.0f}", help="The most valuable doctor query, "
              "ONLY if the doctor confirms the diagnosis. Never shown to the doctor.")
    c4.metric("MS-DRG", f"{drg_now['drg'] if drg_now else '-'} → {drg_after['drg'] if drg_after else '-'}",
              help=f"Now: {drg_now['title'] if drg_now else 'no estimate'}. "
                   f"After fixes: {drg_after['title'] if drg_after else 'no estimate'}.")
    c5.metric("Risk score (HCC V28)", f"{summary['raf_change']:+.2f}",
              help=f"About ${summary['hcc_dollars_per_year']:,.0f} per year (illustrative $12,000 per 1.0).")


def show_queries(note):
    """Draft queries for the doctor: non-leading, with 'other' and 'unable to determine', and NO dollars."""
    queries = find_query_opportunities(note) + find_indicator_queries(note)
    if not queries:
        st.write("No query opportunities found.")
        return
    st.caption("Compliant, non-leading drafts (ACDIS/AHIMA query practice). Dollar values are for the "
               "CDI team's priority only and must never appear in a query to a doctor.")
    for q in queries:
        with st.expander(f"Query: {q['condition']}"):
            st.write(q["question"])
            st.markdown("\n".join(f"- ☐ {option}" for option in q["options"]))


def review_tab():
    left, right = st.columns([2, 1])
    with left:
        st.selectbox("Start from a fictional example", list(DEMO_CASES), key="example", on_change=use_example)
        if "note" not in st.session_state:
            use_example()
        st.file_uploader("Upload a note (PDF or TXT), or paste it below", type=["pdf", "txt"],
                         key="upload", on_change=use_upload)
        if "upload_message" in st.session_state:
            st.info(st.session_state["upload_message"])
        st.text_area("Clinical note", key="note", height=300)
    with right:
        st.text_input("ICD-10-CM codes on the claim (principal diagnosis first)", key="claim")
        st.number_input("Patient age", min_value=0, max_value=120, key="age")
        st.radio("Patient sex", ["F", "M"], horizontal=True, key="sex")
        inpatient = st.checkbox("Inpatient stay", value=True, help="Uncertain diagnoses ('possible sepsis') "
                                "are coded only for inpatient stays (Guideline II.H vs IV.H).")
        run = st.button("Review claim", type="primary")

    if run:
        note = st.session_state["note"]
        claim = [c.strip().upper() for c in st.session_state["claim"].replace(";", ",").split(",") if c.strip()]
        if not note.strip() or not claim:
            st.error("Please enter a note and at least one ICD-10-CM code.")
            return
        tokenizer, model = load_model()
        with st.spinner("Reviewing the note and the claim..."):
            st.session_state["review"] = full_review(note, claim, int(st.session_state["age"]),
                                                     st.session_state["sex"], CODES, tokenizer, model, inpatient)
            st.session_state["reviewed_note"] = note

    if "review" not in st.session_state:
        return
    review = st.session_state["review"]
    s = review["summary"]
    st.divider()
    show_summary(s, review["findings"])
    st.markdown(f"**{s['findings']} findings**: {s['high']} high priority, {s['queries']} queries, "
                f"{s['coding_errors']} coding errors. Sorted by money, then priority. "
                "~ = potential, only if the doctor confirms in a query.")
    table = findings_table(review["findings"])
    st.dataframe(table, hide_index=True)
    st.download_button("Download findings (CSV)", table.to_csv(index=False), "cleanclaim_findings.csv", "text/csv")
    st.subheader("Doctor queries")
    show_queries(st.session_state["reviewed_note"])


# --- Tab 2: Worklist ----------------------------------------------------------------------
def worklist_tab():
    worklist = load_worklist()
    st.markdown("**Pre-bill worklist**: every claim reviewed before it is billed, the most money first. "
                "These are the 300 fictional test claims from the evaluation (the MTSamples notes "
                "themselves are not published).")

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Claims in queue", len(worklist))
    c2.metric("Clean-claim rate", f"{(worklist['clean'].astype(str) == 'True').mean():.0%}",
              help="No coding error and no missed diagnosis. Low here on purpose: 250 of the 300 test "
                   "claims have a planted error.")
    c3.metric("Query rate", f"{(worklist['queries'] > 0).mean():.0%}", help="Claims with at least one query.")
    c4.metric("Validation risk", f"{(worklist['denial_risks'] > 0).mean():.0%}",
              help="Claims with a diagnosis the clinical evidence may not support.")
    c5.metric("To gain", f"${worklist['dollars_to_gain'].sum():,.0f}")
    c6.metric("At risk", f"${worklist['dollars_at_risk'].sum():,.0f}")

    specialties = st.multiselect("Specialty", sorted(worklist["specialty"].unique()))
    only_money = st.checkbox("Only claims with money to gain or at risk")
    shown = worklist
    if specialties:
        shown = shown[shown["specialty"].isin(specialties)]
    if only_money:
        shown = shown[shown["priority_dollars"] > 0]

    st.dataframe(shown[["claim_id", "specialty", "priority_dollars", "dollars_to_gain", "dollars_at_risk",
                        "best_query_dollars", "drg_now", "drg_after_fixes", "high", "queries",
                        "first_action", "claim_codes", "planted_error"]],
                 hide_index=True, column_config={
                     "claim_id": "Claim", "specialty": "Specialty",
                     "priority_dollars": st.column_config.NumberColumn("Priority $", format="$%.0f"),
                     "dollars_to_gain": st.column_config.NumberColumn("To gain", format="$%.0f"),
                     "dollars_at_risk": st.column_config.NumberColumn("At risk", format="$%.0f"),
                     "best_query_dollars": st.column_config.NumberColumn("Best query (~)", format="$%.0f"),
                     "drg_now": "DRG now", "drg_after_fixes": "DRG after", "high": "High",
                     "queries": "Queries", "first_action": "Work first", "claim_codes": "Codes",
                     "planted_error": "Planted test error"})
    st.caption(f"Showing {len(shown)} of {len(worklist)} claims.")

    by_specialty = (worklist.groupby("specialty")["priority_dollars"].sum()
                    .sort_values(ascending=False).head(8))
    st.markdown("**Where the money is: priority $ by specialty (top 8)**")
    st.bar_chart(by_specialty, horizontal=True)


# --- Tab 3: How we tested -----------------------------------------------------------------
def testing_tab():
    e = load_evaluation()
    st.markdown(f"**{e['caught']} of {e['planted_errors']} planted errors caught "
                f"({e['detection_rate']:.0%}), and {e['clean_claims_with_false_alarm']} false alarms "
                f"on {e['clean_claims']} clean claims.**")
    st.dataframe(pd.DataFrame([{"Planted error": t, "Caught": r["caught"], "Planted": r["planted"],
                                "Rate": f"{r['rate']:.0%}"} for t, r in e["detection_by_type"].items()]),
                 hide_index=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("Test claims", e["test_claims"])
    c2.metric("Clean claims with a CDI finding", f"{e['clean_claims_with_documentation_findings']} of "
              f"{e['clean_claims']}", help="Claims that pass every coding edit but still have a query "
              "or a clinical validation risk.")
    c3.metric("Missed-diagnosis $ recovered", f"${e['missed_dx_dollars_found']:,.0f}",
              help=f"Of ${e['missed_dx_dollars_planted']:,.0f} planted.")
    st.info("**What this does not prove.** " + e["what_this_measures"])
    st.markdown(f"""
**How the test works.** 300 fictional claims were built from public MTSamples notes. Each started as a
correct claim (passing every coding edit) and most got one error planted on purpose: a missed diagnosis,
an invalid code, a code that can never be principal, an Excludes1 conflict, or a sex mismatch.
CleanClaim then reviewed each claim without knowing the answer.

**Where the numbers come from.** MS-DRG weights, CC/MCC lists and the base rate: CMS FY 2027 IPPS Final
Rule. Risk scores: CMS-HCC V28. Coding rules: the FY 2027 ICD-10-CM Tabular List and Official Guidelines.
Dollar values are estimates for prioritising work, not a certified DRG grouper (for example, the CC
exclusion list is not applied).

**Why it matters.** The documentation problems CDI teams report most often:
[industry research]({GITHUB}/blob/v2/docs/INDUSTRY_PROBLEMS.md).
""")


# --- The page -------------------------------------------------------------------------------
st.title("🩺 CleanClaim 2.0")
st.markdown("A **pre-bill CDI review**: reads the whole clinical note, compares it with the claim's "
            "ICD-10-CM codes, and ranks what to fix by money: missed diagnoses, vague codes, doctor "
            "queries, clinical validation risk and coding edits (with the denial code a payer would send).")
st.warning("**Learning project, not a medical device.** Do not use for real clinical or billing decisions. "
           "Do not enter real patient information.")

review_area, worklist_area, testing_area = st.tabs(["🩺 CDI Review", "📋 Worklist", "📏 How we tested"])
with review_area:
    review_tab()
with worklist_area:
    worklist_tab()
with testing_area:
    testing_tab()

st.divider()
st.markdown(f"Made by Vigaa · [GitHub]({GITHUB}/tree/v2) · "
            "[Model on Hugging Face](https://huggingface.co/Vigaa2023/cleanclaim-code-support)")