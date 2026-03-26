import json
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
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


def subject_sort_key(patient_name):
    suffix = patient_name.removeprefix("sub-")
    try:
        return (0, int(suffix))
    except ValueError:
        return (1, patient_name)


def process_subject(mat_file, patient_name):
    data = mat73.loadmat(str(mat_file))

    labels = ensure_list(data["cfg"]["elec_mni"]["label"])
    elec_positions = np.array(data["cfg"]["elec_mni"]["elecpos"], dtype=float)
    aal_labels = ensure_list(data["AAL"]["label"])
    aal_probs = np.array(data["AAL"]["prob"], dtype=float)

    rows = []

    for i in range(len(labels)):
        
        #Strip off [''] from eg: ['TP1'], or [""] form eg: ["TP1"], ["TP'1"] in the variable electrode by the cleane_label function
        electrode = clean_label(labels[i])
        x, y, z = elec_positions[i]
               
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
            "X": x,
            "Y": y,
            "Z": z,
            "Lateralization": lat,
            "Region": region,
        })

    return pd.DataFrame(rows)


def process_subject_dir(subj_dir):
    patient_name = subj_dir.name
    mat_file = subj_dir / "anat" / "elec2atlas.mat"

    if not mat_file.exists():
        return {
            "patient_name": patient_name,
            "status": "missing",
            "df": None,
            "error": None,
        }

    try:
        df_subj = process_subject(mat_file, patient_name)
        return {
            "patient_name": patient_name,
            "status": "ok",
            "df": df_subj,
            "error": None,
        }
    except Exception as e:
        return {
            "patient_name": patient_name,
            "status": "error",
            "df": None,
            "error": str(e),
        }


# =========================
# MAIN
# =========================
def main():
    all_dfs = []

    subject_dirs = sorted(
        [p for p in root_dir.iterdir() if p.is_dir() and p.name.startswith("sub-")],
        key=lambda p: subject_sort_key(p.name),
    )

    max_workers = max(1, (os.cpu_count() or 1) - 1)
    print(f"Processing {len(subject_dirs)} subjects using {max_workers} worker(s)...")

    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(process_subject_dir, subj_dir): subj_dir.name
            for subj_dir in subject_dirs
        }

        for future in as_completed(future_map):
            result = future.result()
            patient_name = result["patient_name"]

            if result["status"] == "missing":
                print(f"[WARNING] Missing: {patient_name}")
                continue

            if result["status"] == "error":
                print(f"[ERROR] {patient_name}: {result['error']}")
                continue

            print(f"Processed {patient_name}")
            all_dfs.append(result["df"])

    if not all_dfs:
        print("No valid subjects were processed. No TSV file was created.")
        return

    # Combine all subjects
    final_df = pd.concat(all_dfs, ignore_index=True)
    final_df["__patient_order"] = final_df["Patient"].map(subject_sort_key)

    # Sort by subject order, then electrode
    final_df = final_df.sort_values(by=["__patient_order", "Electrode"]).reset_index(drop=True)
    final_df = final_df.drop(columns=["__patient_order"])

    # Save
    final_df.to_csv(output_file, index=False, sep="\t")

    print(f"\nSaved final file to:\n{output_file}")


if __name__ == "__main__":
    main()
