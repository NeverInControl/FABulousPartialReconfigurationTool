import sys
import os
import subprocess

from prtlib_parse_regions_csv  import parse_region_fabric_csv
from prtlib_pips_bel_management import switch_region

def gen_partial_bitstream(project_folder, design, region, data):
    if region not in data['regions_list']:
        print(f"Error: Unknown region {region}")
        return
    print(f"Generating Bitstream")
    if not switch_region(project_folder + "/.FABulous", region, data['regions_list']):
        return
    path = os.path.join(project_folder, "user_design")
    design_file = os.path.join(path, design)

    if not os.path.exists(design_file):
        print(f"Error: {design_file} not found")
        return
    
    print("", flush = True)

    name, ext = os.path.splitext(design)

    runCmd = ["yosys",
                  "-p", f"synth_fabulous -top top_wrapper -json {path}/{name}_{region}.json",
                  f"{design_file}",
                  f"{path}/top_wrapper_{region}.v", ]
    try:
        subprocess.run(runCmd, check=True)
    except subprocess.CalledProcessError:
        print("Error: Synthesis failed")
        return
    
    runCmd = [f"FAB_ROOT={project_folder}",
                          f"nextpnr-generic",
                          "--uarch", "fabulous",
                          "--json", f"{path}/{name}_{region}.json",
                          "-o", f"fasm={path}/{name}_{region}.fasm",
                          "--verbose"]
    try:
        subprocess.run(" ".join(runCmd), stdout=sys.stdout,
            stderr=subprocess.STDOUT, check=True, shell=True)
    except subprocess.CalledProcessError:
        print("Error: Place and route failed")
        return
    
    print()

    #switch back to original to avoid confusion and dont mess with FABulous components
    if not switch_region(project_folder + "/.FABulous", "original", data['regions_list']):
        return
    
    file_path = f"{path}/{name}_{region}.fasm"
    prt_mark = f"#PRT Region: {region}\n"

    with open(file_path, "r") as f:
        lines = f.readlines()

    lines.insert(0, prt_mark)

    with open(file_path, "w") as f:
        f.writelines(lines)

    print()
    print(f"FASM file for {design} on region {region} sucessfully created")



if __name__ == '__main__':
    project_folder = sys.argv[1]

    csvfile  = project_folder + "/regions.csv"
    if not os.path.isfile(csvfile):
        raise FileNotFoundError(f"regions.csv file not found in {project_folder}")
    data = parse_region_fabric_csv(csvfile)

    gen_partial_bitstream(project_folder, sys.argv[2], sys.argv[3], data)