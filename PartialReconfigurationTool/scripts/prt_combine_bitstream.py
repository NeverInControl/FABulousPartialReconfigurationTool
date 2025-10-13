import sys
import os
import re

from prtlib_parse_regions_csv import parse_region_fabric_csv
from prtlib_external import write_tcl_script, execute_tcl_script

def check_pair_in_sublists(list_of_lists, pair):
    first, second = pair
    for sublist in list_of_lists:
        if first in sublist:
            return second in sublist
    return False

def calc_shift(prt_mark_region, region, domains):
    for reg, coords_set in domains.items():
        #print(reg, "___:___", coords_set)
        if reg == prt_mark_region:
            anker0 = sorted(coords_set)[0]
            #print("anker0", reg, "___:___", sorted(coords_set))
        if reg == region:
            anker1 = sorted(coords_set)[0]
            #print("anker1", reg, "___:___", sorted(coords_set))
    
    match = re.match(r"X(\d+)Y(\d+)", anker0)
    x0, y0 = map(int, match.groups())
    match = re.match(r"X(\d+)Y(\d+)", anker1)
    x1, y1 = map(int, match.groups())
    return x1-x0,y1-y0

def shift_line(altered_line, shift):
    if shift == (0,0):
        return altered_line
    coord = altered_line.split('.')[0]
    rest = altered_line[len(coord):]
    x,y = shift
    match = re.match(r"X(\d+)Y(\d+)", coord)
    x_old, y_old = map(int, match.groups())
    y_new = y_old + y
    x_new = x_old + x
    return f"X{x_new}Y{y_new}{rest}"

def combine_bitstream_smart(project_folder, data, args):
    success = True

    output = args[0]

    output_name, output_ext = os.path.splitext(output)
    if output_ext != ".bin":
        print("Error: .bin file as output needed")
        return
    temp_output = output_name + ".fasm"

    shared_bels_coords = set()
    for row in data['shared_bels']:
        if row:
            coord = (row[0].strip(),row[1].strip(),row[2].strip()) #tupel of coords, layer, region
            if coord:
                shared_bels_coords.add(coord)
    domains = data['domains']  # dict: region -> set of coords of all tiles in that region

    print(f"Combining Bitstreams")
    
    fasm_list = []
    for i in range(len(args)):
        if args[i].startswith('-'):
            fasm_list.append((args[i+1],args[i][1:])) #tupel of (A.fasm,RegionA)
    combined = []
    for fasm,region in fasm_list:
        if region not in data['regions_list']:
            print(f"Error: Unknown region {region}")
            return
        print(f"Parsing region {region}")
        with open(os.path.join(project_folder, "user_design", fasm)) as f:
            fasm_lines = f.read().splitlines()
        
        prt_mark = fasm_lines[0]
        if prt_mark.startswith('#PRT Region:'):
            prt_mark_region = prt_mark.split(':')[1].strip()
        else:
            print(f"Warning: FASM file {fasm} missing PRT mark in first line!")
        
        shift = (0,0)

        if prt_mark_region != region:
            #wrong region or transform necessary
            if check_pair_in_sublists(data['interchangeable_regions'],(prt_mark_region,region)):
                shift = calc_shift(prt_mark_region,region,domains)
                print(f"{fasm} compiled for region {prt_mark_region} but applied to region {region}, will be shifted by {shift} tiles")
            else:
                print(f"Error: Region {region} not interchangeable with compileregion {prt_mark_region}!")
                success = False
        
        for line in fasm_lines:
            if not line or line.strip().startswith('#'):
                continue

            altered_line = shift_line(line,shift)

            coord = altered_line.split('.')[0]
            layer = altered_line.split('.')[1] #potential layer for bels

            if any((coord,layer) == tup[:2] for tup in shared_bels_coords): #bel is a shared bel
                if not (coord,layer,region) in shared_bels_coords: #NOT the right region for authority
                    print(f"Deleted shared BEL line to prevent double initalization: {altered_line}")
                    altered_line = ''
            else: #pips and not shared bels
                for reg, coords_set in domains.items():
                    if reg == region and coord not in coords_set:# in wrong domain
                        print(f"PIP/BEL in wrong region detected (ok if PIP in transit path): {altered_line}")
            

            if altered_line:
                combined.append(altered_line)

    if success:
        with open(os.path.join(project_folder, "user_design", temp_output), "w") as f:
            f.write("\n".join(combined))
        print("Combined FASM written successfully")
    else:
        return
    
    command = f"gen_bitStream_binary user_design/{temp_output}"
    write_tcl_script(command)
    print("Starting FABulous for binary bitstream generation\n", flush=True)
    success = execute_tcl_script(project_folder)
    if success: #some errors fail with success here
        print(f"{output} written successfully")
    

if __name__ == '__main__':
    project_folder = sys.argv[1]

    csvfile  = project_folder + "/regions.csv"
    if not os.path.isfile(csvfile):
        raise FileNotFoundError(f"regions.csv file not found in {project_folder}")
    data = parse_region_fabric_csv(csvfile)

    combine_bitstream_smart(project_folder, data, sys.argv[2:])