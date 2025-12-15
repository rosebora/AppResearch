import json
from collections import defaultdict, Counter
import re
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
import argparse

parser = argparse.ArgumentParser(
    description="Turn a filtered JSON (f_*.json) into an Excel workbook"
)
parser.add_argument("input_json",
                    help="Path to the filtered JSON file (e.g. f_safety.json)")
parser.add_argument("output_xlsx",
                    help="Path where the .xlsx should be saved")
args = parser.parse_args()

input_file  = args.input_json
output_file = args.output_xlsx


def extract_domain(url):
    try:
        return url.split("//")[1].split("/")[0]
    except IndexError:
        return None

def generalize_location(data):
    location_pattern = re.compile(r"[+-]?\d{1,2}\.\d{1,},\s*[+-]?\d{1,3}\.\d{1,}")
    if location_pattern.match(data):
        return "location"
    return data

def set_sheet_styles(sheet):
    font = Font(name="Times New Roman", size=12)
    for row in sheet.iter_rows():
        for cell in row:
            cell.font = font

    # Auto-adjust column width for readability
    for col in sheet.columns:
        max_length = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.value:
                max_length = max(max_length, len(str(cell.value)))
        sheet.column_dimensions[col_letter].width = max_length + 5  # Extra padding for readability

    for row in sheet.iter_rows():
        sheet.row_dimensions[row[0].row].height = 20  # Adjust row height for visibility

