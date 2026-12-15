# streamlit_app.py
# CleanClaim web demo for Streamlit Community Cloud.
# Run it locally with:  streamlit run demo/streamlit_app.py

import sys
from pathlib import Path

import streamlit as st

# So Python can find our src/ files (src is one folder up from demo/)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from app_data import load_app_data
from code_suggester import suggest_codes
from note_reader import extract_from_note, read_upload
from pipeline import analyze_claim, format_report
from support_checker import load_support_model

st.set_page_config(page_title="CleanClaim", page_icon="🩺")


@st.cache_resource
def load_everything():
    """Load the data and the model ONCE, then reuse them for every visitor."""
    data = load_app_data()
    tokenizer, support_model = load_support_model()
    valid_codes = set(data["codes"]["code_dotted"])
    return data, tokenizer, support_model, valid_codes


EXAMPLES = {
    "Excludes1 conflict + unspecified code": {
        "documentation": "Acute cholecystitis. Hyperlipidemia.",
        "codes": "K81.0, K80.00, E78.5", "age": 82, "sex": "M",
        "provider_type": "Internal Medicine"},
    "Clean claim": {
        "documentation": "Essential hypertension",
        "codes": "I10", "age": 67, "sex": "F",
        "provider_type": "Internal Medicine"},
    "Code does not fit the patient's sex": {
        "documentation": "Benign prostatic hyperplasia",
        "codes": "N40.0", "age": 70, "sex": "F",
        "provider_type": "Emergency Medicine"},
}


def fill_from_note(name, data, tokenizer, support_model, valid_codes):
    """Button callback: read the note and fill the form (diagnoses, codes, age, sex)."""
    uploaded = st.session_state.get("note_file")
    if uploaded is not None:
        note = read_upload(uploaded.name, uploaded.getvalue())
    else:
        note = st.session_state.get("note_text", "")

    if not note.strip():
        st.session_state["note_summary"] = {"ok": False, "message": "Upload a file or paste a note first.",
                                            "suggestions": [], "written": []}
        return

    result = extract_from_note(note, valid_codes)
    suggestions = suggest_codes(result["documentation"], data["codes"], tokenizer, support_model)
    suggested = [s["code"] for s in suggestions]

    # 1. Diagnoses
    st.session_state[f"doc_{name}"] = result["documentation"]
    if result["heading"]:
        message = f"Found the **{result['heading'].title()}** section."
    else:
        message = "No section heading found, so the whole text was used as the diagnoses."

    # 2. Codes: the ones written in the note if there are any, otherwise CleanClaim's suggestions
    if result["codes"]:
        st.session_state[f"codes_{name}"] = ", ".join(result["codes"])
        message += f" Codes written in the note: {', '.join(result['codes'])}."
    elif suggested:
        st.session_state[f"codes_{name}"] = ", ".join(suggested)
        message += f" No codes in the note, so CleanClaim suggested: {', '.join(suggested)}."
    else:
        message += " No codes in the note and no confident suggestions: please type the codes."

    # 3. Patient age and sex, if the note says them
    if result["age"] is not None:
        st.session_state[f"age_{name}"] = min(result["age"], 120)
    if result["sex"] is not None:
        st.session_state[f"sex_{name}"] = result["sex"]
    if result["age"] is not None and result["sex"] is not None:
        message += f" Patient: {result['age']}, {result['sex']}."
    else:
        message += " Age or sex not found, so check them below."

    st.session_state["note_summary"] = {"ok": bool(result["heading"]), "message": message,
                                        "suggestions": suggestions, "written": result["codes"]}


def show_note_summary(summary):
    """Show what was found in the note, and how CleanClaim's own coding compares."""
    (st.success if summary["ok"] else st.warning)(summary["message"])
    if not summary["suggestions"]:
        return

    lines = ["**CleanClaim's suggested codes**", "",
             "| Diagnosis | Suggested code | Description | Probability |", "|---|---|---|---|"]
    for s in summary["suggestions"]:
        lines.append(f"| {s['item']} | {s['code']} | {s['description']} | {s['probability']:.2f} |")
    st.markdown("\n".join(lines))

    suggested = [s["code"] for s in summary["suggestions"]]
    only_note = [c for c in summary["written"] if c not in suggested]
    only_suggested = [c for c in suggested if c not in summary["written"]]
    if summary["written"] and (only_note or only_suggested):
        st.info(f"**Differences.** Only in the note: {', '.join(only_note) or 'none'}. "
                f"Only suggested by CleanClaim: {', '.join(only_suggested) or 'none'}. "
                "A coder should look at these.")
    st.caption("Suggestions come from the same model that checks support, so suggested codes "
               "will show as supported. They are a starting point for a coder, not final codes.")


