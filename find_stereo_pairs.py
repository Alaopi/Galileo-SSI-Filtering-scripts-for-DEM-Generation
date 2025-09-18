# Script to find DEM Stereo Pairs amongst Galileo SSI Data using user constraints

import os
import json
import numpy as np
from itertools import combinations
from collections import defaultdict
from spherical_geometry.polygon import SphericalPolygon
import csv

def get_spherical_bounds(spherical_poly):
    """Returns (lat_min, lat_max, lon_min, lon_max) in degrees"""

    # Convert to lat/lon
    lons = list(spherical_poly.to_lonlat())[0][0][:]
    lats = list(spherical_poly.to_lonlat())[0][1][:]

    lat_min, lat_max = lats.min(), lats.max()
    lon_min, lon_max = lons.min(), lons.max()

    return (lat_min, lat_max, lon_min, lon_max)

def is_rough_overlapping(corner_bounds1, corner_bounds2):
    """Get rough information of possible overlapping"""
    lons1 = corner_bounds1[:4]
    lats1 = corner_bounds1[4:]
    lons2 = corner_bounds2[:4]
    lats2 = corner_bounds2[4:]

    lon_min = max(min(lons1), min(lons2))
    lon_max = min(max(lons1), max(lons2))
    lat_min = max(min(lats1), min(lats2))
    lat_max = min(max(lats1), max(lats2))

    return lon_min < lon_max and lat_min < lat_max

def get_area_overlap(corner_bounds1, corner_bounds2):
    """Calculate overlapping bounding box from corner-based bounds."""
    lons1 = corner_bounds1[:4]
    lats1 = corner_bounds1[4:]
    lons2 = corner_bounds2[:4]
    lats2 = corner_bounds2[4:]

    #Create spherical polygons
    poly1 = SphericalPolygon.from_radec(lons1,lats1)
    poly2 = SphericalPolygon.from_radec(lons2,lats2)

    # Get area of each polygon (in steradians)
    area1 = poly1.area()
    area2 = poly2.area()
    
    # Compute intersection polygon
    intersection = poly1.intersection(poly2)

    if not intersection:
        return None

    # Compute bounds of intersection
    intersection_bounds = get_spherical_bounds(intersection)

    # Compute area of intersection (in steradians)
    intersection_area = intersection.area()

    return (intersection_area, area1, area2, intersection_bounds)

def get_dp(data1, data2):
    """Calculate parallax/height ratio to know strength of stereo."""
    em_mean1 = np.mean((data1["angles"]["min_emission"], data1["angles"]["max_emission"]))
    px1 = -np.tan(np.deg2rad(em_mean1)) * np.cos(np.deg2rad(data1["angles"]["sc_az_gnd"]))
    py1 = np.tan(np.deg2rad(em_mean1)) * np.sin(np.deg2rad(data1["angles"]["sc_az_gnd"]))

    em_mean2 = np.mean((data2["angles"]["min_emission"], data2["angles"]["max_emission"]))
    px2 = -np.tan(np.deg2rad(em_mean2)) * np.cos(np.deg2rad(data2["angles"]["sc_az_gnd"]))
    py2 = np.tan(np.deg2rad(em_mean2)) * np.sin(np.deg2rad(data2["angles"]["sc_az_gnd"]))

    dp = np.sqrt((px1 - px2)**2 + (py1 - py2)**2)

    return dp

def get_dsh(data1, data2):
    """Calculate shadow-tip distance to know illumination compatibility."""
    inc_mean1 = np.mean((data1["angles"]["min_incidence"], data1["angles"]["max_incidence"]))
    shx1 = -np.tan(np.deg2rad(inc_mean1)) * np.cos(np.deg2rad(data1["angles"]["sun_az_gnd"]))
    shy1 = np.tan(np.deg2rad(inc_mean1)) * np.sin(np.deg2rad(data1["angles"]["sun_az_gnd"]))

    inc_mean2 = np.mean((data2["angles"]["min_incidence"], data2["angles"]["max_incidence"]))
    shx2 = -np.tan(np.deg2rad(inc_mean2)) * np.cos(np.deg2rad(data2["angles"]["sun_az_gnd"]))
    shy2 = np.tan(np.deg2rad(inc_mean2)) * np.sin(np.deg2rad(data2["angles"]["sun_az_gnd"]))

    dsh = np.sqrt((shx1 - shx2)**2 +(shy1 - shy2)**2)

    return dsh

def stereo_conditions(data1, data2, stereo_bounds):
    dp = get_dp(data1, data2)
    dsh = get_dsh(data1, data2)

    return (
        dp >= stereo_bounds["min_dp"] and dp <= stereo_bounds["max_dp"] and
        dsh >= stereo_bounds["min_dsh"] and dsh <= stereo_bounds["max_dsh"]
    )