def process_json(input_file, output_file):
    with open(input_file, 'r') as f:
        data = json.load(f)

    # Define a UUID pattern (e.g., 123e4567-e89b-12d3-a456-426614174000)
    uuid_pattern = re.compile(r'\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b')

    # Containers for non-UUID data
    non_uuid_rows = []
    non_uuid_summary_data = defaultdict(lambda: {"domains": Counter(), "GET": 0, "POST": 0, "label": None})

    # Containers for UUID data
    uuid_rows = []
    uuid_summary_data = defaultdict(lambda: {"domains": Counter(), "GET": 0, "POST": 0, "label": None})

    for entry in data:
        metadata = entry.get('metadata', [])
        domain_name = extract_domain(entry.get('item', {}).get('request', {}).get('url', ''))
        method = entry.get('item', {}).get('request', {}).get('method', '')

        for meta in metadata:
            label = meta.get('label', 'N/A')
            if label == "common_urls":
                continue
            match = meta.get('match', 'N/A')
            
            # Check if this match contains a UUID
            if uuid_pattern.search(match):
                uuid_rows.append({
                    'Domain Name': domain_name,
                    'Data Labels Sent Out': label,
                    'Actual Data Sent Out': match,
                    'Method': method
                })
                # Use the raw UUID as the key in summary stats
                uuid_summary_data[match]["domains"][domain_name] += 1
                uuid_summary_data[match]["label"] = label
                if method == "GET":
                    uuid_summary_data[match]["GET"] += 1
                elif method == "POST":
                    uuid_summary_data[match]["POST"] += 1
            else:
                generalized_match = generalize_location(match)
                non_uuid_rows.append({
                    'Domain Name': domain_name,
                    'Data Labels Sent Out': label,
                    'Actual Data Sent Out': match,
                    'Method': method
                })
                non_uuid_summary_data[generalized_match]["domains"][domain_name] += 1
                non_uuid_summary_data[generalized_match]["label"] = label
                if method == "GET":
                    non_uuid_summary_data[generalized_match]["GET"] += 1
                elif method == "POST":
                    non_uuid_summary_data[generalized_match]["POST"] += 1

    # Sort rows by 'Actual Data Sent Out'
    non_uuid_rows.sort(key=lambda x: x['Actual Data Sent Out'])
    uuid_rows.sort(key=lambda x: x['Actual Data Sent Out'])

    # Create an Excel workbook with multiple sheets
    wb = Workbook()
    
    # Non-UUID sheets
    summary_sheet = wb.active
    summary_sheet.title = "Data Summary"
    detailed_sheet = wb.create_sheet(title="Detailed")
    metrics_sheet = wb.create_sheet(title="Metrics")
    
    # UUID-specific sheets
    uuid_summary_sheet = wb.create_sheet(title="UUID Summary")
    uuid_detailed_sheet = wb.create_sheet(title="UUID Detailed")
    uuid_metrics_sheet = wb.create_sheet(title="UUID Metrics")
    
    # Additional sheet (unchanged from original)
    basics_sheet = wb.create_sheet(title="Summary")

    # Write non-UUID summary table to "Data Summary" sheet
    summary_sheet.append([
        'Actual Data Sent Out', 'Data Labels Sent Out', 
        'Number of Different Domain Names', 'Number of GETs', 
        'Number of POSTs', 'Domain Names'
    ])
    for match, details in non_uuid_summary_data.items():
        summary_sheet.append([
            match,
            details["label"],
            len(details["domains"]),
            details["GET"],
            details["POST"],
            ', '.join(details["domains"].keys())
        ])

    # Write non-UUID detailed table to "Detailed" sheet
    detailed_sheet.append(['Domain Name', 'Data Labels Sent Out', 'Actual Data Sent Out', 'Method'])
    for row in non_uuid_rows:
        detailed_sheet.append([
            row['Domain Name'],
            row['Data Labels Sent Out'],
            row['Actual Data Sent Out'],
            row['Method']
        ])
    
    # Write non-UUID metrics to "Metrics" sheet
    metrics_sheet.append(['Actual Data Sent Out', 'Most Interacted Domain', 'Number of GETs', 'Number of POSTs'])
    for match, details in non_uuid_summary_data.items():
        if details["domains"]:
            most_interacted_domain, _ = details["domains"].most_common(1)[0]
            metrics_sheet.append([
                match,
                most_interacted_domain,
                details["GET"],
                details["POST"]
            ])
    
    # Write UUID summary table to "UUID Summary" sheet
    uuid_summary_sheet.append([
        'UUID', 'Data Labels Sent Out', 
        'Number of Different Domain Names', 'Number of GETs', 
        'Number of POSTs', 'Domain Names'
    ])
    for uuid, details in uuid_summary_data.items():
        uuid_summary_sheet.append([
            uuid,
            details["label"],
            len(details["domains"]),
            details["GET"],
            details["POST"],
            ', '.join(details["domains"].keys())
        ])

    # Write UUID detailed table to "UUID Detailed" sheet
    uuid_detailed_sheet.append(['Domain Name', 'Data Labels Sent Out', 'Actual Data Sent Out', 'Method'])
    for row in uuid_rows:
        uuid_detailed_sheet.append([
            row['Domain Name'],
            row['Data Labels Sent Out'],
            row['Actual Data Sent Out'],
            row['Method']
        ])
    
    # Write UUID metrics to "UUID Metrics" sheet
    uuid_metrics_sheet.append(['UUID', 'Most Interacted Domain', 'Number of GETs', 'Number of POSTs'])
    for uuid, details in uuid_summary_data.items():
        if details["domains"]:
            most_interacted_domain, _ = details["domains"].most_common(1)[0]
            uuid_metrics_sheet.append([
                uuid,
                most_interacted_domain,
                details["GET"],
                details["POST"]
            ])

    # Write the new "Summary" sheet with additional fields (unchanged)
    basics_sheet.append([
        "App Name", "ID", "Popularity", "Version", "Date Tested",
        "Certificate Level Pinning/App Level Encryption", "Claimed Data Linked",
        "Claimed Data Not Linked", "Match Claims?", "Inaccurate Data Rep", "Interaction Notes"
    ])

    # Add dropdowns for "Popularity" and "Certificate Level Pinning/App Level Encryption"
    popularity_choices = DataValidation(type="list", formula1='"Top Tier,Middle Tier,Lower Tier"', allow_blank=True)
    encryption_choices = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)

    # Apply dropdowns to appropriate columns in the "Summary" sheet
    basics_sheet.add_data_validation(popularity_choices)
    basics_sheet.add_data_validation(encryption_choices)

    for row in range(2, 100):  # Assuming at most 100 rows for now
        popularity_choices.add(basics_sheet[f"C{row}"])
        encryption_choices.add(basics_sheet[f"F{row}"])

    # Apply styles to all sheets and auto-adjust cell sizes
    for sheet in [summary_sheet, detailed_sheet, metrics_sheet, 
                  uuid_summary_sheet, uuid_detailed_sheet, uuid_metrics_sheet, basics_sheet]:
        set_sheet_styles(sheet)

    # Save the Excel file
    wb.save(output_file)

process_json(input_file, output_file)

print(f"Data has been processed and saved to {output_file}")
