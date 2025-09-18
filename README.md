Author: Alex Dejoie (Intern) - 3223 Jet Propulsion Laboratory

This repository contains the scripts I developped during my internship at JPL, in the Planetary Geosciences group.

They are tools that can be used to navigate the Galileo SSI image dataset, especially in the context of Digital Elevation Models (DEM).

They require prior download of the JSON files associated with the Galileo SSI dataset, accessible through the Planetary Image Tool Locator website (https://pilot.wr.usgs.gov/). 

- find_image.py : Find an image in the dataset using different viewing parameters (resolution, incidence angle, etc.) and desired coordinate window.
- find_repeats.py: Find images linked to the same acquisition. They represent different transmission attempts of the same image, and can often be reassembled into a full image.
- rename_json.py: Rename JSON files based on image name contained in the file.
- find_stereo_pairs.py: Filtering script to fins suitable stereo pairs amongst dataset using criteria presented in Becker et al., 2015.


