from mitmproxy.io import FlowReader
import json
import argparse

parser = argparse.ArgumentParser(
    description="Convert a mitmproxy .dump file into a pretty JSON list"
)
parser.add_argument("input_dump",
                    help="Path to the .dump file you want to read")
parser.add_argument("output_json",
                    help="Path where the resulting .json should be written")
args = parser.parse_args()

input_dump  = args.input_dump
output_json = args.output_json

flows_list = []

with open(input_dump, "rb") as f:
    reader = FlowReader(f)
    for flow in reader.stream():
        # Filter out non-GET/POST requests
        if flow.request.method not in ["GET", "POST"]:
            continue

        entry = {
            "request": {
                "method": flow.request.method,
                "url": flow.request.url,
                "headers": dict(flow.request.headers),
            },
            "response": {
                "status_code": flow.response.status_code if flow.response else None,
                "headers": dict(flow.response.headers) if flow.response else None,
            },
        }

        # Attempt to decode the request body as text.
        try:
            # This tries to decode using the default (UTF-8)
            entry["request"]["body"] = flow.request.get_text()
        except Exception:
            # If decoding fails, fallback to using Latin-1 (which won't fail)
            try:
                entry["request"]["body"] = flow.request.get_content().decode("latin1", errors="replace")
            except Exception:
                entry["request"]["body"] = "Could not decode body"

        flows_list.append(entry)

with open(output_json, "w") as f:
    json.dump(flows_list, f, indent=4)
