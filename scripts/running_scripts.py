#!/usr/bin/env python
import os
import subprocess

def process_dump_file(folder_path, dump_file, scripts_dir):
    # Change working directory to the folder where the dump file resides
    base_name, _ = os.path.splitext(dump_file)
    json_file = base_name + ".json"
    filtered_json_file = "f_" + base_name + ".json"
    excel_file = "f_" + base_name + ".xlsx"

    full_dump_path = os.path.join(folder_path, dump_file)
    print(f"Processing {full_dump_path}")

    # Construct full paths for the helper scripts (they remain in their own folder)
    readable_json_path = os.path.join(scripts_dir, "readable_json.py")
    json_data_filter_path = os.path.join(scripts_dir, "json_data_filter.py")
    excel_recording_data_path = os.path.join(scripts_dir, "excel_recording_data.py")

    # Step 1: Run readable_json.py with the working directory set to folder_path
    result = subprocess.run(
        ["/usr/local/bin/python3", readable_json_path, dump_file, json_file],
        cwd=folder_path
    )
    if result.returncode != 0:
        print(f"Error running readable_json.py on {dump_file} in {folder_path}")
        return

    # Step 2: Run json_data_filter.py with working directory set to folder_path
    result = subprocess.run(
        ["/usr/local/bin/python3", json_data_filter_path, json_file, filtered_json_file],
        cwd=folder_path
    )
    if result.returncode != 0:
        print(f"Error running json_data_filter.py on {json_file} in {folder_path}")
        return

    # Step 3: Run excel_recording_data.py with working directory set to folder_path
    result = subprocess.run(
        ["/usr/local/bin/python3", excel_recording_data_path, filtered_json_file, excel_file],
        cwd=folder_path
    )
    if result.returncode != 0:
        print(f"Error running excel_recording_data.py on {filtered_json_file} in {folder_path}")
        return

    print(f"Finished processing {dump_file}")

def main():
    # Base folder containing your 10 subfolders with the .dump files
    base_folder = "/Users/gulnurbora/Library/Mobile Documents/com~apple~CloudDocs/App Research/weather/mid_10"
    
    # Folder where the helper scripts are located
    scripts_dir = "/Users/gulnurbora/Library/Mobile Documents/com~apple~CloudDocs/App Research/scripts"

    # Iterate through each subfolder in the base folder
    for item in os.listdir(base_folder):
        folder_path = os.path.join(base_folder, item)
        if os.path.isdir(folder_path):
            # Find .dump files in this subfolder
            dump_files = [f for f in os.listdir(folder_path) if f.endswith(".dump")]
            if dump_files:
                for dump_file in dump_files:
                    process_dump_file(folder_path, dump_file, scripts_dir)

if __name__ == "__main__":
    main()
