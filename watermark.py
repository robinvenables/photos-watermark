#!/usr/bin/env python3
"""Create watermarked HEIC/HEIF/JPEG copies and embed copyright metadata.

Install: brew install exiftool && python3 -m pip install Pillow pillow-heif
Original files are never modified. Photos import and cleanup are handled separately.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tomllib
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps
from pillow_heif import from_pillow, register_heif_opener

register_heif_opener()
SUPPORTED = {".heic", ".heif", ".jpg", ".jpeg"}


def load_config(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with path.open("rb") as handle:
        return tomllib.load(handle)


def parse_colour(value: str) -> tuple[int, int, int]:
    value = value.strip().removeprefix("#")
    if len(value) != 6:
        raise ValueError("Colour must be a six-digit hex value, e.g. #FFFFFF")
    try:
        return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError as exc:
        raise ValueError(
            "Colour must be a six-digit hex value, e.g. #FFFFFF"
        ) from exc


def unique_destination(folder: Path, source: Path) -> Path:
    candidate = folder / source.name
    number = 1

    while candidate.exists():
        candidate = folder / f"{source.stem}_copyright_{number}{source.suffix}"
        number += 1

    return candidate


def resolve_font(font_path: str, size: int):
    path = Path(font_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Font file not found: {path}")
    return ImageFont.truetype(str(path), size)


def get_position(
    position: str,
    width: int,
    height: int,
    tw: int,
    th: int,
    margin: int,
):
    positions = {
        "bottom-right": (width - margin - tw, height - margin - th),
        "bottom-left": (margin, height - margin - th),
        "top-right": (width - margin - tw, margin),
        "top-left": (margin, margin),
        "bottom-centre": ((width - tw) // 2, height - margin - th),
        "top-centre": ((width - tw) // 2, margin),
    }

    if position not in positions:
        raise ValueError(f"Unsupported position: {position}")

    return tuple(max(0, v) for v in positions[position])


def draw_text(
    overlay: Image.Image,
    text: str,
    *,
    font: ImageFont.FreeTypeFont,
    colour: str,
    opacity: int,
    position: str,
    margin: int,
) -> None:
    draw = ImageDraw.Draw(overlay)
    rgb = parse_colour(colour)

    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    width, height = overlay.size
    x, y = get_position(position, width, height, tw, th, margin)

    # Correct for font bounding-box offsets.
    x -= bbox[0]
    y -= bbox[1]

    # Add a subtle shadow for contrast.
    draw.text(
        (x + 2, y + 2),
        text,
        font=font,
        fill=(0, 0, 0, min(opacity, 110)),
    )
    draw.text(
        (x, y),
        text,
        font=font,
        fill=(*rgb, opacity),
    )


def add_watermark(
    source: Path,
    destination: Path,
    text: str,
    *,
    font_path: str,
    font_ratio: float,
    colour: str,
    opacity: int,
    margin_ratio: float,
    position: str,
    caption: str | None = None,
    caption_font_ratio: float = 0.1,
    caption_margin_ratio: float = 0.05,
    caption_colour: str | None = None,
    caption_opacity: int | None = None,
) -> tuple[int, int]:

    with Image.open(source) as opened:
        # Apply EXIF orientation to pixels.
        image = ImageOps.exif_transpose(opened).convert("RGB")

    width, height = image.size

    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))

    # Copyright watermark.
    watermark_font = resolve_font(
        font_path,
        max(12, round(width * font_ratio)),
    )

    watermark_margin = max(8, round(width * margin_ratio))

    draw_text(
        overlay,
        text,
        font=watermark_font,
        colour=colour,
        opacity=opacity,
        position=position,
        margin=watermark_margin,
    )

    # Optional caption.
    if caption:
        caption_font = resolve_font(
            font_path,
            max(12, round(width * caption_font_ratio)),
        )

        caption_margin = max(0, round(width * caption_margin_ratio))

        draw_text(
            overlay,
            caption,
            font=caption_font,
            colour=caption_colour if caption_colour is not None else colour,
            opacity=caption_opacity if caption_opacity is not None else opacity,
            position="top-centre",
            margin=caption_margin,
        )

    result = Image.alpha_composite(
        image.convert("RGBA"),
        overlay,
    ).convert("RGB")

    if destination.suffix.lower() in {".heic", ".heif"}:
        from_pillow(result).save(destination, quality=95)
    else:
        result.save(
            destination,
            format="JPEG",
            quality=95,
            subsampling=0,
            optimize=True,
        )

    return width, height


def write_metadata(
    exiftool: str,
    source: Path,
    destination: Path,
    copyright_text: str,
    creator: str,
) -> None:

    command = [
        exiftool,
        "-overwrite_original",
        "-TagsFromFile",
        str(source),
        "-all:all",
        "-EXIF:Orientation#=1",
        f"-EXIF:Copyright={copyright_text}",
        f"-IPTC:By-line={creator}",
        f"-IPTC:CopyrightNotice={copyright_text}",
        "-IPTC:CopyrightStatus=Copyrighted",
        f"-XMP-dc:Creator={creator}",
        f"-XMP-dc:Rights={copyright_text}",
        "-XMP-xmpRights:Marked=True",
        f"-XMP-xmpRights:UsageTerms={copyright_text}",
        str(destination),
    ]

    result = subprocess.run(command, capture_output=True, text=True)

    if result.returncode:
        raise RuntimeError(
            result.stderr.strip() or "ExifTool metadata update failed"
        )


def build_parser():
    parser = argparse.ArgumentParser(
        description="Watermark HEIC/HEIF/JPEG photographs."
    )

    parser.add_argument("files", nargs="+", help="Input image files")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).with_name("watermark.toml"),
    )

    # Copyright watermark options.
    parser.add_argument("--name", help="Copyright owner name")
    parser.add_argument(
        "--year",
        type=int,
        help="Copyright year; defaults to current year",
    )
    parser.add_argument("--font", help="Font file path")
    parser.add_argument("--font-ratio", type=float)
    parser.add_argument("--colour", help="Text colour, e.g. #FFFFFF")
    parser.add_argument("--opacity", type=int, help="Text opacity, 0-255")
    parser.add_argument("--margin-ratio", type=float)
    parser.add_argument(
        "--position",
        choices=(
            "bottom-right",
            "bottom-left",
            "top-right",
            "top-left",
            "bottom-centre",
            "top-centre",
        ),
    )

    # Optional caption options.
    parser.add_argument(
        "--caption",
        help="Optional caption text displayed at the top-centre",
    )
    parser.add_argument("--caption-font-ratio", type=float)
    parser.add_argument("--caption-margin-ratio", type=float)
    parser.add_argument(
        "--caption-colour",
        help="Caption colour; defaults to watermark colour",
    )
    parser.add_argument(
        "--caption-opacity",
        type=int,
        help="Caption opacity, 0-255; defaults to watermark opacity",
    )

    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--exiftool", default="exiftool")

    return parser


def main() -> int:
    args = build_parser().parse_args()

    try:
        cfg = load_config(args.config)

        w = cfg["watermark"]
        a = cfg["appearance"]
        o = cfg["output"]
        c = cfg.get("caption", {})

        name = args.name if args.name is not None else str(w["name"])
        year = args.year if args.year is not None else datetime.now().year

        font = args.font if args.font is not None else str(a["font"])
        font_ratio = (
            args.font_ratio
            if args.font_ratio is not None
            else float(a["font_ratio"])
        )
        colour = (
            args.colour
            if args.colour is not None
            else str(a["colour"])
        )
        opacity = (
            args.opacity
            if args.opacity is not None
            else int(a["opacity"])
        )
        margin_ratio = (
            args.margin_ratio
            if args.margin_ratio is not None
            else float(a["margin_ratio"])
        )
        position = (
            args.position
            if args.position is not None
            else str(a["position"])
        )

        caption = args.caption
        caption_font_ratio = (
            args.caption_font_ratio
            if args.caption_font_ratio is not None
            else float(c.get("font_ratio", 0.1))
        )
        caption_margin_ratio = (
            args.caption_margin_ratio
            if args.caption_margin_ratio is not None
            else float(c.get("margin_ratio", 0.05))
        )
        caption_colour = args.caption_colour
        caption_opacity = args.caption_opacity

        output_dir = (
            args.output_dir
            if args.output_dir is not None
            else Path(str(o["directory"]))
        ).expanduser()

        # Validate settings before processing any files.
        if not name.strip():
            raise ValueError("Copyright owner name cannot be empty")

        if not 0 <= opacity <= 255:
            raise ValueError("--opacity must be between 0 and 255")

        if font_ratio <= 0 or margin_ratio < 0:
            raise ValueError(
                "Font ratio must be positive; margin ratio cannot be negative"
            )

        if caption_font_ratio <= 0 or caption_margin_ratio < 0:
            raise ValueError(
                "Caption font ratio must be positive; "
                "caption margin ratio cannot be negative"
            )

        if args.caption_opacity is not None and not 0 <= args.caption_opacity <= 255:
            raise ValueError("--caption-opacity must be between 0 and 255")

        parse_colour(colour)

        if caption_colour is not None:
            parse_colour(caption_colour)

        # Validate font before starting the batch.
        Path(font).expanduser().resolve(strict=True)

        exiftool = shutil.which(args.exiftool)
        if exiftool is None:
            raise FileNotFoundError(
                "ExifTool not found. Install it with: brew install exiftool"
            )

        output_dir.mkdir(parents=True, exist_ok=True)

        copyright_text = (
            f"Copyright © {year} {name}. All rights reserved."
        )

        ok = failed = 0

        for item in args.files:
            source = Path(item).expanduser()
            destination = None

            try:
                if not source.is_file():
                    raise FileNotFoundError(
                        f"Input file not found: {source}"
                    )

                if source.suffix.lower() not in SUPPORTED:
                    raise ValueError(
                        f"Unsupported file type: {source.suffix}"
                    )

                destination = unique_destination(output_dir, source)

                dimensions = add_watermark(
                    source,
                    destination,
                    copyright_text,
                    font_path=font,
                    font_ratio=font_ratio,
                    colour=colour,
                    opacity=opacity,
                    margin_ratio=margin_ratio,
                    position=position,
                    caption=caption,
                    caption_font_ratio=caption_font_ratio,
                    caption_margin_ratio=caption_margin_ratio,
                    caption_colour=caption_colour,
                    caption_opacity=caption_opacity,
                )

                write_metadata(
                    exiftool,
                    source,
                    destination,
                    copyright_text,
                    name,
                )

                print(
                    f"OK: {source.name} -> {destination} "
                    f"({dimensions[0]}x{dimensions[1]})"
                )
                ok += 1

            except Exception as exc:
                # Remove partial output from this attempt.
                if destination is not None and destination.exists():
                    destination.unlink()

                print(f"ERROR: {source}: {exc}", file=sys.stderr)
                failed += 1

        print(
            f"\nCompleted: {ok} successful, {failed} failed."
        )

        return 1 if failed else 0

    except Exception as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
