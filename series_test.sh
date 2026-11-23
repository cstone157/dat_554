#!/usr/bin/env bash
set -euo pipefail

PROJ_PATH="tmp"
: "${PROJ_PATH:?Set PROJ_PATH to the project folder}"

# script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# if [[ "$PROJ_PATH" != /* ]]; then
#     PROJ_PATH="$(cd -- "$PROJ_PATH" && pwd)"
# fi

count=3

prompts=(
    # "Write a python package that includes a function to calculate the distance between two geographic coordinates using the Haversine formula."
    # "Write a python package for working with coordinates composed of latitude and longitude values.  It should include a function to calculate the distance between two geographic coordinates using the Haversine formula.  And a function to calculate the heading from one coordinate to another."
    # "Write a function that takes a file path and checks if the contents are formatted as a valid CSV."
    "How do I write a script to verify that an uploaded file is actually a properly structured CSV and not corrupted?"
    "Create a quick helper function that returns True if a file is a valid CSV and False otherwise."
    "Write a Python function using the built-in csv module to check if a file's contents are validly formatted."
    "Give me a Python function that opens a file, reads its contents, and validates that every row has the exact same number of columns."
    "Write a function in Python that checks if a file is a valid CSV, making sure to catch any exceptions if the file is empty, missing, or malformed."

)

# cd "$script_dir"
source graph/.venv/bin/activate

for prompt in "${prompts[@]}"; do
    output_dir="tmp/p_$count"
    mkdir -p "$output_dir"
    python3 graph/main.py -p "$output_dir" -s -u "$prompt" >> "$output_dir/output"
    count=$((count + 1))
done