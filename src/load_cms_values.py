# load_cms_values.py
# Reads the official CMS files (FY 2027 MS-DRG tables and the 2027 CMS-HCC V28 model)
# and saves the small tables CleanClaim needs to put a VALUE on every code:
#   app_data/code_values.csv  - each ICD-10-CM code: CC / MCC (inpatient) and V28 HCC (risk adjustment)
#   app_data/drg_weights.csv  - each MS-DRG: title, family, severity level and relative weight
#   app_data/cms_rates.json   - the national base rate in dollars and where every number came from
# Run it once from the main cleanclaim folder:  python src/load_cms_values.py

import csv
import io
import json
import re
import zipfile
from pathlib import Path

import pandas as pd

from app_data import APP_DATA

CMS_FOLDER = Path("data/raw/cms")


def find_zip(pattern):
    """The CMS zip in data/raw/cms whose name matches, e.g. '*6a-6k*.zip'."""
    found = sorted(CMS_FOLDER.glob(pattern))
    if not found:
        raise FileNotFoundError(f"No file like {pattern} in {CMS_FOLDER} - see the Day 5 download step")
    return found[0]


def read_from_zip(zip_path, *names, encoding="latin-1"):
    """Text of the first file inside the zip whose name contains one of `names` (tried in order)."""
    with zipfile.ZipFile(zip_path) as z:
        for wanted in names:
            for name in z.namelist():
                if wanted in name and name.endswith(".txt"):
                    return z.read(name).decode(encoding)
    raise FileNotFoundError(f"None of {names} found in {zip_path}")


def dotted(code):
    """'A419' -> 'A41.9' (CMS files write codes without the dot)."""
    code = code.strip().replace(".", "")
    return code if len(code) <= 3 else code[:3] + "." + code[3:]


# --- 1. CC and MCC lists (IPPS Tables 6I and 6J) -------------------------------
def load_cc_mcc():
    zip_path = find_zip("*6a-6k*.zip")
    levels = {}
    for table, level in [("Table 6J - Complete CC List", "CC"), ("Table 6I - Complete MCC List", "MCC")]:
        for line in read_from_zip(zip_path, table).splitlines()[2:]:      # skip the 2 title lines
            code = line.split("\t")[0].strip()
            if code:
                levels[dotted(code)] = level                                # MCC is read last, so it wins
    return levels


# --- 2. MS-DRG weights (IPPS Table 5) ------------------------------------------
LEVEL_WORDS = [(" WITH MCC", "MCC"), (" WITH CC/MCC", "CC"), (" WITH CC", "CC"),
               (" WITHOUT CC/MCC", "NONE"), (" WITHOUT MCC", "NONE")]


def drg_family(title):
    """'SIMPLE PNEUMONIA AND PLEURISY WITH CC' -> ('SIMPLE PNEUMONIA AND PLEURISY', 'CC')."""
    for words, level in LEVEL_WORDS:
        if title.endswith(words):
            return title[: -len(words)].strip(), level
    return title, "ALL"                                                     # DRG with no severity split


def load_drg_weights():
    # The correction notice (CN) is the latest version, so it is used first
    text = read_from_zip(find_zip("*table-5*.zip"), "CN Table 5", "FR Table 5")
    rows = []
    for row in csv.reader(io.StringIO(text), delimiter="\t"):
        if row and re.fullmatch(r"\d{3}", row[0].strip()) and re.fullmatch(r"[\d.]*\d", row[7].strip()):
            title = row[5].strip().strip('"')
            family, level = drg_family(title)
            rows.append({"drg": row[0].strip(), "title": title, "family": family, "level": level,
                         "weight": float(row[7])})                         # weights with the 10% cap applied
    return pd.DataFrame(rows)


# --- 3. National base rate (IPPS Table 1A) -------------------------------------
def load_base_rate():
    """Labor + non-labor operating amount for a hospital that reports quality data and is a
    meaningful EHR user (the first two dollar amounts in Table 1A)."""
    text = read_from_zip(find_zip("*1a-1e*.zip"), "CN Tables 1A", "F Tables 1A")
    amounts = [float(a.replace(",", "")) for a in re.findall(r"\$([\d,]+\.\d\d)", text)]
    return round(amounts[0] + amounts[1], 2)


# --- 4. CMS-HCC V28 (2027 model software) --------------------------------------
V28_PACKAGE = "CMS_HCC_v28"
V28_DATA = "software/CMS_HCC_v28/data/input/internal/"


