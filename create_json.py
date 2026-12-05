import subprocess
import argparse
import glob
import json
import re
import os


def read_reg(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()
    for i, line in enumerate(lines):
        if line.strip().startswith("---"):
            cols = lines[i + 1].split()
            return int(float(cols[1])), float(cols[3])  # sum (cts), area


def read_evt(efile):
    values = ["DATE-OBS", "EXPOSURE"]
    extracted_data = {}

    for v in values:
        result = subprocess.run(
            [f'ftkeypar {efile} {v} && pget ftkeypar value'],
            shell=True, capture_output=True, text=True
        )
        val = result.stdout.strip().strip("'\"")
        print(f"  {v}: {val}")
        extracted_data[v] = val

    return extracted_data["DATE-OBS"], float(extracted_data["EXPOSURE"])


# Function to register data per each module
def register_data(obs_dir, module):
    print(f"------Register data for FXT-{module.upper()}------")

    # Look for cleaned event file in obs_id folder (e.g. fxt_a_06800000900_ff_01_po_cl_3dc.fits)
    evt_files = [
        f for f in sorted(glob.glob(os.path.join(obs_dir, f"fxt_{module}_*_po_cl_*.fits")))
        if re.match(rf"^fxt_{module}_.*_po_cl_[a-z0-9]{{3}}\.fits$", os.path.basename(f), re.IGNORECASE)
    ]
    if not evt_files:
        raise FileNotFoundError(f"No cleaned event file found for module {module} in {obs_dir}")

    efile = evt_files[0]
    print(f"Event file: {os.path.basename(efile)}")
    date_obs, exp = read_evt(efile)

    src_file = glob.glob(os.path.join(obs_dir, f"src*fxt_{module}.txt"))[0]
    bkg_file = glob.glob(os.path.join(obs_dir, f"bkg*fxt_{module}.txt"))[0]

    cts_s, area_s = read_reg(src_file)
    cts_b, area_b = read_reg(bkg_file)

    return {
        "date_obs": date_obs,
        "ctf": float(input("Conversion ratio of count rate to flux (erg*cm^{-2}/count): ")),
        "area_s": area_s,
        "cts_s": cts_s,
        "area_b": area_b,
        "cts_b": cts_b,
        "exp": exp
    }


def main():
    parser = argparse.ArgumentParser(description='Script to extract event/region data and create upperlimit JSON files per observation')
    parser.add_argument('-fol', '--data_folder', dest='input_folder', required=True,
                        nargs='+', type=str, help='Path to the object folder(s) (e.g.: "WD40")')
    args = parser.parse_args()

    folders = sorted(f for pattern in args.input_folder for f in glob.glob(pattern))
    if not folders:
        print(f"No folders found for path: {args.input_folder}")
        return

    for folder in folders:
        folder_abs = os.path.abspath(folder)

        # Support passing either an object folder (e.g. WD40) or a single obs_id folder (e.g. WD40/06800001109)
        if os.path.basename(folder_abs).isdigit():
            source_name = os.path.basename(os.path.dirname(folder_abs))
            obs_dirs = [folder]
        else:
            source_name = os.path.basename(folder_abs)
            obs_dirs = sorted(
                os.path.join(folder, d)
                for d in os.listdir(folder)
                if os.path.isdir(os.path.join(folder, d)) and d.isdigit()
            )

        for obs_dir in obs_dirs:
            print(f"\n=== Processing observation: {obs_dir} ===")

            data_ab = {
                "a": register_data(obs_dir, "a"),
                "b": register_data(obs_dir, "b")
            }

            out_json = os.path.join(obs_dir, f'upperlimit_data_{source_name}.json')
            with open(out_json, "w", encoding="utf-8") as file:
                json.dump(data_ab, file, indent=4, ensure_ascii=False)

            print("Data for upper limit calculation stored in", out_json)

            with open(out_json, "r", encoding="utf-8") as ffile:
                loaded_data = json.load(ffile)

            print("--- JSON FILE CONTENT ---")
            print(json.dumps(loaded_data, indent=4))


if __name__ == "__main__":
    main()

# command from data_FXT: python create_json.py -fol "WD40"