import sys
import os

from prtlib_parse_regions_csv  import parse_region_fabric_csv
from prtlib_external import write_tcl_script, execute_tcl_script

def init_fabulous(project_folder):
    need_init = False
    if not os.path.isfile(os.path.join(project_folder, ".FABulous/pips.txt")):
        print("pips.txt missing")
        need_init = True
    if not os.path.isfile(os.path.join(project_folder, ".FABulous/bel.txt")):
        print("bel.txt missing")
        need_init = True
    if not os.path.isfile(os.path.join(project_folder, ".FABulous/bel.v2.txt")):
        print("bel.v2.txt missing")
        need_init = True
    if need_init:
        print("Running fabric in FABulous", flush=True)
        command  = "run_FABulous_fabric"
        write_tcl_script(command)
        execute_tcl_script(project_folder)


def initialize(project_folder, data):
    print(f"Initializing project for partial reconfiguration")

    # Prepare dictionary with an entry for each region
    region_custpaths = {region: [] for region in data['regions_list']}

    # For each transit path (each is a dict with 'region' and 'path_data')
    for transit_path in data['transit_paths']:
        region = transit_path['region']
        if region not in region_custpaths:
            print(f"Warning: TransitPath for unknown region '{region}', skipping.")
            continue

        nodes = []
        # Flatten path_data rows into nodes: Each row assumed format ["X5Y8", "LC_O"]
        for row in transit_path['path_data']:
            # Extract coordinate and node name
            if len(row) != 2:
                coord = row[0].strip()
                node_name = row[1].strip()
                nodes.append(f"{coord},{node_name}")
            else:
                print(f"Error: Transit path entry invalid: {row}")

        last_node = ""
        for node in nodes:
            if last_node != "":
                ln_name = last_node.split(',')[1]
                n_name = node.split(',')[1]
                custpath_str = last_node + "," + node + ",8," + ln_name + "." + n_name
                region_custpaths[region].append(custpath_str)
            last_node = node
    

    for region, custpaths in region_custpaths.items():
        print(f"Region {region}: {len(custpaths)} pips in transit paths")

    with open(os.path.join(project_folder, ".FABulous/bel.txt")) as f:
        bel_lines = f.read().splitlines()

    with open(os.path.join(project_folder, ".FABulous/bel.v2.txt")) as f:
        bel_v2_lines = f.read().splitlines()

    with open(os.path.join(project_folder, ".FABulous/pips.txt")) as f:
        pip_lines = f.read().splitlines()

    # Prepare per-region lists
    bels_per_region = {region: [] for region in data['regions_list']}
    belv2_per_region = {region: [] for region in data['regions_list']}
    pips_per_region = {region: [] for region in data['regions_list']}

    shared_bels_coords = set()
    for row in data['shared_bels']:
        if row:
            coord = (row[0].strip(),row[1].strip()) #tupel of coords and layer
            if coord:
                shared_bels_coords.add(coord)

    domains = data['domains']  # dict: region -> set of coords of all tiles in that region

    # Process bel.txt
    for line in bel_lines:
        if not line or line.startswith('#'):
            continue
        coord = line.split(',')[0].strip()
        layer = line.split(',')[3].strip()
        # Assign to regions that have this coord or to all if shared
        for reg, coords_set in domains.items():
            if coord in coords_set or (coord,layer) in shared_bels_coords:
                bels_per_region[reg].append(line)

    # Process bel.v2.txt
    line_iter = iter(bel_v2_lines)
    for line in line_iter:
        if not line or line.startswith('#'):
            continue
        if line.startswith("BelBegin"):
            coord = line.split(',')[1].strip()
            layer = line.split(',')[2].strip()

            

            if (coord,layer) in shared_bels_coords:  # Add to all regions
                while line != "BelEnd":
                    for reg in data['regions_list']:
                        belv2_per_region[reg].append(line)
                    line = next(line_iter, None)
                for reg in data['regions_list']:
                    belv2_per_region[reg].append("BelEnd")
            else:
                for reg, coords_set in domains.items(): #  Find right region to add to
                    if coord in coords_set:
                        while line != "BelEnd":
                            belv2_per_region[reg].append(line)
                            line = next(line_iter, None)
                        belv2_per_region[reg].append("BelEnd")

    # Process pips.txt
    for line in pip_lines:
        if not line or line.startswith('#'):
            continue
        parts = line.split(',')
        if len(parts) < 3:
            continue
        coord_start = parts[0]
        coord_end = parts[2]
        # Check if line is in any custom path per region
        found_in_custpath = False
        for reg, custpaths in region_custpaths.items():
            if line in custpaths:
                pips_per_region[reg].append(line)
                found_in_custpath = True

        if not found_in_custpath:
            for reg, coords_set in domains.items():
                if coord_start in coords_set and coord_end in coords_set:
                    pips_per_region[reg].append(line)

    # Write output files per region
    print("Writing region dependent file versions: pips.txt, bel.txt, bel.v2.txt")
    os.makedirs(project_folder, exist_ok=True)
    for region in data['regions_list']:
        with open(os.path.join(project_folder, f".FABulous/bel_{region}.txt"), "w") as f:
            f.write("\n".join(bels_per_region[region]))
        with open(os.path.join(project_folder, f".FABulous/bel.v2_{region}.txt"), "w") as f:
            f.write("\n".join(belv2_per_region[region]))
        with open(os.path.join(project_folder, f".FABulous/pips_{region}.txt"), "w") as f:
            f.write("\n".join(pips_per_region[region]))

    print("Initialization complete.")


if __name__ == '__main__':
    project_folder = sys.argv[1]

    csvfile  = project_folder + "/regions.csv"
    if not os.path.isfile(csvfile):
        raise FileNotFoundError(f"regions.csv file not found in {project_folder}")
    data = parse_region_fabric_csv(csvfile)

    init_fabulous(project_folder)

    initialize(project_folder, data)