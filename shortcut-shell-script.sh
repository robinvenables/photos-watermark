#!/bin/bash
set -euo pipefail

PROJECT="$HOME/projects/watermark"
WRAPPER="$PROJECT/run-watermark.sh"

LOG="$HOME/Library/Logs/watermark.log"
STAGING="$HOME/Pictures/Watermark-Input"
OUTPUT="$HOME/Pictures/Watermark-Output"

exec >> "$LOG" 2>&1

echo "===== $(date) ====="
echo "Arguments received: $#"

# Validate the environment.
if [[ ! -x "$WRAPPER" ]]; then
    echo "ERROR: Wrapper not found or not executable: $WRAPPER"
    exit 1
fi

mkdir -p "$STAGING" "$OUTPUT"

if [[ "$#" -eq 0 ]]; then
    echo "ERROR: No input files received."
    exit 1
fi

for item in "$@"; do
    echo "Input: $item"

    # Convert file URL to a decoded POSIX path.
    if [[ "$item" == file://* ]]; then
        item="${item#file://}"
        item=$(/usr/bin/python3 -c \
            'import sys, urllib.parse; print(urllib.parse.unquote(sys.argv[1]))' \
            "$item")
    fi

    if [[ ! -f "$item" ]]; then
        echo "ERROR: Source file not found: $item"
        exit 1
    fi

    original_filename=$(basename "$item")
    extension="${original_filename##*.}"

    # Generate a unique UTC ISO 8601 timestamp.
    timestamp=$(/usr/bin/python3 -c \
        'from datetime import datetime, timezone; print(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ"))')

    filename="${timestamp}.${extension}"

    staged_file="$STAGING/$filename"
    output_file="$OUTPUT/$filename"

    # Copy the Photos export into staging.
    /bin/cp -f "$item" "$staged_file"
    echo "Staged: $staged_file"

    # Run the watermark processor.
    "$WRAPPER" "$staged_file"
    echo "Watermark processing completed."

    # Verify the expected output.
    if [[ ! -s "$output_file" ]]; then
        echo "ERROR: Expected output not found: $output_file"
        exit 1
    fi

    echo "Output ready: $output_file"

    # Import the output into the Watermarked album.
    import_count=$(/usr/bin/osascript - "$output_file" <<'APPLESCRIPT'
on run argv
    set imagePath to item 1 of argv

    tell application "Photos"
        set targetAlbum to album "Watermarked"
        set importedItems to import {POSIX file imagePath} into targetAlbum
        return count of importedItems
    end tell
end run
APPLESCRIPT
)

    # Check the import result.
    if ! [[ "$import_count" =~ ^[0-9]+$ ]] || (( import_count < 1 )); then
        echo "ERROR: Photos import was not confirmed: $output_file"
        exit 1
    fi

    echo "Photos import reported: $import_count item(s)"

    # Delete the processed output only after successful Photos import.
    if [[ -f "$output_file" ]]; then
        /bin/rm "$output_file"
        echo "Deleted imported output: $output_file"
    else
        echo "WARNING: Output file already absent: $output_file"
    fi

    # Delete staging input after successful Photos import.
    if [[ -f "$staged_file" ]]; then
        /bin/rm "$staged_file"
        echo "Deleted staging file: $staged_file"
    fi
done

echo "===== Processing and import completed ====="
