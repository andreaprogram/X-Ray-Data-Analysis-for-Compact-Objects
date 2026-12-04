# 输出计数率到流量的转化因子，用于计算流量上限。
# generate the conversion ratio of count rate to flux, for calculating upper limit

import glob # to search files using paths
import argparse  # to give an argument when executing the script
import re
import os

import xspec as xs

def main():

# ADD THE ARGUMENTS NEEDED FOR THE SCRIPT TO EXECUTE THE get_ctrt_to_flux FUNCTION:
    parser = argparse.ArgumentParser(description='Script to obtain the conversion ratio of count rate to flux')

    parser.add_argument('-src_grp', '--source_groupped', dest='source_groupped', required=True,
                    nargs='+', type=str, help='Path to the grp.pha files for modules a & b (e.g.: "fxt_a_06800000900_ff_01_po_3dc_grp.pha")')
 
    parser.add_argument('-energy_l', '--energy_low', dest='energy_low', required=True,
                        type=float, help='Lowest energy value for which to caluculate the flux (in keV, e.g.: 0.5)')

    parser.add_argument('-energy_h', '--energy_high', dest='energy_high', required=True,
                        type=float, help='Highest energy value for which to caluculate the flux (in keV, e.g.: 10.0)')

    parser.add_argument('-nH', '--nH', dest='nH', required=True,
                        type=float, help='Assumed hydrogen column density (in units of 1e22)')

    parser.add_argument('-g', '--gamma', dest='PhoIndex', required=True,
                        type=float, help='Assumed photon index of the powerlaw')

    args = parser.parse_args()

    def get_ctrt_to_flux(source_spec, energy_l, energy_h, nH, PhoIndex, get_unabs):
            orig_dir = os.getcwd()
            obs_dir = os.path.dirname(os.path.abspath(source_spec))
            spec_name = os.path.basename(source_spec)

            try:
                os.chdir(obs_dir)

                xs.Xset.abund = 'wilm'      #updated ISM abundances
                xs.Fit.statMethod = 'cstat'    #statistic used for parameter estimation of a model when dealing with Poison data 

    # LOAD THE SPECTRUM OF A 'MODEL' OR FAKE SOURCE, REMOVING THE BACKGROUND AND IGNORING THE ENERGIES OUTSIDE THE RANGE OF INTEREST
    # we use the data of a fake source to estimate the effective area and response of our telescope if our source was there
                spec = xs.Spectrum(spec_name)
                spec.ignore('**-%.1f %.1f-**'%(energy_l, energy_h))    # ignore the energies outside energy_l - energy_h
                spec.background = None

    # DEFINE THE THEORETHICAL MODEL WE WOULD EXPECT THE SOURCE SPECTRUM TO FOLLOW

                model = xs.Model('tbabs*cflux*powerlaw')
                if not get_unabs:
                    model = xs.Model('cflux*tbabs*powerlaw')
                model.TBabs.nH.values = nH
                model.cflux.Emin = energy_l
                model.cflux.Emax = energy_h
                model.cflux.lg10Flux = -6.0
                model.powerlaw.PhoIndex = PhoIndex
                model.powerlaw.norm = 1.0
                model.powerlaw.norm.frozen = True       # fix the normalization of the powerlaw to 1.0

    # SIMULATE AN OBSERVATION WHERE THE SOURCE FOLLOWS THE MODEL DEFINED ABOVE
                fakeit_kwargs = {}
                fakeit_kwargs['exposure'] = 10000 #to ensure a big enough sample for the simulation
                fakeit_kwargs['correction'] = 1.0
                fakeit_kwargs['backExposure'] = 1.0
                fakeit_kwargs['fileName'] = 'temp_fake.pha'
                xs.AllData.fakeit(1, xs.FakeitSettings(**fakeit_kwargs)) #fakeit matches the modeled observation to the response of the telescope 

                spec = xs.AllData(1) #loading the simulated spectrum
                spec.ignore('**-%.1f %.1f-**'%(energy_l, energy_h))
                spec.show()
                model.show()
                ctrt = spec.rate[-1]
                flux = 10**(model.cflux.lg10Flux.values[0])
                xs.AllModels.clear()
                xs.AllData.clear()
                return flux/ctrt   # return: units of flux (erg/cm^2/s) per count rate (cts/s)
            finally:
                os.chdir(orig_dir)

    results = []
    for file in args.source_groupped:
        convert_ratio = get_ctrt_to_flux(source_spec=file, # source specrtum (after grppha)
                                    energy_l=args.energy_low,  # lower limit of energy in keV
                                    energy_h=args.energy_high, # upper limit
                                    nH=args.nH,       # assmued NH value（in unit of 1e22）
                                    PhoIndex=args.PhoIndex,  # assumed photon index of the powerlaw
                                    get_unabs=True) # True: measures the upper limit before absorption
    
        results.append(f"Conversion ratio for {file}: {convert_ratio} erg*cm^{{-2}}/count")  # store the conversion ratio of count rate to flux

    print("\n--- CONVERSION RATIOS FOR FOLLOWING PARAMETERS ---")
    print(f"Energy range: {args.energy_low} - {args.energy_high} keV")
    print(f"nH: {args.nH} * 1e22 cm^-2")
    print(f"Photon index: {args.PhoIndex}")
    
    for res in results:
        print(res)
        
if __name__ == "__main__":
    main()

