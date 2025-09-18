# Script to filter Galileo SSI images by spatial and lighting conditions (handling repeats)

import os
import json
import csv
import numpy as np
from collections import defaultdict

def angles_within_bounds(camstats, angle_bounds):
    return (
        camstats.get("maximumemission", 0) <= angle_bounds["max_emission"] and
        camstats.get("minimumemission", 0) >= angle_bounds["min_emission"] and
        camstats.get("maximumincidence", 0) <= angle_bounds["max_incidence"] and
        camstats.get("minimumincidence", 0) >= angle_bounds["min_incidence"] and
        camstats.get("maximumphase", 0) <= angle_bounds["max_phase"] and
        camstats.get("minimumphase", 0) >= angle_bounds["min_phase"]
    )

def bounds_within_limits(geometry, lat_min, lat_max, lon_min, lon_max):
    lats = [
        geometry["lowerleftlatitude"],
        geometry["upperleftlatitude"],
        geometry["upperrightlatitude"],
        geometry["lowerrightlatitude"]
    ]
    lons = [
        geometry["lowerleftlongitude"],
        geometry["upperleftlongitude"],
        geometry["upperrightlongitude"],
        geometry["lowerrightlongitude"]
    ]
    return (
        max(lats) >= lat_min and min(lats) <= lat_max and
        max(lons) >= lon_min and min(lons) <= lon_max
    )

def get_bounds(geometry):
    """Get bounding box as a tuple for grouping."""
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

def filter_images(
    directory,
    lat_min, lat_max,
    lon_min, lon_max,
    angle_bounds=None,
    resolution_threshold_max=1000.0,
    resolution_threshold_min=0.0,
    txt_out="filtered_images.txt",
    csv_out="filtered_images.csv"
):
    if angle_bounds is None:
        angle_bounds = {
            "min_emission": 0,
            "max_emission": 65,
            "min_incidence": 20,
            "max_incidence": 85,
            "min_phase": 2,
            "max_phase": 140,
        }

    caminfo_data = {}
    bounds_map = defaultdict(list)

    for filename in os.listdir(directory):
        if filename.endswith(".json"):
            filepath = os.path.join(directory, filename)
            try:
                with open(filepath, "r") as file:
                    data = json.load(file)
                    camstats = data.get("caminfo", {}).get("camstats", {})
                    geometry = data.get("caminfo", {}).get("geometry", {})
                    if camstats and geometry:
                        resolution_min = camstats.get("minimumresolution", 0)
                        resolution_max = camstats.get("maximumresolution", 0)
                        if resolution_min <= resolution_threshold_max and resolution_max >= resolution_threshold_min:
                            if angles_within_bounds(camstats, angle_bounds) and bounds_within_limits(geometry, lat_min, lat_max, lon_min, lon_max):
                                bounds = get_bounds(geometry)
                                bounds_map[bounds].append(filename)
                                caminfo_data[filename] = {
                                    "bounds": bounds,
                                    "resolution_min": resolution_min,
                                    "resolution_max": resolution_max,
                                    "mean_resolution": (resolution_min + resolution_max)/2,
                                    "mean_emission": np.mean((camstats["minimumemission"], camstats["maximumemission"])),
                                    "mean_incidence": np.mean((camstats["minimumincidence"], camstats["maximumincidence"])),
                                    "mean_phase": np.mean((camstats["minimumphase"], camstats["maximumphase"])),
                                    "min_longitude": camstats.get("minimumlongitude"),
                                    "max_longitude": camstats.get("maximumlongitude"),
                                    "min_latitude": camstats.get("minimumlatitude"),
                                    "max_latitude": camstats.get("maximumlatitude")
                                }
            except Exception as e:
                print(f"Error reading {filename}: {e}")

    # Assign group to each file (for repeat handling)
    file_to_group = {}
    for group in bounds_map.values():
        for idx,file in enumerate(group):
            file_to_group[file] = group
            if idx != 0:
                caminfo_data.pop(file)

    # Now only keep one representative per group
    selected_images = []

    for file in caminfo_data:
        group = sorted(file_to_group.get(file, [file]))

        selected_images.append({
            "File(s)": group,
            "mean_resolution": caminfo_data[file]["mean_resolution"],
            "mean_emission": caminfo_data[file]["mean_emission"],
            "mean_incidence": caminfo_data[file]["mean_incidence"],
            "mean_phase": caminfo_data[file]["mean_phase"],
            "bounds": (caminfo_data[file]["min_longitude"],caminfo_data[file]["max_longitude"],
                       caminfo_data[file]["min_latitude"],caminfo_data[file]["max_latitude"])

        })

    # Write output
    txt_path = os.path.join(directory, txt_out)
    csv_path = os.path.join(directory, csv_out)

    with open(txt_path, "w") as txtfile, open(csv_path, "w", newline="") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(["File(s)", "Mean Resolution", "Mean Emission", "Mean Incidence", "Mean Phase", "Bounds"])

        for image in selected_images:
            group_str = ' / '.join(image["File(s)"])
            bounds_str = ', '.join(f"{x:.2f}" for x in image["bounds"])
            txtfile.write(f"File(s): {group_str}\n")
            txtfile.write(f"Mean Resolution: {image['mean_resolution']:.2f}\n")
            txtfile.write(f"Mean Emission: {image['mean_emission']:.2f}\n")
            txtfile.write(f"Mean Incidence: {image['mean_incidence']:.2f}\n")
            txtfile.write(f"Mean Phase: {image['mean_phase']:.2f}\n")
            txtfile.write(f"Bounds:{bounds_str}\n\n")

            writer.writerow([
                group_str,
                f"{image['mean_resolution']:.2f}",
                f"{image['mean_emission']:.2f}",
                f"{image['mean_incidence']:.2f}",
                f"{image['mean_phase']:.2f}",
                bounds_str
            ])

    print(f"\nFound {len(selected_images)} unique images (groups handled).")
    print(f"Results saved to:\n  - {txt_path}\n  - {csv_path}")

# ---------------------------
# USER PARAMETERS

user_lat_min = -22
user_lat_max = 55
user_lon_min = 0
user_lon_max = 40

user_angle_bounds = {
    "min_emission": 0,
    "max_emission": 70,
    "min_incidence": 20,
    "max_incidence": 95,
    "min_phase": 2,
    "max_phase": 140,
}

filter_images(
    directory="../json",
    lat_min=user_lat_min,
    lat_max=user_lat_max,
    lon_min=user_lon_min,
    lon_max=user_lon_max,
    resolution_threshold_max=10000,
    resolution_threshold_min=200,
)