st.title("🩺 CleanClaim")
st.markdown("Checks a claim's ICD-10-CM codes **before** it is submitted: is each code supported "
            "by the documentation, does it break a coding rule, and how risky is the claim?")
st.warning("**Learning project, not a medical device.** Do not use for real clinical or billing "
           "decisions. Do not enter real patient information.")

with st.spinner("Loading the model (only slow the first time)..."):
    data, tokenizer, support_model, valid_codes = load_everything()
choices = data["choices"]

name = st.selectbox("Start from an example", list(EXAMPLES))
example = EXAMPLES[name]

# Starting values for this example (only set once, so the user's edits are kept)
st.session_state.setdefault(f"doc_{name}", example["documentation"])
st.session_state.setdefault(f"codes_{name}", example["codes"])
st.session_state.setdefault(f"age_{name}", example["age"])
st.session_state.setdefault(f"sex_{name}", example["sex"])
st.session_state.setdefault(f"provider_{name}", example["provider_type"])

with st.expander("📄 Or start from a note: upload a PDF/TXT, or paste a note or a list of diagnoses"):
    st.file_uploader("Upload a note", type=["pdf", "txt"], key="note_file")
    st.text_area("...or paste the whole note", key="note_text", height=150)
    st.button("Fill in the form from this note", on_click=fill_from_note,
              args=(name, data, tokenizer, support_model, valid_codes))
    if "note_summary" in st.session_state:
        show_note_summary(st.session_state["note_summary"])

with st.form("claim"):
    documentation = st.text_area("Documentation (diagnoses from the note)", key=f"doc_{name}")
    codes_text = st.text_input("ICD-10-CM codes on the claim", key=f"codes_{name}")
    left, right = st.columns(2)
    age = left.number_input("Patient age", min_value=0, max_value=120, key=f"age_{name}")
    sex = right.radio("Patient sex", ["F", "M"], horizontal=True, key=f"sex_{name}")

    with st.expander("Claim details (used by the risk model)"):
        part = st.selectbox("Medicare part", choices["part"],
                            index=choices["part"].index("1. Part B"))
        provider_type = st.selectbox("Provider type", choices["provider_type"],
                                     key=f"provider_{name}")
        bill_type = st.selectbox("Bill type (first 2 digits)", choices["bill_type"],
                                 index=choices["bill_type"].index("none"))
        hcpcs_kind = st.selectbox("Procedure code group", choices["hcpcs_kind"],
                                  index=choices["hcpcs_kind"].index("CPT"))
        n_lines = st.number_input("Number of service lines", min_value=1, value=2)
        n_codes = st.number_input("Number of different procedure codes", min_value=0, value=2)
        has_drg = st.checkbox("Inpatient stay (DRG)")

    submitted = st.form_submit_button("Check claim", type="primary")

if submitted:
    if not documentation.strip() or not codes_text.strip():
        st.error("Please enter the documentation and at least one ICD-10-CM code.")
    else:
        claim_info = {"part": part, "provider_type": provider_type, "bill_type": bill_type,
                      "hcpcs_kind": hcpcs_kind, "n_lines": int(n_lines),
                      "n_codes": int(n_codes), "has_drg": has_drg}
        with st.spinner("Checking the claim..."):
            result = analyze_claim(documentation, codes_text, int(age), sex, claim_info,
                                   data, tokenizer, support_model)
        st.markdown(format_report(result))

st.divider()
st.markdown("Made by Vigaa · [GitHub](https://github.com/vigaa2023/cleanclaim) · "
            "[Model on Hugging Face](https://huggingface.co/Vigaa2023/cleanclaim-code-support)")