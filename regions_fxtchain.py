import subprocess  # to execute shell commands
import glob        # to search files using paths
import argparse    # to give arguments when executing the script
import tempfile    # for temporary working directory / Tcl fallback
import shutil
import re
import os

# COMMAND: python regions.py -fol "OBJETO/*/ep_fxt*" -ra <RA> -dec=-<DEC>

DS9_PATH = r"C:\Users\Lenovo\AppData\Local\Programs\SAOImageDS9\ds9.exe"  # path to the DS9 executable


def find_products_fits(input_folder):
    """Find all .fits files inside any 'products' folder under input_folder (at any depth)."""
    # Supports both exact paths and wildcards (e.g. "ep_fxt_*")
    roots = sorted(glob.glob(input_folder))
    if not roots and os.path.isdir(input_folder):
        roots = [input_folder]

    fits_files = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dirpath, _, filenames in os.walk(root):
            if os.path.basename(dirpath).lower() == "products":
                for fname in sorted(filenames):
                    if fname.lower().endswith(".fits"):
                        fits_files.append(os.path.join(dirpath, fname))

    return fits_files


def save_stats_native(pfile_abs, reg_abs, out_txt):
    """Try DS9's native '-region analysis stats save' inside a temporary folder."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        ds9 = [
            DS9_PATH, pfile_abs,
            "-sleep", "3",  # wait for the event file to be binned before loading the region
            "-region", "load", reg_abs,
            "-region", "select", "all",
            "-region", "analysis", "stats",
            "-sleep", "1",
            "-region", "analysis", "stats", "save",
            "-region", "analysis", "stats", "close",
            "-exit",
        ]
        try:
            subprocess.run(ds9, cwd=tmp_dir, timeout=25, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return False

        generated = [
            os.path.join(tmp_dir, f)
            for f in os.listdir(tmp_dir)
            if os.path.isfile(os.path.join(tmp_dir, f)) and os.path.getsize(os.path.join(tmp_dir, f)) > 0
        ]
        if generated:
            shutil.move(generated[0], out_txt)
            return True

    return False


def save_stats_tcl(pfile_abs, reg_abs, out_txt):
    """Fallback: capture the exact text of DS9's Statistics window via Tcl."""
    products_dir = os.path.normpath(os.path.dirname(pfile_abs))
    pfile_name = os.path.basename(pfile_abs)
    reg_name = os.path.basename(reg_abs)
    out_posix = os.path.abspath(out_txt).replace("\\", "/")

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
    if {{[dump_stats . {{{out_posix}}}]}} {{ break }}
    after 200
}}
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".tcl", delete=False, encoding="utf-8") as tmp_tcl:
        tmp_tcl.write(tcl_code)
        tcl_file = tmp_tcl.name

    tcl_posix = os.path.abspath(tcl_file).replace("\\", "/")

    ds9 = [
        DS9_PATH, pfile_name,
        "-sleep", "3",  # wait for the event file to be binned before loading the region
        "-region", "load", reg_name,
        "-region", "select", "all",
        "-region", "analysis", "stats",
        "-sleep", "1",
        "-tcl", f"source {{{tcl_posix}}}",
        "-region", "analysis", "stats", "close",
        "-exit",
    ]

    try:
        subprocess.run(ds9, cwd=products_dir, timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return os.path.isfile(out_txt) and os.path.getsize(out_txt) > 0
    except subprocess.TimeoutExpired:
        return False
    finally:
        if os.path.exists(tcl_file):
            os.remove(tcl_file)




def main():

    # 1. ARGUMENTS: FOLDER AND SOURCE COORDINATES
    parser = argparse.ArgumentParser(
        description="Create source/background regions, save DS9 Analysis -> Statistics as .txt, and print photons & area."
    )
    parser.add_argument('-fol', '--data_folder', dest='input_folder', required=True,
                        type=str, help='Any folder containing products/ subfolders (e.g. "data/ASKAP_..." or "ep_fxt_*")')
    parser.add_argument('-ra', '--ra', dest='ra', required=True,
                        type=str, help='Right Ascension of the source in deg (ej: 279.5308)')
    parser.add_argument('-dec', '--dec', dest='dec', required=True,
                        type=str, help='Declination of the source in deg (ej: -7.9346)')

    args = parser.parse_args()

    if not os.path.isfile(DS9_PATH):
        print(f"Error: DS9 not found at {DS9_PATH}")
        return

    products_files = find_products_fits(args.input_folder)

    if not products_files:
        print(f"No .fits files found inside any 'products' folder under: {args.input_folder}")
        return

    for pfile in products_files:
        pfile_abs = os.path.abspath(pfile).replace("\\", "/")
        products_dir = os.path.dirname(pfile_abs)
        fits_name = os.path.basename(pfile_abs)[:-len(".fits")]

        # Extract module tag (fxt_a or fxt_b) for the .txt filename
        match = re.search(r"(fxt_[ab])", fits_name, re.IGNORECASE)
        module_tag = match.group(1).lower() if match else fits_name

        print(f"\nFound file: {pfile_abs}")

        # 2. DEFINE AND WRITE THE REGIONS: SOURCE = CIRCLE 1', BACKGROUND = ANNULUS 2' - 4'
        regions = {
            "src": f"circle({args.ra},{args.dec},1')",
            "bkg": f"annulus({args.ra},{args.dec},2',4')",
        }

        for reg_type, shape in regions.items():
            reg_file = f"{products_dir}/{reg_type}_reg_{fits_name}"
            with open(reg_file, "w") as f:
                f.write("# Region file format: DS9 version 4.1\n")
                f.write("global color=green\n")
                f.write("fk5\n")
                f.write(f"{shape}\n")
            print(f"  Saved region: {reg_file}")

"""
            # 3. SAVE DS9 ANALYSIS -> STATISTICS AS .TXT (e.g. src_reg_fxt_a.txt)
            out_txt = f"{products_dir}/{reg_type}_reg_{module_tag}.txt"
            if os.path.exists(out_txt):
                os.remove(out_txt)

            ok = save_stats_native(pfile_abs, reg_file, out_txt)
            if not ok:
                ok = save_stats_tcl(pfile_abs, reg_file, out_txt)

            if ok:
                print(f"  Saved stats:  {out_txt}")
            else:
                print(f"  [{reg_type.upper()}] [Error] No se pudieron guardar las stats en DS9")
"""


if __name__ == "__main__":
    main()