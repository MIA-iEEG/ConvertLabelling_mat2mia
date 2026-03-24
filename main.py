import json
from pathlib import Path

import mat73
import numpy as np
import pandas as pd


# =========================
# CONFIG
# =========================

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "input_path.json"

with CONFIG_FILE.open("r", encoding="utf-8") as f:
    input_path = json.load(f)["input_path"]

root_dir = Path(input_path)
output_file = root_dir / "All_Subjects_AAL_localization.tsv"


# =========================
# HELPERS
# =========================

def clean_label(x):
    if isinstance(x, list):
        return str(x[0])
    elif isinstance(x, np.ndarray):
        return str(x.item())
    else:
        return str(x)
    
def split_aal_label(label):
    label = str(label)

    if label.endswith("_L"):
        return label[:-2], "L"
    elif label.endswith("_R"):
        return label[:-2], "R"
    else:
        return label, ""


def ensure_list(x):
    if isinstance(x, list):
        return x
    if isinstance(x, np.ndarray):
        return x.tolist()
    return [x]


def process_subject(mat_file, patient_name):
    data = mat73.loadmat(str(mat_file))

    labels = ensure_list(data["cfg"]["elec_mni"]["label"])
    aal_labels = ensure_list(data["AAL"]["label"])
    aal_probs = np.array(data["AAL"]["prob"], dtype=float)

    rows = []

    for i in range(len(labels)):
        
        #Strip off [''] from eg: ['TP1'], or [""] form eg: ["TP1"], ["TP'1"] in the variable electrode by the cleane_label function
        electrode = clean_label(labels[i])
               
        region_candidates = ensure_list(aal_labels[i])
        probs = np.array(aal_probs[i], dtype=float)

        m = min(len(region_candidates), len(probs))
        region_candidates = region_candidates[:m]
        probs = probs[:m]

        if m == 0:
            region = ""
            lat = ""
        else:
            idx = int(np.argmax(probs))
            best_label = str(region_candidates[idx])
            region, lat = split_aal_label(best_label)

        rows.append({
            "Patient": patient_name,
            "Electrode": electrode,
            "Lateralization": lat,
            "Region": region,
        })

    return pd.DataFrame(rows)


# =========================
# MAIN
# =========================
all_dfs = []

subject_dirs = sorted([p for p in root_dir.iterdir() if p.is_dir() and p.name.startswith("sub-")])

for subj_dir in subject_dirs:
    patient_name = subj_dir.name
    mat_file = subj_dir / "anat" / "elec2atlas.mat"

    if not mat_file.exists():
        print(f"[WARNING] Missing: {patient_name}")
        continue

    try:
        print(f"Processing {patient_name}...")
        df_subj = process_subject(mat_file, patient_name)
        all_dfs.append(df_subj)
    except Exception as e:
        print(f"[ERROR] {patient_name}: {e}")

# Combine all subjects
final_df = pd.concat(all_dfs, ignore_index=True)

# Sort nicely
final_df = final_df.sort_values(by=["Patient", "Electrode"]).reset_index(drop=True)

# Save
final_df.to_csv(output_file, index=False, sep="\t")

print(f"\nSaved final file to:\n{output_file}")
