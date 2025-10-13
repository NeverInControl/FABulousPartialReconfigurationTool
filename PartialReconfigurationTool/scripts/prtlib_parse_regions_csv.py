import csv

def parse_regions_grid(region_rows):
    regions_set = set()
    domains = {}
    for y, row in enumerate(region_rows):
        for x, cell in enumerate(row):
            region_name = cell.strip()
            if region_name:
                coord_key = f"X{x}Y{y}"
                if region_name not in domains:
                    domains[region_name] = set()
                domains[region_name].add(coord_key)
                regions_set.add(region_name)
    return domains, sorted(regions_set)

def parse_region_fabric_csv(filename):
    EXPECTED_HEADER_PREFIX = ["RegionFabricConfigurationFile"]

    version = None
    sections = {
        'Regions': [],
        'SharedBels': [],
        'TransitPaths': [],
        'InterchangeableRegions': [] 
    }

    current_section = None
    current_transit_path = None

    with open(filename, newline='', encoding='utf-8') as csvfile:
        reader = csv.reader(csvfile)

        try:
            header = next(reader)
        except StopIteration:
            raise ValueError("Error: regions.csv file is empty")

        if not header or not header[0].startswith(EXPECTED_HEADER_PREFIX[0]):
            raise ValueError("Error: Wrong file format of regions.csv")

        if len(header) > 1 and header[1].startswith("V"):
            version = header[1]
        else:
            raise ValueError("Error: regions.csv version number missing")

        for row in reader:
            if not any(row):
                continue

            first_non_empty = next((cell.strip() for cell in row if cell.strip()), None)

            if first_non_empty is not None and first_non_empty.startswith('#'):
                continue

            if first_non_empty == 'RegionsBegin':
                current_section = 'Regions'
                continue
            elif first_non_empty == 'RegionsEnd':
                current_section = None
                continue
            elif first_non_empty == 'SharedBelsBegin':
                current_section = 'SharedBels'
                continue
            elif first_non_empty == 'SharedBelsEnd':
                current_section = None
                continue
            elif first_non_empty == 'TransitPathBegin':
                current_section = 'TransitPath'
                region_name = row[1].strip() if len(row) > 1 else None
                current_transit_path = {
                    'region': region_name,
                    'path_data': []
                }
                continue
            elif first_non_empty == 'TransitPathEnd':
                current_section = None
                if current_transit_path is not None:
                    sections['TransitPaths'].append(current_transit_path)
                    current_transit_path = None
                continue
            elif first_non_empty == 'InterchangeableRegionsBegin':
                current_section = 'InterchangeableRegions'
                continue
            elif first_non_empty == 'InterchangeableRegionsEnd':
                current_section = None
                continue

            if current_section == 'TransitPath' and current_transit_path is not None:
                current_transit_path['path_data'].append(row)
            elif current_section and current_section != 'TransitPath':
                sections[current_section].append(row)

    domains, regions_list = parse_regions_grid(sections['Regions'])

    return {
        'version': version,
        'domains': domains,
        'regions_list': regions_list,
        'shared_bels': sections['SharedBels'],
        'transit_paths': sections['TransitPaths'],
        'interchangeable_regions' : sections['InterchangeableRegions']
    }