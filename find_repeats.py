import os
import json
import csv
from collections import defaultdict

def get_lat_lon_key(geometry):
    """Returns a tuple that uniquely represents the bounding box of an image."""
    return (
        geometry["lowerleftlongitude"],
        geometry["upperleftlongitude"],
        geometry["upperrightlongitude"],
        geometry["lowerrightlongitude"],
        geometry["lowerleftlatitude"],
        geometry["upperleftlatitude"],
        geometry["upperrightlatitude"],
        geometry["lowerrightlatitude"]   
    )

def group_gllssi_by_bounds(directory, txt_output="duplicates_by_bounds.txt", csv_output="duplicates_by_bounds.csv"):
    groups = defaultdict(list)

    for filename in os.listdir(directory):
        if filename.endswith(".json"):
            filepath = os.path.join(directory, filename)
            try:
                with open(filepath, 'r') as file:
                    data = json.load(file)
                    geometry = data.get("caminfo", {}).get("geometry", {})
                    if geometry:
                        key = get_lat_lon_key(geometry)
                        groups[key].append(filename)
            except Exception as e:
                print(f"Error reading {filename}: {e}")

    # Filter groups with more than one file
    duplicate_groups = {k: v for k, v in groups.items() if len(v) > 1}

    # Write TXT output
    with open(os.path.join(directory, txt_output), "w") as out:
        for bounds, files in duplicate_groups.items():
            out.write(f"Bounding Box: {bounds}\n")
            out.write("Files:\n")
            for f in files:
                out.write(f"  - {f}\n")
            out.write("\n")

    # Write CSV output
    with open(os.path.join(directory, csv_output), "w", newline="") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(["LowLeftLon", "UpLeftLon", "UpRightLon", "LowRightLon","LowLeftLat", "UpLeftLat", "UpRightLat", "LowRightLat", "Files"])
        for bounds, files in duplicate_groups.items():
            writer.writerow([*bounds, "; ".join(files)])

    print(f"\nDone! Results written to: {txt_output} and {csv_output}")


# Run the function
group_gllssi_by_bounds("../json")
