# 1) Useful scripts for FXT data
## get_event_data.py
Input: 
- folder containing the level 1 FXT's data

Output:
- observation date, ra & dec of the source, exposure time for each event file found.
  *Can be written in a .txt file
  
## file_prep.py
COMMAND: python file_prep.py -fol "OBJETO/*/ep_fxt*" -ra <RA> -dec=-<DEC> -group_min 25
Input: 
- folder containing the level 1 FXT's data
  
  IMPORTANT: there must be src and bkg region files stored in the fxt/products folder with the naming convention: src_reg/bkg_reg_{product_file_name}
- ra and dec (in degrees) for given source
- optional: groupping for the spectrum files (int number)

Output:
- FXT's level 2 data files
- grp.pha file with the src.pha, bkg.pha, src.rmf, src.arf files to be used in XSPEC.
  By default, the output files will be stored at the same directory one is executing the script at.
  
# 2) To compute flux upper limits 
## cts_to_flux.py
COMMAND: python cts_to_flux.py -src_grp OBJETO/*/*_grp.pha -energy_l 0.5 -energy_h 10.0 -nH <NH_1e22> -g <GAMMA>
Input: 
- FXT-a and FXT-b grp.pha (no groupping in general)
- lowest and higher energy values for which to calculate the flux (keV)
- nH  (column density in units of 1e22)
- gamma (photon index value)

  
Output:
- Convertion ratio = Flux/Counts , per each module (a/b)

## create_json.py

Input:
- name of the source

  For each module a/b:
- photon counts to flux ratio convertion
- area of the src/bkg region
- counts of the src/bkg region
- exposure time

Output:
- upperlimit_data_{source}.json file containing all the information for both modules

## upperlimit.py
Input:
- upperlimit_data_{source}.json

Output:
- X-ray upperlimit for the source 


## Current workflow
1) get_event_data.py
2) file_prep.py
3) cts_to_flux.py
4) create_json.py
5) upperlimit.py

# 3) To calculate the flux
## get_flux.py
Input:
- groupped spectrum files for FXTa and FXTb (.pha)
- lowest and higher energy values for which to calculate the flux (keV)
- nH  (column density in units of 1e22)
- gamma (photon index value)

Output:
- Combined X-ray flux for given parameters

