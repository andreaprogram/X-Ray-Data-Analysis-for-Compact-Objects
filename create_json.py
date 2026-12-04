import json
import glob


def read_reg(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()
    for i, line in enumerate(lines):
        if line.strip().startswith("---"):
            cols = lines[i + 1].split()
            return int(float(cols[1])), float(cols[3])  # sum (cts), area


def read_exp(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("EXPOSURE:"):
                return float(line.split(":")[1].strip())


# Function to register data per each module
def register_data(ep_dir, module):
    print(f"------Register data for FXT-{module.upper()}------")
    src_file = glob.glob(f"{ep_dir}/**/src*fxt_{module}.txt", recursive=True)[0]
    bkg_file = glob.glob(f"{ep_dir}/**/bkg*fxt_{module}.txt", recursive=True)[0]
    evt_file = glob.glob(f"evt_data_fxt_{module}_*.txt")[0]

    cts_s, area_s = read_reg(src_file)
    cts_b, area_b = read_reg(bkg_file)
    exp = read_exp(evt_file)

    return {
        "ctf": float(input("Conversion ratio of count rate to flux (erg*cm^{-2}/count): ")),
        "area_s": area_s,
        "cts_s": cts_s,
        "area_b": area_b,
        "cts_b": cts_b,
        "exp": exp
    }


def main():
    source_name = input("Source name: ")
    ep_dir = glob.glob("ep_fxt*")[0]

    data_ab = {
        "a": register_data(ep_dir, "a"),
        "b": register_data(ep_dir, "b")
    }

    out_json = rf'upperlimit_data_{source_name}.json'
    with open(out_json, "w", encoding="utf-8") as file:
        json.dump(data_ab, file, indent=4, ensure_ascii=False)

    print("Data for upper limit calculation stored in", out_json)

    with open(out_json, "r", encoding="utf-8") as ffile:
        loaded_data = json.load(ffile)

    print("--- JSON FILE CONTENT ---")
    print(json.dumps(loaded_data, indent=4))


if __name__ == "__main__":
    main()