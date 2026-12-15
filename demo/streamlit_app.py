# streamlit_app.py
# CleanClaim web demo for Streamlit Community Cloud.
# Run it locally with:  streamlit run demo/streamlit_app.py

import sys
from pathlib import Path

import streamlit as st

# So Python can find our src/ files (src is one folder up from demo/)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from app_data import load_app_data
from pipeline import analyze_claim, format_report
from support_checker import load_support_model

st.set_page_config(page_title="CleanClaim", page_icon="🩺")


@st.cache_resource
def load_everything():
    """Load the data and the model ONCE, then reuse them for every visitor."""
    data = load_app_data()
    tokenizer, support_model = load_support_model()
    return data, tokenizer, support_model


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

st.title("🩺 CleanClaim")
st.markdown("Checks a claim's ICD-10-CM codes **before** it is submitted: is each code supported "
            "by the documentation, does it break a coding rule, and how risky is the claim?")
st.warning("**Learning project, not a medical device.** Do not use for real clinical or billing "
           "decisions. Do not enter real patient information.")

with st.spinner("Loading the model (only slow the first time)..."):
    data, tokenizer, support_model = load_everything()
choices = data["choices"]

name = st.selectbox("Start from an example", list(EXAMPLES))
example = EXAMPLES[name]

with st.form("claim"):
    documentation = st.text_area("Documentation (diagnoses from the note)",
                                 value=example["documentation"], key=f"doc_{name}")
    codes_text = st.text_input("ICD-10-CM codes on the claim",
                               value=example["codes"], key=f"codes_{name}")
    left, right = st.columns(2)
    age = left.number_input("Patient age", min_value=0, max_value=120,
                            value=example["age"], key=f"age_{name}")
    sex = right.radio("Patient sex", ["F", "M"], horizontal=True,
                      index=["F", "M"].index(example["sex"]), key=f"sex_{name}")

    with st.expander("Claim details (used by the risk model)"):
        part = st.selectbox("Medicare part", choices["part"],
                            index=choices["part"].index("1. Part B"))
        provider_type = st.selectbox("Provider type", choices["provider_type"],
                                     index=choices["provider_type"].index(example["provider_type"]),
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