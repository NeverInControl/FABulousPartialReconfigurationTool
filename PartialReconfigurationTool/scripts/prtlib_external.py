import sys
import os
import subprocess
import csv

def get_tcl_path():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    tcl_path = f"{script_dir}/../temp/fabulous.tcl"
    return tcl_path

def get_board_path():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    board_path = f"{script_dir}/../FABulous_board/software/board.py"
    return board_path

def write_tcl_script(command):
    with open(get_tcl_path(), "w", encoding="utf-8") as f:
        f.write(f"{command}" + "\n")
        f.write("exit\n")
    
def execute_tcl_script(project_folder):
    runCmd = [f"FABulous",
                          f"{project_folder}",
                          f"-ts", f"{get_tcl_path()}"]
    try:
        subprocess.run(" ".join(runCmd), check=True, shell=True)
    except subprocess.CalledProcessError:
        print("Error: gen_bitstream failed")
        return False
    return True

def upload_bitstream(bitstream):
    board_path = get_board_path()
    if not os.path.isfile(board_path):
        print("Upload software not found.")
        print("To upload bitstream, please install https://github.com/FPGA-Research/FABulous_board.git with all dependencies")
        print("into a 'FABulous_board' folder in the root of this project.")
        print("Target: '/PartialReconfigurationTool/FABulous_board/software/board.py'")
        return False
    
    args = ["upload",bitstream]
    result = subprocess.run(['python3', board_path] + list(args), capture_output=True, text=True)
    print(result.stdout)
    if result.stderr:
        print("Error:", result.stderr, file=sys.stderr)
        return False
    return True

def get_frame_size(filename):
    fabric_rows = 0
    current_section = None
    with open(filename, newline='', encoding='utf-8') as csvfile:
        reader = csv.reader(csvfile)
        for row in reader:
            if not any(row):
                continue

            first_non_empty = next((cell.strip() for cell in row if cell.strip()), None)

            if first_non_empty is not None and first_non_empty.startswith('#'):
                continue

            if first_non_empty == 'FabricBegin':
                current_section = 'parseFabric'
                continue

            elif first_non_empty == 'FabricEnd':
                current_section = None
                continue

            if current_section == 'parseFabric':
                fabric_rows += 1

    return (fabric_rows-2+1)*4 #first and last row dont have config bits, add field for frame id, 1 field is 4 bytes