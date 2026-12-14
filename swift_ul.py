import swifttools.ukssdc.data.SXPS as uds
import argparse
import pandas as pd
import requests
import re
import json 

parser = argparse.ArgumentParser(
        description='Script to calculate upper limits in count rate for Swift per observation'
    )

parser.add_argument('-src_name', '--source_name', dest='source_name', required=True,
                    type=str, help='Name of the source')

parser.add_argument('-pos', '--position', help='Position of the sourcein RA Dec format')

parser.add_argument('-out_en_range', '--output_energy_range', dest='energy_range', required=True,
                    type=str, help='Output energy range in keV formatted as Emin-Emax (e.g., 0.5-10.0; WebPIMMS valid range: 0.01-100 keV)')

parser.add_argument('-nH', '--nH', dest='nH', required=True,
                    type=float, help='Galactic hydrogen column density in units of 1e22 cm^-2 (e.g., 0.15 for 1.5e21 cm^-2)')

parser.add_argument('-g', '--gamma', dest='PhoIndex', required=True,
                    type=float, help='Assumed power-law photon index Gamma (dimensionless, e.g., 2.0)')


args = parser.parse_args()



def get_unabsorbed_flux(count_rate, out_energy, nh_1e22, gamma, redshift='none', in_energy='default'):
    url = "https://heasarc.gsfc.nasa.gov/cgi-bin/Tools/w3pimms/w3pimms.pl"
    
    # Convert nH from units of 1e22 cm^-2 to cm^-2 as expected by WebPIMMS
    nh_cm2 = nh_1e22 * 1e22

    # Exact form field names extracted from w3pimms.pl HTML
    payload = {
        'from': 'SWIFT/XRT/PC Count Rate',  # Convert From
        'sat': 'FLUX',                      # Into
        'dummy': 'Unabsorbed Flux',         # Sub-option for FLUX (Unabsorbed Flux)
        'range': in_energy,                 # Input Energy Range (low-high): 'default' (0.3-10 keV)
        'etype': 'kev',                     # Input Units: keV
        'orange': out_energy,               # Output Energy Range (low-high): e.g., '0.5-10.0'
        'otype': 'kev',                     # Output Units: keV
        'flusso': str(count_rate),          # Source Flux / Count Rate
        'nh': f"{nh_cm2:.4e}",              # Galactic nH in cm^-2
        'red': str(redshift),               # Redshift ('none' or numeric value)
        'nhi': 'none',                      # Intrinsic nH ('none' or numeric value)
        'model': 'Power Law',               # Model of Source
        'gama': str(gamma),                 # Photon Index (for Power Law)
        'solar': '1.0 Solar Abundance'      # Required by CGI form validation
    }

    response = requests.post(url, data=payload, timeout=15)
    response.raise_for_status()

    # Check if WebPIMMS returned a form validation error
    err_match = re.search(r'class=["\']?pimmserror["\']?[^>]*>(.*?)</', response.text, re.IGNORECASE | re.DOTALL)
    if err_match:
        clean_err = re.sub(r'<[^>]+>', ' ', err_match.group(1)).strip()
        raise ValueError(f"WebPIMMS validation error: {clean_err}")

    # Extract the numeric value from "PIMMS predicts an unabsorbed flux (...) of X.XXXE-XX ergs/cm/cm/s"
    match = re.search(r'an unabsorbed flux\s*\([^)]+\)\s*of\s*([0-9.eE+-]+)', response.text, re.IGNORECASE)
    if not match:
        raise ValueError("Could not extract unabsorbed flux from WebPIMMS response.")
    
    return float(match.group(1))


def main():

# 1. REQUEST UPPER LIMITS IN COUNT RATE FROM LSXPS (90% CL)

    ul = uds.getUpperLimits(
        position=args.position,
        cat='LSXPS',
        bands=['total'],
        whichData='all',    
        sigma=1.282,        # 1.282 sigmas is equivalent to 90% CL
        silent=False
    )

    if 'ULData' not in ul:
        print("No data found in LSXPS:", ul)
    else:
        if 'DetData' in ul:
            print("Near detection data:")
            print(ul['DetData'])


    # Load all the data
        df = ul['ULData']
        
        print(f"\nAll raw observations found in LSXPS for {args.position} [{len(df)} total]:")
        raw_cols = ['ObsID', 'StartTime', 'SourceExposure', 'Total_UpperLimit', 'Total_Counts', 'Total_BGCounts']
        with pd.option_context('display.max_rows', None, 'display.max_columns', None, 'display.width', 1000):
            print(df[raw_cols].to_string(index=False))

        # Discard observations with ObsID starting with '10000', they are piled up observations + Select observations with at least 1ks of observation time on the source
        df = df[(~df['ObsID'].astype(str).str.startswith('10000')) & (df['SourceExposure'] >= 1000)]

        
#2. CONVERT THE COUNT RATE UPPER LIMITS TO FLUX UPPER LIMITS USING WEBPIMMS
        print(f"\nQuerying WebPIMMS for {len(df)} observations...")
            
        df['Unabsorbed_Flux_UL'] = df['Total_UpperLimit'].apply(
            lambda cr: get_unabsorbed_flux(
                count_rate=cr,
                out_energy=args.energy_range,
                nh_1e22=args.nH,
                gamma=args.PhoIndex
            )
        )

        print(f"\nResults for individual observations of {args.position} in LSXPS (90% CL) ------ Flux UL in {args.energy_range} keV with PL model nH={args.nH}*e22, g={args.PhoIndex} [{len(df)} obs]:")
        cols = ['ObsID', 'StartTime', 'SourceExposure', 'Total_UpperLimit', 'Total_Counts', 'Total_BGCounts', 'Unabsorbed_Flux_UL']
        with pd.option_context('display.max_rows', None, 'display.max_columns', None, 'display.width', 1000):
            print(df[cols].to_string(index=False))

# 3. SAVE THE UPPER LIMIT DATA TO A JSON FILE
        df_json = df[['ObsID', 'StartTime', 'SourceExposure', 'Total_UpperLimit', 'Unabsorbed_Flux_UL']].rename(columns={
            'ObsID': 'obs_id',
            'StartTime': 'obs_date',
            'SourceExposure': 'exposure',
            'Total_UpperLimit': 'UL',
            'Unabsorbed_Flux_UL': 'unabsorbed_flux'
        })
        
        safe_name = args.source_name.strip().replace(" ", "_")
        output_file = f"{safe_name}_upperlimit_data_swift.json"
        
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(df_json.to_dict(orient="records"), f, indent=4)
            
        print(f"\nSaved JSON results to {output_file}")

if __name__ == "__main__":
    main()


