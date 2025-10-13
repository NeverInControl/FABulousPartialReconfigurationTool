import sys
import os

from prtlib_external import upload_bitstream

def build_dif(current_state, new_bin, framesize):

    # stripHeaders
    cs_header_end = current_state.find(b'\xfa\xb0\xfa\xb1') + 4 # 4 is size of this string
    nb_header_end = new_bin.find(b'\xfa\xb0\xfa\xb1') + 4
    if(cs_header_end != nb_header_end or current_state[:cs_header_end] != new_bin[:nb_header_end]):
        print("Error: Headers not identical!")
        sys.exit(1)
    
    header = current_state[:cs_header_end]

    # payloads (exclude header)
    cs_payload = current_state[cs_header_end:]
    nb_payload = new_bin[nb_header_end:]

    # process frames
    dif_frames = []
    offset = 0
    while offset + framesize <= len(cs_payload) and offset + framesize <= len(nb_payload):
        cs_frame = cs_payload[offset:offset+framesize]
        nb_frame = nb_payload[offset:offset+framesize]

        if cs_frame != nb_frame:
            dif_frames.append(nb_frame)

        offset += framesize

    # whatever remains is the footer from the new file
    footer = nb_payload[offset:]

    # build result
    partial_bin = header + b"".join(dif_frames) + footer

    return partial_bin

def upload(project_folder, framesize, bitstream):

    print()
    print("Analyzing bitstream...")
    print()
    print("Restart this PRT CLI session via exit in case of FPGA reset!")
    print()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    current_state_path =  f"{script_dir}/../temp/currentState.bin"
    # Read current state binary file
    current_state = ""
    if os.path.isfile(current_state_path):
        with open(current_state_path, "rb") as f:
            current_state = f.read()
            print("Last state found and loaded")

    
    # Read new binary file
    bitstream_path =  os.path.join(project_folder, "user_design", bitstream)
    if not os.path.exists(bitstream_path):
        print(f"Error: {bitstream_path} does not exist.")
        sys.exit(1)
    with open(bitstream_path, "rb") as f:
        new_bin = f.read()

    #if there was no previous state, write the new state fully
    if not current_state:
        partial_bin = new_bin
        print("No last state found, writing full bitstream")
    else:
        print("Minimizing bitstream...")
        partial_bin = build_dif(current_state, new_bin, framesize)

    # Write dif to output file
    partial_bin_path = f"{script_dir}/../temp/partialBitstream.bin"

    with open(partial_bin_path, "wb") as f:
        f.write(partial_bin)

    print(f"Differential bitstream written as partialBitstream.bin")

    print("Uploading bitstream...")
    upload_bitstream(partial_bin_path)

    with open(current_state_path, "wb") as f:
        f.write(new_bin)


if __name__ == '__main__':
    project_folder = sys.argv[1]

    upload(project_folder, int(sys.argv[2]), sys.argv[3])