def angles_within_bounds(camstats, angle_bounds):
    """Check if image angles are within specified thresholds."""
    maximumemission = camstats.get("maximumemission", 0)
    minimumemission = camstats.get("minimumemission", 0)
    maximumincidence = camstats.get("maximumincidence", 0)
    minimumincidence = camstats.get("minimumincidence", 0)
    maximumphase = camstats.get("maximumphase", 0)
    minimumphase = camstats.get("minimumphase", 0)

    return (
        maximumemission <= angle_bounds["max_emission"] and minimumemission >= angle_bounds["min_emission"] and
        maximumincidence <= angle_bounds["max_incidence"] and minimumincidence >= angle_bounds["min_incidence"] and
        maximumphase <= angle_bounds["max_phase"] and minimumphase >= angle_bounds["min_phase"]
    )

def get_bounds(geometry):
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

def find_stereo_pairs_by_overlap(
    directory,
    overlap_threshold=0.5,  # 50% of smaller image
    resolution_ratio_limit = 3.0,
    angle_bounds=None,
    stereo_bounds=None,
    txt_out="stereo_pairs.txt",
    csv_out="stereo_pairs.csv"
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

    if stereo_bounds is None:
        stereo_bounds = {
            "min_dp": 0.1,
            "max_dp": 1.5,
            "min_dsh": 0,
            "max_dsh": 2.58,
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
                    if camstats and angles_within_bounds(camstats, angle_bounds):
                        bounds = get_bounds(geometry)
                        bounds_map[bounds].append(filename)
                        caminfo_data[filename] = {
                            "bounds": bounds,
                            "resolution": camstats.get("minimumresolution", 0),
                            "angles": {
                                "max_emission": camstats.get("maximumemission"),
                                "min_emission": camstats.get("minimumemission"),
                                "max_incidence": camstats.get("maximumincidence"),
                                "min_incidence": camstats.get("minimumincidence"),
                                "max_phase": camstats.get("maximumphase"),
                                "min_phase": camstats.get("minimumphase"),
                                "sc_az_gnd": geometry.get("subspacecraftgroundazimuth"),
                                "sun_az_gnd": geometry.get("subsolargroundazimuth")
                            }
                        }
            except Exception as e:
                print(f"Error reading {filename}: {e}")

    #Assign a group to each file for repeat handling
    file_to_group = {}
    for group in bounds_map.values():
        for idx, file in enumerate(group):
            file_to_group[file] = group
            if idx != 0:
                caminfo_data.pop(file)

    # Evaluate pairs
    pairs = []
    for file1, file2 in combinations(caminfo_data.keys(), 2):
        data1 = caminfo_data[file1]
        data2 = caminfo_data[file2]
        bounds1 = data1["bounds"]
        bounds2 = data2["bounds"]
        res1 = data1["resolution"]
        res2 = data2["resolution"]

        # Skip if resolution ratio too high
        if res1 == 0 or res2 == 0:
            continue
        res_ratio = max(res1, res2) / min(res1, res2)
        if res_ratio > resolution_ratio_limit:
            continue

        if is_rough_overlapping(bounds1, bounds2):
            if get_area_overlap(bounds1, bounds2):
                area_overlap, area1, area2, overlap_bounds = get_area_overlap(bounds1, bounds2)
                min_area = min(area1, area2)
            
                if min_area == 0:                  
                    continue

                overlap_ratio = area_overlap / min_area

                # Verify if overlap matches threshold
                if overlap_ratio >= overlap_threshold:
                    # Verify if stereo conditions are met
                    if stereo_conditions(data1, data2, stereo_bounds):
                        # Get all repeats of current stereo pair
                        group1 = sorted(file_to_group.get(file1, [file1]))
                        group2 = sorted(file_to_group.get(file2, [file2]))

                        # Create stereo pair with repeats
                        pairs.append((group1, group2, overlap_bounds, overlap_ratio))
                        # used_files.update(group1)
                        # used_files.update(group2)


    # Write to output files
    txt_path = os.path.join(directory, txt_out)
    csv_path = os.path.join(directory, csv_out)
    with open(txt_path, "w") as txtfile, open(csv_path, "w", newline="") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(["Image Group 1", "Image Group 2", "Overlap Bounds", "Overlap Ratio"])

        for group1, group2, bounds, ratio in pairs:
            txtfile.write(f"Pair: {' / '.join(group1)}  +  {' / '.join(group2)}\n")
            txtfile.write(f"  Overlap bounds: {bounds}\n")
            txtfile.write(f"  Overlap ratio: {ratio:.2%}\n\n")

            writer.writerow([' / '.join(group1), ' / '.join(group2), str(bounds), f"{ratio:.4f}"])

    print(f"\nFound {len(pairs)} stereo pairs.")
    print(f"Results saved to:\n  - {txt_path}\n  - {csv_path}")



opt_angle_bounds = {
    "min_emission": 0,
    "max_emission": 45,
    "min_incidence": 40,
    "max_incidence": 65,
    "min_phase": 5,
    "max_phase": 120,
}

opt_stereo_bounds = {
    "min_dp": 0.1,
    "max_dp": 1,
    "min_dsh": 0,
    "max_dsh": 2.58,
}

resolution_ratio = 3.0

# find_stereo_pairs_by_overlap("../json_test", overlap_threshold=0.5, resolution_ratio_limit=resolution_ratio)

find_stereo_pairs_by_overlap("../json", overlap_threshold=0.5, angle_bounds=opt_angle_bounds, stereo_bounds=opt_stereo_bounds,
                             resolution_ratio_limit=resolution_ratio)

