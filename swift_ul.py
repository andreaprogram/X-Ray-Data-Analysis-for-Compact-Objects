import swifttools.ukssdc.data.SXPS as uds
import argparse
import pandas as pd

parser = argparse.ArgumentParser()
parser = argparse.ArgumentParser(
        description='Script to calculate upper limits in count rate for Swift per observation'
    )
parser.add_argument('-pos', '--position', help='Position of the sourcein RA Dec format')

args = parser.parse_args()

def main():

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
        
        # Discard observations with ObsID starting with '10000', they are piled up observations + Select observations with at least 1ks of observation time on the source
        df = df[(~df['ObsID'].astype(str).str.startswith('10000')) & (df['SourceExposure'] >= 1000)]

        
        print(f"\nResults for individual observations of {args.position} in LSXPS (90% CL) [{len(df)} obs]:")
        cols = ['ObsID', 'StartTime', 'SourceExposure', 'Total_UpperLimit', 'Total_Counts', 'Total_BGCounts']
        with pd.option_context('display.max_rows', None, 'display.max_columns', None, 'display.width', 1000):
            print(df[cols].to_string(index=False))



if __name__ == "__main__":
    main()


