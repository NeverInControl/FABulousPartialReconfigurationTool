import sys
import os
import subprocess
import readline #do not delete!

from scripts.prtlib_parse_regions_csv import parse_region_fabric_csv
from scripts.prtlib_external import get_frame_size


AVAILABLE_COMMANDS = ['initialize', 'gen_partial_bitstream', 'combine_bitstream', 'write_minimal_bitstream', 'dyn_write', 'help']

DYN_WRITE_DICT  = {}

def run_script(script_name, *args):
    # Get the directory where this CLI script resides
    cli_dir = os.path.dirname(os.path.abspath(__file__))

    script_path = os.path.join(cli_dir, "scripts", script_name)
    result = subprocess.run(['python3', script_path] + list(args), capture_output=True, text=True)
    print(result.stdout)
    if result.stderr:
        print("Error:", result.stderr, file=sys.stderr)


def print_help():
    print()
    print("Available commands:")
    for cmd in AVAILABLE_COMMANDS:
        print(f" - {cmd}")
    print("Use commands without arguments to print usage")
    print("Type 'exit' to leave\n")
    print()


def print_advanced_help():
    print()
    print("Commands:")
    print()
    print(" - initialize              - generate all necessary files using the regions.csv file in the project directory")
    print(" - gen_partial_bitstream   - generate a bitstream for a provided user design in the region")
    print(" - combine_bitstream       - combine the bitstream of the region to a global bitstream")
    print(" - write_minimal_bitstream - trim and upload bitstream by only writing changes to the FPGA")
    print("                            (Persistent state in PRT CLI session, close this PRT CLI session in case of FPGA reset!)")
    print(" - dyn_write               - End to end write of a verilog file to a region on the the FPGA")
    print("                            (Does NOT override previous dyn_write commands to other regions!)")
    print("                            (Does NOT recompile FASM files if they already exist, delete these if necessary!)")
    print("                            (Persistent state in PRT CLI session, close this PRT CLI session in case of FPGA reset!)")
    print()
    print("Use commands without arguments to print usage")
    print("Type 'exit' to leave\n")
    print()

def dyn_write(project_folder, framesize, args):
    dyn_bitstream_name = "dyn_bitstream.bin"

    csvfile  = project_folder + "/regions.csv"
    if not os.path.isfile(csvfile):
        raise FileNotFoundError(f"regions.csv file not found in {project_folder}")
    data = parse_region_fabric_csv(csvfile)

    need_init = False
    if not os.path.isfile(os.path.join(project_folder, ".FABulous/pips.txt")):
        need_init = True
    if not os.path.isfile(os.path.join(project_folder, f".FABulous/pips_{data['regions_list'][0]}.txt")):
        need_init = True
    
    if need_init:
        run_script('prt_initialize.py', project_folder, *[])

    
    target_region = args[0]
    design = args[1]
    if len(args) == 2:
        compile_region = target_region
    else:
        compile_region = args[2]
    
    if target_region not in data['regions_list']:
        print(f"Error: Unknown region {target_region}")
        return
    if compile_region not in data['regions_list']:
        print(f"Error: Unknown region {compile_region}")
        return
    
    design_name, design_ext = os.path.splitext(design)
    fasm_name = design_name  + "_" + compile_region + ".fasm"  #in accordance to the file namegeneration of gen_partial_bitstream
    if not os.path.isfile(os.path.join(project_folder, "user_design", fasm_name)):
        run_script('prt_gen_partial_bitstream.py', project_folder, design, compile_region)
    else:
        print(f"FASM file {fasm_name} already exists, using existing one")

    DYN_WRITE_DICT[target_region] = fasm_name

    combine_args = [dyn_bitstream_name]
    for reg, fasm in DYN_WRITE_DICT.items():
        combine_args.append("-"+reg)
        combine_args.append(fasm)

    run_script('prt_combine_bitstream.py', project_folder, *combine_args)

    run_script('prt_write_minimal_bitstream.py', project_folder, str(framesize), dyn_bitstream_name)

    print(flush=True)
    print(f"Current dyn_write configuration:")
    print(f"{DYN_WRITE_DICT}")


def main():
    if len(sys.argv) < 2:
        print("Please provide project", file=sys.stderr)
        sys.exit(1)

    project_folder = sys.argv[1]

    print()
    print(f"Welcome to the Partial Reconfiguration Tool (PRT) Command Line Interface")
    print(f"Project folder: {project_folder}")
    print()
    print(f"Reading region definitions...")
    csvfile  = project_folder + "/regions.csv"
    if not os.path.isfile(csvfile):
        raise FileNotFoundError(f"Error: regions.csv file not found in {project_folder}")
    data = parse_region_fabric_csv(csvfile)
    framesize = get_frame_size(project_folder + "/fabric.csv")
    print(f"Calculated frame size: {framesize}")
    print(f"Regions found:")
    for region in data["regions_list"]:
        print(f"  {region}")

    print_help()

    while True:
        user_input = input("PRT> ").strip()
        if user_input.lower() in ['exit', 'quit']:
            #Clean up temp files
            script_dir = os.path.dirname(os.path.abspath(__file__))
            current_state_path =  f"{script_dir}/temp/currentState.bin"
            if os.path.isfile(current_state_path):
                print("Removing current FPGA state file...")
                os.remove(current_state_path)
            print("Closing Partial Reconfiguration Tool CLI")
            break

        if not user_input:
            continue

        parts = user_input.split()
        cmd = parts[0]
        args = parts[1:]

        if cmd not in AVAILABLE_COMMANDS:
            print(f"Unknown command: {cmd}")
            print_help()
            continue

        # Call external scripts based on command
        try:
            if cmd == 'initialize':
                if len(args) != 0:
                    print("Usage: initialize")
                    continue
                run_script('prt_initialize.py', project_folder, *args)
            elif cmd == 'gen_partial_bitstream':
                if len(args) != 2:
                    print("Usage: gen_partial_bitstream userDesign.v regionName")
                    continue
                run_script('prt_gen_partial_bitstream.py', project_folder, *args)
            elif cmd == 'help':
                print_advanced_help()
            elif cmd == 'combine_bitstream':
                if len(args) == 0:
                    print("Usage: combine_bitstream combinedBitStream.bin -Region0 bitstream0.fasm -Region1 bitstream1.fasm ...")
                    continue
                run_script('prt_combine_bitstream.py', project_folder, *args)
            elif cmd == 'write_minimal_bitstream':
                if len(args) != 1:
                    print("Usage: write_minimal_bitstream bitstream.bin")
                    #frame size from fabric.csv: (FrameBitsPerRow * column hight without terminanter)/8  + 4
                    continue
                run_script('prt_write_minimal_bitstream.py', project_folder, str(framesize), *args)
            elif cmd == 'dyn_write':
                if len(args) not in (2, 3):
                    print("Usage: dyn_write targetRegion design.v synthRegion[optional]")
                    continue
                dyn_write(project_folder, framesize, args)
        except Exception as e:
            print(f"Error running command {cmd}: {e}")

if __name__ == "__main__":
    main()