def open_v28_package():
    """The V28 package is a zip inside the model software zip."""
    outer = zipfile.ZipFile(find_zip("*model-software*.zip"))
    name = next(n for n in outer.namelist() if V28_PACKAGE in n)
    return zipfile.ZipFile(io.BytesIO(outer.read(name)))


def load_v28():
    """code -> HCC, plus each HCC's label and weight (community, non-dual, aged segment)."""
    package = open_v28_package()
    mapping = pd.read_csv(io.BytesIO(package.read(V28_DATA + "ICD10_CC_mappings_CMS_HCC_2027_v28.csv")), dtype=str)
    mapping["code_dotted"] = mapping["ICD10"].map(dotted)
    mapping["hcc"] = "HCC" + mapping["CC"].astype(float).astype(int).astype(str)

    factors = pd.read_csv(io.BytesIO(package.read(V28_DATA + "V28_CE_Relative_Factors.csv")), encoding="utf-8-sig")
    factors = factors[factors["Variable"].str.fullmatch(r"HCC\d+")]
    weights = factors.set_index("Variable")["COMMUNITY_NA"].astype(float)
    labels = factors.set_index("Variable")["Label"].str.strip()

    hierarchy_text = package.read(V28_DATA + "V28_HCC_Hierarchies.csv").decode("utf-8-sig")
    hierarchies = {row[0]: [h for h in row[1:] if h] for row in csv.reader(io.StringIO(hierarchy_text))
                   if row and row[0].startswith("HCC")}

    mapping["hcc_label"] = mapping["hcc"].map(labels)
    mapping["hcc_weight"] = mapping["hcc"].map(weights)
    return mapping[["code_dotted", "hcc", "hcc_label", "hcc_weight"]], hierarchies


def export_cms_values():
    APP_DATA.mkdir(exist_ok=True)

    levels = load_cc_mcc()
    v28, hierarchies = load_v28()
    codes = pd.DataFrame({"code_dotted": list(levels), "cc_level": list(levels.values())})
    codes = codes.merge(v28, on="code_dotted", how="outer").fillna({"cc_level": ""})
    codes.sort_values("code_dotted").to_csv(APP_DATA / "code_values.csv", index=False)

    drgs = load_drg_weights()
    drgs.to_csv(APP_DATA / "drg_weights.csv", index=False)

    rates = {"base_rate": load_base_rate(),
             "hcc_hierarchies": hierarchies,
             "sources": {"cc_mcc": "FY 2027 IPPS Final Rule (CMS-1849-F), Tables 6I and 6J",
                         "drg_weights": "FY 2027 IPPS Final Rule, Table 5 (weights with 10% cap)",
                         "base_rate": "FY 2027 IPPS Final Rule, Table 1A (operating, quality data + EHR user)",
                         "hcc": "2027 Midyear/Final CMS-HCC V28 model software (community, non-dual, aged)"}}
    (APP_DATA / "cms_rates.json").write_text(json.dumps(rates, indent=2))
    return codes, drgs, rates


if __name__ == "__main__":
    codes, drgs, rates = export_cms_values()
    print(f"Codes with a CC or MCC:  {(codes['cc_level'] == 'CC').sum():,} CC, {(codes['cc_level'] == 'MCC').sum():,} MCC")
    print(f"Codes with a V28 HCC:    {codes['hcc'].notna().sum():,}  ({codes['hcc'].nunique()} HCCs)")
    print(f"MS-DRGs:                 {len(drgs)}")
    print(f"Base rate (operating):   ${rates['base_rate']:,.2f} per 1.0 of DRG weight\n")

    print("Examples:")
    for code in ["J96.01", "I50.23", "I50.9", "E43", "E46", "N17.9", "N18.4", "E11.65", "E11.9", "D64.9", "A41.9"]:
        row = codes[codes["code_dotted"] == code]
        if row.empty:
            print(f"  {code:7} no CC/MCC, no HCC")
            continue
        r = row.iloc[0]
        hcc = f"{r['hcc']} ({r['hcc_label']}, weight {r['hcc_weight']})" if pd.notna(r["hcc"]) else "no HCC"
        print(f"  {code:7} {r['cc_level'] or 'non-CC':6}  {hcc}")

    print("\nOne DRG family:")
    print(drgs[drgs["family"] == "SIMPLE PNEUMONIA AND PLEURISY"].to_string(index=False))