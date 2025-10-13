import os

FILES = ["pips", "bel", "bel.v2"]
EXT = ".txt"

def detect_current_region(project_folder, regions_list):
    # Current region is the one whose versioned file is missing
    candidates = list(regions_list) + ["original"]
    missing = []
    for region in candidates:
        region_file = os.path.join(project_folder, f"{FILES[0]}_{region}{EXT}")
        if not os.path.exists(region_file):
            missing.append(region)
    if len(missing) == 1:
        return missing[0]
    else:
        raise RuntimeError(f"Error: Expected exactly one missing version of pips/bel/bel.v2 files to infer active region, got: {missing}")

def rename_files_for_region(project_folder, current_region, selected_region):
    for base in FILES:
        active_file = os.path.join(project_folder, f"{base}{EXT}")
        current_file = os.path.join(project_folder, f"{base}_{current_region}{EXT}")
        selected_file = os.path.join(project_folder, f"{base}_{selected_region}{EXT}")

        if os.path.exists(active_file):
            os.rename(active_file, current_file)
            print(f"Renamed {active_file} → {current_file}")
        else:
            print(f"Warning: {active_file} not found, skipping.")

        if os.path.exists(selected_file):
            os.rename(selected_file, active_file)
            print(f"Renamed {selected_file} → {active_file}")
        else:
            print(f"Error: {selected_file} not found!")
            return False
    return True

def switch_region(project_folder, selected_region, regions_list):
    if selected_region not in regions_list + ["original"]:
        print(f"Unknown region. Available: {regions_list + ['original']})")
        return False

    try:
        current_region = detect_current_region(project_folder, regions_list)
        print(f"Detected current region: {current_region}")
    except RuntimeError as e:
        print("Error:", e)
        return False

    if current_region == selected_region:
        print(f"Already using region {selected_region}. Nothing to change.")
        return True

    if not rename_files_for_region(project_folder, current_region, selected_region):
        return False
    print("Switch complete.")
    return True
