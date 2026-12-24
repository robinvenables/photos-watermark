# Photos Watermark

A Python-based photo watermarking workflow for macOS. It adds copyright watermarks and optional captions to images, writes copyright metadata, and imports the processed images into Apple Photos.

The workflow combines a Python image processor, a shell wrapper, a TOML configuration file, and an Apple Shortcut.

## Features

- Add a configurable copyright watermark.
- Add an optional caption at the top of the image.
- Configure watermark and caption appearance independently.
- Support JPEG and HEIC/HEIF input.
- Preserve the original image dimensions.
- Write copyright metadata to EXIF, IPTC, and XMP fields using ExifTool.
- Configure defaults in a TOML file.
- Override configuration values through command-line arguments.
- Use the current year automatically when no year is specified.
- Process individual images or batches.
- Integrate with Apple Photos using a macOS Shortcut.
- Import processed images into a dedicated Photos album.
- Keep the original Photos items unchanged.

## Architecture

The workflow uses the following components:

| Component | Purpose |
|---|---|
| `watermark.py` | Processes images and applies watermarks and captions. |
| `watermark.toml` | Stores default settings. |
| `run-watermark.sh` | Shell wrapper that runs the Python processor. |
| `shortcut-shell-script.sh` | Handles file staging, processing, Photos import, and cleanup. |
| Apple Shortcut | Connects the macOS Photos Share Sheet to the processing workflow. |
| ExifTool | Writes copyright metadata to image files. |

### Processing workflow

1. Select one or more images in Apple Photos.
2. Run **Watermark Photos** from the Share Sheet.
3. The Shortcut passes the selected image file URLs to shortcut-shell-script.sh.
4. The shell script converts the file URLs to filesystem paths and copies the images to the staging directory.
5. The shell script calls run-watermark.sh for each image.
6. The Python processor applies the watermark and optional caption.
7. The processed images are written to the output directory.
8. The shell script imports the processed images into the Watermarked Photos album.
9. Temporary staging and output files are deleted after successful import.

The original images in Photos remain unchanged.

## Requirements

- macOS
- Python 3
- Pillow
- `pillow-heif`
- ExifTool
- Apple Photos
- Apple Shortcuts

The Python dependencies can be installed with:

```bash
python3 -m pip install Pillow pillow-heif
```

ExifTool must also be installed and available in the system PATH.

## Project structure

```text
watermark/
├── watermark.py
├── watermark.toml
├── run-watermark.sh
├── shortcut-shell-script.sh
└── README.md
```

## Configuration

The default configuration is stored in `watermark.toml`.

Example:

```toml
[watermark]
name = "Your Name"

[appearance]
font = "/System/Library/Fonts/Supplemental/Arial.ttf"
font_ratio = 0.01
colour = "#FFFFFF"
opacity = 165
margin_ratio = 0.02
position = "bottom-right"

[output]
directory = "~/Pictures/Watermark-Output"

[caption]
font_ratio = 0.1
margin_ratio = 0.05
```

### Watermark settings

| Setting | Description |
|---|---|
| `name` | Copyright owner name. |
| `font` | Font file path. |
| `font_ratio` | Watermark font size relative to image width. |
| `colour` | Watermark colour in hexadecimal format. |
| `opacity` | Watermark opacity, from 0 to 255. |
| `margin_ratio` | Margin relative to image dimensions. |
| `position` | Watermark position. |

### Caption settings

Captions are optional. When supplied, the caption appears at the top-centre of the image.

Caption appearance can be configured independently. If no caption-specific font, colour, or opacity is supplied, the watermark appearance settings are used.

## Command-line usage

Run the processor through the shell wrapper:

```bash
./run-watermark.sh "/path/to/image.jpeg"
```

The processor also supports command-line overrides for settings such as:

- Copyright owner name
- Copyright year
- Font
- Font size ratio
- Colour and opacity
- Margin
- Watermark position
- Output directory
- Caption text and appearance

Use the processor's help option to view the available arguments:

```bash
python3 watermark.py --help
```

## Output

The processor writes watermarked images to the configured output directory.

The image dimensions are preserved. However, the processor re-encodes images, so the output is not guaranteed to be pixel-identical to the source.

The Photos Share Sheet may export HEIC images as JPEG. The original HEIC items remain in Photos.

## macOS Photos integration

The Apple Shortcut provides the user-facing workflow.

**Shortcut name:** `Watermark Photos`

**Photos album:** `Watermarked`

The Shortcut uses a shell script to process selected images and import the results into Photos.

The Shortcut may require **Full Disk Access** in macOS System Settings → Privacy & Security → Full Disk Access to access the temporary Photos Share Sheet exports.

The workflow uses these directories:

| Directory | Purpose |
|---|---|
| `~/Pictures/Watermark-Input` | Temporary input staging. |
| `~/Pictures/Watermark-Output` | Processed image output. |
| `~/Library/Logs/watermark.log` | Processing log. |

The Shortcut assigns a unique UTC timestamp-based filename to each processed image. This allows the same source image to be processed more than once, for example with different captions, without filename conflicts in Photos.

## Important notes

- The processor does not modify the original source image.
- Image dimensions are preserved, but image encoding can affect quality and colour.
- The output colour profile should be checked when comparing source and processed images.
- Temporary files are deleted only after Photos reports a successful import.
- A successful import report does not replace visual verification in Photos.

## Licence

This project is licensed under the MIT License.
See the [LICENSE](LICENSE) file for details.