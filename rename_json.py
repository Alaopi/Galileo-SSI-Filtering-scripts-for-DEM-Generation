import os
import re
import json

def extract_base_name_from_json(file_path):
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        print(f"Skipping invalid JSON: {file_path}")
        return None

    json_str = json.dumps(data)
    match = re.search(r'/([^/]+)/([^/]+)\.browse\.jpg', json_str)
    if match:
        folder_part = match.group(1)
        file_part = match.group(2)
        return f"{folder_part}{file_part}"
    return None

def rename_json_files(folder):
    for filename in os.listdir(folder):
        if filename.endswith('.json'):
            full_path = os.path.join(folder, filename)

            base_name = extract_base_name_from_json(full_path)
            if not base_name:
                print(f"Skipped (no match): {filename}")
                continue

            new_filename = f"{base_name}.json"
            new_path = os.path.join(folder, new_filename)

            if filename == new_filename:
                continue  # Already correctly named

            if os.path.exists(new_path):
                print(f"Skipped (target exists): {new_filename}")
                continue

            os.rename(full_path, new_path)
            print(f"Renamed: {filename} → {new_filename}")

# Usage
rename_json_files('../json_temp')
