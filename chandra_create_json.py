import argparse
import glob
import json
import os
import subprocess


def parse_val(val):
    return None if val.strip().lower() in ("nan", "indef", "none") else float(val)


def main():
    parser = argparse.ArgumentParser(
        description='Script to extract event/region data and create upperlimit JSON files per observation'
    )
    parser.add_argument('-fol', '--data_folder', dest='input_folder', required=True,
                        nargs='+', type=str,
                        help='Path to the object folder(s) or a specific obs_id folder (e.g.: "ASKAP_J1832-0911" or "ASKAP_J1832-0911/29266")')

    parser.add_argument('-pos', '--position', dest='position', required=True,
                        type=str, help='Position of the source in the format "RA DEC"')

    parser.add_argument('-energy_l', '--energy_low', dest='energy_low', required=True,
                        type=float, help='Lowest energy value for which to calculate the flux (in keV, e.g.: 0.5)')

    parser.add_argument('-energy_h', '--energy_high', dest='energy_high', required=True,
                        type=float, help='Highest energy value for which to calculate the flux (in keV, e.g.: 10.0)')

    parser.add_argument('-nH', '--nH', dest='nH', required=True,
                        type=float, help='Assumed hydrogen column density (in units of 1e22)')

    parser.add_argument('-g', '--gamma', dest='PhoIndex', required=True,
                        type=float, help='Assumed photon index of the powerlaw')

    args = parser.parse_args()

    for folder in args.input_folder:
        folder_abs = os.path.abspath(folder)

        # Admite tanto una carpeta obs_id concreta como la carpeta de un objeto con varias obs_id dentro
        if os.path.basename(folder_abs).isdigit():
            source_name = os.path.basename(os.path.dirname(folder_abs))
            obs_dirs = [folder_abs]
        else:
            source_name = os.path.basename(folder_abs)
            obs_dirs = sorted(
                os.path.join(folder_abs, d)
                for d in os.listdir(folder_abs)
                if os.path.isdir(os.path.join(folder_abs, d)) and d.isdigit()
            )

        for obs_dir in obs_dirs:
            obs_id = os.path.basename(obs_dir)
            evt_files = glob.glob(os.path.join(obs_dir, "primary", "*evt2.fits.gz"))
            if not evt_files:
                print(f"[{obs_id}] No *evt2.fits.gz found in primary/. Skipping...")
                continue

            evt_file = evt_files[0]
            print(f"\n=== ObsID {obs_id} ===")

            try:
                # 1. Leer DATE-OBS del archivo evt2
                date_obs = subprocess.run(
                    ["dmkeypar", evt_file, "DATE-OBS", "echo=yes"],
                    capture_output=True, text=True, check=True
                ).stdout.strip().strip("'\"")

                # 2. Ejecutar srcflux
                outroot = os.path.join(obs_dir, f"ul_{obs_id}")
                subprocess.run(["punlearn", "srcflux"], check=True)
                subprocess.run([
                    "srcflux",
                    f"infile={evt_file}",
                    f"pos={args.position}",
                    f"outroot={outroot}",
                    f"bands={args.energy_low}:{args.energy_high}:2.3",
                    "regions=simple",
                    "psfmethod=arfcorr",
                    "absmodel=xstbabs.abs1",
                    f"absparams=abs1.nH={args.nH}",
                    "abund=wilm",
                    "model=xspowerlaw.pow1",
                    f"paramvals=pow1.PhoIndex={args.PhoIndex}",
                    "clobber=yes",
                ], check=True)

                # 3. Extraer las 6 columnas del .flux (solo flujo no absorbido: UMFLUX_CNV)
                flux_file = sorted(glob.glob(f"{outroot}_*.flux"))[0]
                cols = "UMFLUX_CNV,AREA,COUNTS,BG_AREA,BG_COUNTS,EXPOSURE,PSFFRAC"
                res = subprocess.run(
                    ["dmlist", f"{flux_file}[cols {cols}]", "data,clean"],
                    capture_output=True, text=True, check=True
                )
                line = [
                    l.strip() for l in res.stdout.splitlines()
                    if l.strip() and not l.strip().startswith("#")
                ][0]
                ctf, area_s, cts_s, area_b, cts_b, exp, eef = [parse_val(v) for v in line.split()]

                # 4. Guardar JSON dentro de la carpeta obs_id e imprimirlo
                data = {
                    "date_obs": date_obs,
                    "ctf": ctf,
                    "area_s": area_s,
                    "cts_s": cts_s,
                    "area_b": area_b,
                    "cts_b": cts_b,
                    "exp": exp,
                    "eef": eef
                }

                out_json = os.path.join(obs_dir, f"upperlimit_data_{source_name}.json")
                with open(out_json, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4)

                print(f"Saved in: {out_json}")
                print(json.dumps(data, indent=4))

            except Exception as e:
                print(f"[{obs_id}] ERROR: {e}")


if __name__ == "__main__":
    main()