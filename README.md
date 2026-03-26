# ConvertLabelling_mat2mia

This script reads `elec2atlas.mat` files from subject folders and creates a single TSV file with electrode coordinates and AAL localization results.

## What you need

- `uv` installed
- Python `3.12.7`
- A dataset directory containing folders named like `sub-01`, `sub-02`, and so on
- Inside each subject folder, an `anat/elec2atlas.mat` file

## Create the virtual environment

Run these commands from the parent project directory:

```powershell
uv venv --python 3.12.7 .venv
.\.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
```

If you are already using an existing `.venv`, just activate it and install the requirements if needed.

## Configure the input dataset

Edit `input_path.json` and replace `path_to_dataset` with the path to your dataset root.

Example:

```json
{
  "input_path": "D:\\your\\dataset\\folder"
}
```

The dataset root should contain the `sub-*` folders.

## Run the script

From inside this `ConvertLabelling_mat2mia` directory:

```powershell
python main.py
```

## Output

The script creates this file in the dataset root:

```text
All_Subjects_AAL_localization.tsv
```

The output contains these columns:

- `Patient`
- `Electrode`
- `X`
- `Y`
- `Z`
- `Lateralization`
- `Region`

## Notes

- Subjects without `anat/elec2atlas.mat` are skipped with a warning.
- If a subject cannot be processed, the script prints an error and continues with the next one.
