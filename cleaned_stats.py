import argparse    # Parse command-line arguments (-fol / --data_folder)
import subprocess  # Launch SAOImageDS9 from Python
import tempfile    # Create auto-cleaned temporary folders for DS9 output and Tcl helper
from pathlib import Path  # Modern, clean path handling and file searching

# Path to the local SAOImageDS9 executable on Windows
DS9_PATH = r"C:\Users\Lenovo\AppData\Local\Programs\SAOImageDS9\ds9.exe"

# EP-FXT Pulse Invariant (PI) channels corresponding to 0.5 - 10.0 keV (from fxte2pi)
PI_MIN = 73    # 0.5 keV
PI_MAX = 925   # 10.0 keV


def find_fits_files(input_folder):
    """Find all cleaned FXT event FITS files inside object/obs_id/ folders."""
    target = Path(input_folder)
    # Use the literal folder if it exists; otherwise treat input_folder as a relative wildcard
    roots = [target] if target.exists() else sorted(Path().glob(input_folder))

    fits_files = []
    for root in roots:
        if root.is_dir():
            for p in sorted(root.rglob("fxt_[ab]_*_cl_*.fits")):
                # Skip any raw ep_fxt_* subfolders if present
                if not any(part.lower().startswith("ep_fxt_") for part in p.parts):
                    fits_files.append(p)
    return fits_files


def save_stats_native(fits_posix, reg_posix, out_txt):
    """Extract region statistics using DS9's built-in '-region analysis stats save'."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        ds9_cmd = [
            DS9_PATH, fits_posix,                       # Open the event FITS file
            "-bin", "filter", f"PI={PI_MIN}:{PI_MAX}",  # Filter events to 0.5 - 10.0 keV
            "-sleep", "3",                              # Wait for event binning to finish
            "-region", "load", reg_posix,               # Load the src or bkg region
            "-region", "select", "all",                 # Select all regions in the file
            "-region", "analysis", "stats",             # Open Analysis -> Statistics
            "-sleep", "1",                              # Wait for stats calculation
            "-region", "analysis", "stats", "save",     # Save stats table to tmp_dir
            "-region", "analysis", "stats", "close",    # Close the stats window
            "-exit",                                    # Quit DS9
        ]
        try:
            subprocess.run(ds9_cmd, cwd=tmp_dir, timeout=25,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return False

        # Copy the non-empty file created by DS9 into out_txt (tmp_dir is auto-deleted after)
        generated = [f for f in Path(tmp_dir).iterdir() if f.is_file() and f.stat().st_size > 0]
        if generated:
            out_txt.write_bytes(generated[0].read_bytes())
            return True
    return False


def save_stats_tcl(fits_posix, reg_posix, out_txt):
    """Fallback method: scrape the text from DS9's Statistics window via Tcl."""
    tcl_code = f"""proc dump_stats {{w out}} {{
    if {{[winfo class $w] eq "Text"}} {{
        set t [string trim [$w get 1.0 end-1c]]
        if {{$t ne "" && ([string first "surf_bri" $t] >= 0 || [string first "npix" $t] >= 0)}} {{
            set fp [open $out w]
            puts $fp $t
            close $fp
            return 1
        }}
    }}
    foreach c [winfo children $w] {{
        if {{[dump_stats $c $out]}} {{ return 1 }}
    }}
    return 0
}}
for {{set i 0}} {{$i < 20}} {{incr i}} {{
    update
    if {{[dump_stats . {{{out_txt.as_posix()}}}]}} {{ break }}
    after 200
}}
"""
    # Store the helper Tcl script in an auto-cleaned temporary folder
    with tempfile.TemporaryDirectory() as tmp_dir:
        tcl_path = Path(tmp_dir) / "dump_stats.tcl"
        tcl_path.write_text(tcl_code, encoding="utf-8")

        ds9_cmd = [
            DS9_PATH, fits_posix,
            "-bin", "filter", f"PI={PI_MIN}:{PI_MAX}",
            "-sleep", "3",
            "-region", "load", reg_posix,
            "-region", "select", "all",
            "-region", "analysis", "stats",
            "-sleep", "1",
            "-tcl", f"source {{{tcl_path.as_posix()}}}",  # Run the Tcl window scraper
            "-region", "analysis", "stats", "close",
            "-exit",
        ]
        try:
            subprocess.run(ds9_cmd, cwd=str(out_txt.parent), timeout=30,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return out_txt.is_file() and out_txt.stat().st_size > 0
        except subprocess.TimeoutExpired:
            return False


def main():
    # 1. Parse command-line arguments
    parser = argparse.ArgumentParser(
        description="Save DS9 Analysis -> Statistics (0.5-10 keV) as .txt files."
    )
    parser.add_argument("-fol", "--data_folder", dest="input_folder", required=True, type=str,
                        help="Folder or relative wildcard containing object/obs_id/ subfolders.")
    args = parser.parse_args()

    # 2. Check that DS9 exists at the configured path
    if not Path(DS9_PATH).is_file():
        print(f"Error: DS9 not found at {DS9_PATH}")
        return

    # 3. Locate all cleaned FITS files
    fits_files = find_fits_files(args.input_folder)
    if not fits_files:
        print(f"No cleaned fxt_*_cl_*.fits files found under: {args.input_folder}")
        return

    # 4. Process each FITS file alongside its src/bkg regions in the same obs_id folder
    for fits_path in fits_files:
        fits_path = fits_path.resolve()
        obs_dir = fits_path.parent
        # Filename always starts with "fxt_a" or "fxt_b"
        module_tag = fits_path.name[:5].lower()

        print(f"\nFound file: {fits_path.as_posix()} (PI={PI_MIN}:{PI_MAX})")

        for reg_type in ("src", "bkg"):
            # Match src_reg_fxt_a* / bkg_reg_fxt_a* inside obs_dir (ignoring .txt outputs)
            reg_matches = [
                p for p in sorted(obs_dir.glob(f"{reg_type}_reg_{module_tag}*"))
                if p.is_file() and p.suffix.lower() != ".txt"
            ]
            if not reg_matches:
                print(f"  [{reg_type.upper()}] Region file not found in {obs_dir.as_posix()}")
                continue

            reg_path = reg_matches[0].resolve()
            out_txt = obs_dir / f"{reg_type}_reg_{module_tag}.txt"
            out_txt.unlink(missing_ok=True)  # Remove outdated .txt if re-running

            # Extract DS9 statistics (native export first, Tcl fallback if needed)
            ok = save_stats_native(fits_path.as_posix(), reg_path.as_posix(), out_txt)
            if not ok:
                ok = save_stats_tcl(fits_path.as_posix(), reg_path.as_posix(), out_txt)

            if ok:
                print(f"  Saved stats: {out_txt.as_posix()}")
            else:
                print(f"  [{reg_type.upper()}] [Error] Could not save DS9 stats")


if __name__ == "__main__":
    main()