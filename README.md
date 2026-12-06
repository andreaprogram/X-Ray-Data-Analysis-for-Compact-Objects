# Scripts for EP-FXT data upper limit calculation

**------------------------------------ To run locally: --------------------------------------------**
## regions_fxtchain.py
Takes the FITS files in fxt/products and creates source and background region files for each using ds9.

By default, those regions are a 1' circle for the source and a 2'-4' annulus for the background, both centered around the given coordinates.

Input:
- folder containing the level 1 FXT's data
- RA DEC in degrees of the source

Output
- src(bkg)_{FITS file name} region files, stored in fxt/products

COMMAND: *python regions_fxtchain.py -fol " " -ra -dec*

## cleaned_stats.py
Takes the cleaned event files (Level 3 FITS produced by *fxtchain*) and the regions created by *regions_fxtchain.py* and opens both in ds9. Applies a binning filter over the energy channels so that the plotted photons are only those whose energy is in the desired energy range (0.5-10.0 keV), then saves the Analysis/Statistics files as .txt.

Input:
- folder containing the cleaned FITS files and region files for the source.
  The expected structure for such is *object_name/obs_id/*.

Output:
- src(bkg)_reg_fxt_a(b).txt, i.e. the Analysis/Statistics for each cleaned event file
  
  By default, this files will be stored in the same folder as the FITS and region files.

COMMAND: *python cleaned_stats.py -fol*



**------------------------------------------- To run in Ladon: ------------------------------------------------**
## file_prep.py
Runs *fxtchain* using the region files generated with *regions_fxtchain.py* and groups the source spectrum .pha with its corresponding background, response, and effective area files by *grppha*. 

Input: 
- folder containing the level 1 FXT's data
  
  IMPORTANT: there must be src and bkg region files stored in the fxt/products folder with the naming convention: src_reg/bkg_reg_{product_file_name}
- ra and dec (in degrees) for given source
- optional: groupping for the spectrum files (int number)

Output:
- FXT's level 2 data files
- grp.pha file with the src.pha, bkg.pha, src.rmf, src.arf files to be used in XSPEC.
  By default, the output files will be stored at the parent directory of the folder containing the Level 1 data (namely, *ep_fxt...*)

COMMAND: *python file_prep.py -fol* "source/*/ep_fxt*" *-ra -dec  -group_min (optional)*


## cts_to_flux.py
*COMMAND: python cts_to_flux.py -src_grp source/*/*_grp.pha -energy_l 0.5 -energy_h 10.0 -nH <NH_1e22> -g <GAMMA>*
Estimates the flux/photon_counts_rate ratio. 
Input: 
- FXT-a and FXT-b grp.pha (no groupping in general)
- lowest and higher energy values for which to calculate the flux (keV)
- nH  (column density in units of 1e22)
- gamma (photon index value)

  
Output:
- Convertion ratio = Flux/Counts , per each module (a/b)

COMMAND: *python cts_to_flux.py -src_grp -energy_l -energy_h -nH -g*

## create_json.py
Creates a .json file containing the necessary information for the upper limit calculation.
Input:
- folder containing the cleaned event files produced by *fxtchain* and all the corresponding src(bkg)_reg_fxt_a(b).txt files  

  For each module a/b:
- photon counts to flux ratio convertion (given by *cts_to_flux.py*)

Output:
- upperlimit_data_{source}.json file containing
  area of the src/bkg region
  counts of the src/bkg region
  exposure time
  observation date
  for each module a/b

COMMAND: *python create_json.py -fol*

## upperlimit.py
Input:
- upperlimit_data_{source}.json

Output:
- X-ray upperlimit for the source 

COMMAND: *python upperlimit.py -d* 

## Current workflow
1) regions_fxtchain.py
2) file_prep.py
3) cleaned_stats.py
4) cts_to_flux.py
5) create_json.py
6) upperlimit.py

# 3) To calculate the flux
## get_flux.py
Input:
- groupped spectrum files for FXTa and FXTb (.pha)
- lowest and higher energy values for which to calculate the flux (keV)
- nH  (column density in units of 1e22)
- gamma (photon index value)

Output:
- Combined X-ray flux for given parameters


-----------------------------
## get_event_data.py
Input: 
- folder containing the level 1 FXT's data

Output:
- observation date, ra & dec of the source, exposure time for each event file found.
  *Can be written in a .txt file
