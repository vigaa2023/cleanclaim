# streamlit_app.py
# CleanClaim web demo for Streamlit Community Cloud.
# Run it locally with:  streamlit run demo/streamlit_app.py

import sys
from pathlib import Path

import streamlit as st

# So Python can find our src/ files (src is one folder up from demo/)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from app_data import load_app_data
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


def fill_from_note(name, valid_codes):
    """Button callback: read the note, find the diagnoses and codes, fill the form."""
    uploaded = st.session_state.get("note_file")
    if uploaded is not None:
        note = read_upload(uploaded.name, uploaded.getvalue())
    else:
        note = st.session_state.get("note_text", "")

    if not note.strip():
        st.session_state["note_message"] = ("warning", "Upload a file or paste a note first.")
        return

    result = extract_from_note(note, valid_codes)
    if result["heading"] is None:
        st.session_state["note_message"] = (
            "warning", "No diagnosis section found (I looked for Assessment, Impression, "
                       "Diagnosis...). Copy the diagnoses into the form below instead.")
        return

    st.session_state[f"doc_{name}"] = result["documentation"]
    message = f"Found the **{result['heading'].title()}** section"
    if result["codes"]:
        st.session_state[f"codes_{name}"] = ", ".join(result["codes"])
        message += f" and {len(result['codes'])} code(s): {', '.join(result['codes'])}."
    else:
        message += ". No codes are written in it, so type the claim's codes below."
    st.session_state["note_message"] = ("success", message)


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

with st.expander("📄 Or start from a whole note (PDF, TXT or pasted text)"):
    st.file_uploader("Upload a note", type=["pdf", "txt"], key="note_file")
    st.text_area("...or paste the whole note", key="note_text", height=150)
    st.button("Find diagnoses and codes", on_click=fill_from_note, args=(name, valid_codes))
    if "note_message" in st.session_state:
        kind, text = st.session_state.pop("note_message")
        (st.success if kind == "success" else st.warning)(text)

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