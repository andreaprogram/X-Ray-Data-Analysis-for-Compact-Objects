from scipy.special import gammainc, gammaincc, gammaincinv

import re
import argparse
import json

parser = argparse.ArgumentParser(description='Script to obtain the upperlimit for the source')

parser.add_argument('-d', '--data', dest='data_file', required=True,
                    type=str, nargs='+', help='Path to the .json file containing data  (e.g.: "upperlimit_data_ASKAP.json")')
 
args = parser.parse_args()

for data_file in args.data_file:
    source_name = re.search(rf'upperlimit_data_(.*)\.json', data_file).group(1)

    with open(data_file, "r", encoding="utf-8") as file:
        upperlimit_data = json.load(file)

    nevts_src = upperlimit_data["cts_s"]
    alpha = upperlimit_data["area_s"] / upperlimit_data["area_b"]
    nevts_back= upperlimit_data["cts_b"]
    expo_time = upperlimit_data["exp"]
    ctrt_to_unabsflux = upperlimit_data["ctf"]
    extracted_energy_function = upperlimit_data["eef"]

    CL = 0.9

    N = nevts_src
    B = nevts_back*alpha
    C_1 = gammaincc(N+1, B)
    sC_1 = gammainc(N+1, B)
    part1 = gammaincinv(N+1, CL*C_1 + sC_1)
    UL = part1 - B
    unabsflux_UL_combined = UL / (expo_time*extracted_energy_function/ctrt_to_unabsflux)

    print(f'X-ray flux upper limit for {source_name} ({data_file}): {unabsflux_UL_combined} erg*cm^-2*s^-1 (90% confidence level)')