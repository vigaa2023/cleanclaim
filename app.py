# app.py
# CleanClaim web demo, built with Gradio.
# Run it with:  python app.py   (then open the link it prints)

import sys
from pathlib import Path

import gradio as gr

sys.path.insert(0, str(Path(__file__).parent / "src"))   # so Python can find our src/ files

from app_data import load_app_data
from pipeline import analyze_claim, format_report
from support_checker import load_support_model

# Load everything ONCE when the app starts (not on every click)
DATA = load_app_data()
TOKENIZER, SUPPORT_MODEL = load_support_model()
CHOICES = DATA["choices"]

DISCLAIMER = (
    "⚠️ **Learning project, not a medical device.** Do not use for real clinical or billing "
    "decisions. Do not enter real patient information."
)


def run_check(documentation, codes_text, age, sex, part, provider_type, bill_type,
              hcpcs_kind, n_lines, n_codes, has_drg):
    """Called when the user clicks 'Check claim'. Returns the Markdown report."""
    if not documentation.strip() or not codes_text.strip():
        return "Please enter the documentation **and** at least one ICD-10-CM code."

    claim_info = {
        "part": part,
        "provider_type": provider_type,
        "bill_type": bill_type,
        "hcpcs_kind": hcpcs_kind,
        "n_lines": int(n_lines),
        "n_codes": int(n_codes),
        "has_drg": bool(has_drg),
    }
    result = analyze_claim(documentation, codes_text, int(age), sex, claim_info,
                           DATA, TOKENIZER, SUPPORT_MODEL)
    return format_report(result)


with gr.Blocks(title="CleanClaim") as demo:
    gr.Markdown(
        "# 🩺 CleanClaim\n"
        "Checks a claim's ICD-10-CM codes **before** it is submitted: is each code supported by "
        "the documentation, does it break a coding rule, and how risky is the claim?"
    )
    gr.Markdown(DISCLAIMER)

    with gr.Row():
        with gr.Column():
            documentation = gr.Textbox(label="Documentation (diagnoses from the note)", lines=4,
                                       placeholder="e.g. Acute cholecystitis. Hyperlipidemia.")
            codes_text = gr.Textbox(label="ICD-10-CM codes on the claim",
                                    placeholder="e.g. K81.0, K80.00, E78.5")
            with gr.Row():
                age = gr.Number(label="Patient age", value=65, precision=0, minimum=0, maximum=120)
                sex = gr.Radio(["F", "M"], label="Patient sex", value="F")

            with gr.Accordion("Claim details (used by the risk model)", open=False):
                part = gr.Dropdown(CHOICES["part"], label="Medicare part", value="1. Part B")
                provider_type = gr.Dropdown(CHOICES["provider_type"], label="Provider type",
                                            value="Internal Medicine")
                bill_type = gr.Dropdown(CHOICES["bill_type"], label="Bill type (first 2 digits)",
                                        value="none")
                hcpcs_kind = gr.Dropdown(CHOICES["hcpcs_kind"], label="Procedure code group",
                                         value="CPT")
                n_lines = gr.Number(label="Number of service lines", value=2, precision=0, minimum=1)
                n_codes = gr.Number(label="Number of different procedure codes", value=2,
                                    precision=0, minimum=0)
                has_drg = gr.Checkbox(label="Inpatient stay (DRG)", value=False)

            button = gr.Button("Check claim", variant="primary")

        with gr.Column():
            report = gr.Markdown("The report will appear here.")

    inputs = [documentation, codes_text, age, sex, part, provider_type, bill_type,
              hcpcs_kind, n_lines, n_codes, has_drg]
    button.click(run_check, inputs=inputs, outputs=report)

    gr.Examples(
        examples=[
            ["Essential hypertension", "I10", 67, "F",
             "1. Part B", "Internal Medicine", "none", "CPT", 2, 2, False],
            ["Acute cholecystitis. Hyperlipidemia.", "K81.0, K80.00, E78.5", 82, "M",
             "1. Part B", "Internal Medicine", "none", "CPT", 2, 2, False],
            ["Benign prostatic hyperplasia", "N40.0", 70, "F",
             "1. Part B", "Emergency Medicine", "none", "CPT", 3, 3, False],
        ],
        inputs=inputs,
    )

    gr.Markdown(
        "Made by Vigaa · [GitHub](https://github.com/vigaa2023/cleanclaim) · "
        "[Model on Hugging Face](https://huggingface.co/Vigaa2023/cleanclaim-code-support)"
    )


if __name__ == "__main__":
    demo.launch()