#!/usr/bin/env python3
"""Convert a chroma-keyed portrait into FE8 portrait graphics.

The source image must contain a single bust on a magenta background. The
result uses one shared 16-color palette and includes a main portrait, chibi,
and static mouth/eye frames suitable for the existing FE8 face engine.
"""

from __future__ import annotations

import argparse
import struct
from pathlib import Path

from PIL import Image, ImageFilter


PORTRAIT_BACKGROUND = (164, 205, 156)
KEY_RED_MIN = 190
KEY_BLUE_MIN = 140
KEY_GREEN_MAX = 100


def is_key_color(rgb: tuple[int, int, int]) -> bool:
    red, green, blue = rgb
    return red >= KEY_RED_MIN and blue >= KEY_BLUE_MIN and green <= KEY_GREEN_MAX


def keyed_subject(source: Image.Image) -> tuple[Image.Image, tuple[int, int, int, int]]:
    source = source.convert("RGB")
    mask = Image.new("1", source.size)
    source_pixels = source.load()
    mask_pixels = mask.load()

    for y in range(source.height):
        for x in range(source.width):
            mask_pixels[x, y] = not is_key_color(source_pixels[x, y])

    bounds = mask.getbbox()
    if bounds is None:
        raise ValueError("No foreground subject found against the magenta background")

    return source, bounds


def fit_subject(
    source: Image.Image,
    bounds: tuple[int, int, int, int],
    size: tuple[int, int],
    *,
    crop_bottom_ratio: float = 1.0,
    flip: bool = False,
) -> Image.Image:
    left, top, right, bottom = bounds
    bottom = top + round((bottom - top) * crop_bottom_ratio)
    subject = source.crop((left, top, right, bottom))

    scale = min(size[0] / subject.width, size[1] / subject.height)
    fitted_size = (
        max(1, round(subject.width * scale)),
        max(1, round(subject.height * scale)),
    )
    subject = subject.resize(fitted_size, Image.Resampling.NEAREST)

    if flip:
        subject = subject.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    canvas = Image.new("RGB", size, PORTRAIT_BACKGROUND)
    x = (size[0] - fitted_size[0]) // 2
    y = size[1] - fitted_size[1]

    subject_mask = Image.new("1", fitted_size)
    subject_pixels = subject.load()
    mask_pixels = subject_mask.load()

    for sy in range(subject.height):
        for sx in range(subject.width):
            mask_pixels[sx, sy] = not is_key_color(subject_pixels[sx, sy])

    canvas.paste(subject, (x, y), subject_mask)
    return canvas


def repair_small_gaps(image: Image.Image) -> Image.Image:
    """Fill one-pixel chroma cracks created by reducing detailed armor.

    The high-resolution source contains many intentional, hairline openings
    between plates and cape strips. At 96x80 those openings read as accidental
    holes. A 3x3 morphological close identifies only the narrow gaps, then the
    new pixels are interpolated from nearby subject colors. The outer silhouette
    and larger negative spaces remain untouched.
    """
    image = image.convert("RGB")
    foreground = Image.new("L", image.size, 0)
    foreground_pixels = foreground.load()
    image_pixels = image.load()

    for y in range(image.height):
        for x in range(image.width):
            if image_pixels[x, y] != PORTRAIT_BACKGROUND:
                foreground_pixels[x, y] = 255

    # Five pixels at the final portrait scale is still a small armor seam, but
    # it is large enough to close the diagonal one-pixel channels produced by
    # the original high-resolution cape and plate separations.
    closed = foreground.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    closed_pixels = closed.load()
    repaired = image.copy()
    repaired_pixels = repaired.load()

    for y in range(image.height):
        for x in range(image.width):
            if foreground_pixels[x, y] or not closed_pixels[x, y]:
                continue

            neighbors: list[tuple[int, int, int]] = []
            for radius in (1, 2, 3):
                for ny in range(max(0, y - radius), min(image.height, y + radius + 1)):
                    for nx in range(max(0, x - radius), min(image.width, x + radius + 1)):
                        color = image_pixels[nx, ny]
                        if color != PORTRAIT_BACKGROUND:
                            neighbors.append(color)
                if neighbors:
                    break

            if neighbors:
                repaired_pixels[x, y] = tuple(
                    round(sum(color[channel] for color in neighbors) / len(neighbors))
                    for channel in range(3)
                )

    # The lower half is a bust, not separated map-sprite limbs. Interpolate
    # short background runs between two painted edges so the shoulder, chest,
    # and cape remain a continuous portrait after 4-bit quantization.
    repaired_pixels = repaired.load()
    bust_start = round(image.height * 0.40)
    for y in range(image.height):
        x = 1
        max_gap = 4 if y < bust_start else image.width
        while x < image.width - 1:
            if repaired_pixels[x, y] != PORTRAIT_BACKGROUND:
                x += 1
                continue

            start = x
            while x < image.width and repaired_pixels[x, y] == PORTRAIT_BACKGROUND:
                x += 1
            end = x
            gap = end - start

            if (
                gap <= max_gap
                and start > 0
                and end < image.width
                and repaired_pixels[start - 1, y] != PORTRAIT_BACKGROUND
                and repaired_pixels[end, y] != PORTRAIT_BACKGROUND
            ):
                left_color = repaired_pixels[start - 1, y]
                right_color = repaired_pixels[end, y]
                for offset, px in enumerate(range(start, end), 1):
                    mix = offset / (gap + 1)
                    repaired_pixels[px, y] = tuple(
                        round(left_color[channel] * (1 - mix) + right_color[channel] * mix)
                        for channel in range(3)
                    )

    return repaired


def build_shared_palette(
    images: list[Image.Image],
    accent_color: tuple[int, int, int] | None = None,
) -> Image.Image:
    width = max(image.width for image in images)
    height = sum(image.height for image in images)
    combined = Image.new("RGB", (width, height), PORTRAIT_BACKGROUND)

    y = 0
    for image in images:
        combined.paste(image, (0, y))
        y += image.height

    quantized = combined.quantize(
        colors=16,
        method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
    )
    source_palette = quantized.getpalette()[: 16 * 3]
    colors = [tuple(source_palette[i : i + 3]) for i in range(0, 16 * 3, 3)]

    background_index = min(
        range(len(colors)),
        key=lambda i: sum(
            (colors[i][channel] - PORTRAIT_BACKGROUND[channel]) ** 2
            for channel in range(3)
        ),
    )
    ordered = [colors[background_index]] + [
        color for i, color in enumerate(colors) if i != background_index
    ]
    if accent_color is not None and min(
        sum((color[channel] - accent_color[channel]) ** 2 for channel in range(3))
        for color in ordered[1:]
    ) > 32**2:
        # Median-cut can discard a small but identity-defining accent such as
        # Aang's blue arrow. Replace the nearest redundant warm tone only when
        # the requested accent is not already represented.
        closest_pair = min(
            (
                (sum((ordered[i][channel] - ordered[j][channel]) ** 2 for channel in range(3)), j)
                for i in range(1, len(ordered))
                for j in range(i + 1, len(ordered))
            ),
            key=lambda pair: pair[0],
        )
        ordered[closest_pair[1]] = accent_color

    palette = Image.new("P", (1, 1))
    flat_palette = [channel for color in ordered for channel in color]
    palette.putpalette(flat_palette + [0] * (768 - len(flat_palette)))
    return palette


def apply_palette(image: Image.Image, palette: Image.Image) -> Image.Image:
    indexed = image.quantize(palette=palette, dither=Image.Dither.NONE)
    pixels = indexed.load()
    rgb_pixels = image.load()
    flat_palette = palette.getpalette()[: 16 * 3]
    palette_colors = [
        tuple(flat_palette[index : index + 3])
        for index in range(0, 16 * 3, 3)
    ]

    # Reserve index zero exclusively for the keyed background. Pillow may
    # otherwise map dark armor pixels to that index during palette reduction,
    # which appears in-game as green pinholes and broken bands through the bust.
    for y in range(image.height):
        for x in range(image.width):
            if rgb_pixels[x, y] == PORTRAIT_BACKGROUND:
                pixels[x, y] = 0
            elif not 1 <= pixels[x, y] <= 15:
                source_color = rgb_pixels[x, y]
                pixels[x, y] = min(
                    range(1, 16),
                    key=lambda index: sum(
                        (palette_colors[index][channel] - source_color[channel]) ** 2
                        for channel in range(3)
                    ),
                )

    return indexed


def pack_tileset(main: Image.Image) -> Image.Image:
    packed = Image.new("P", (256, 32), 0)
    packed.putpalette(main.getpalette())

    def copy(source_box: tuple[int, int, int, int], destination: tuple[int, int]) -> None:
        packed.paste(main.crop(source_box), destination)

    copy((16, 0, 80, 32), (0, 0))
    copy((16, 32, 80, 64), (64, 0))
    copy((16, 64, 48, 80), (128, 0))
    copy((48, 64, 80, 80), (128, 16))
    copy((0, 48, 16, 80), (160, 0))
    copy((80, 48, 96, 80), (176, 0))

    # The face engine expects two 32x16 eye frames at tiles 24 and 88.
    # Reusing the open-eye region keeps the portrait stable until hand-drawn
    # blink frames are supplied.
    copy((32, 24, 64, 40), (192, 0))
    copy((32, 24, 64, 40), (192, 16))

    # The stats-screen renderer replaces the face's mouth region with tiles
    # 28-31 and 60-63. Copy the matching main-image tiles into those slots;
    # leaving them blank produces a conspicuous 32x16 rectangle.
    packed.paste(packed.crop((80, 8, 112, 16)), (224, 0))
    packed.paste(packed.crop((80, 16, 112, 24)), (224, 8))
    return packed


def build_mouth(main: Image.Image) -> Image.Image:
    mouth = Image.new("P", (32, 96), 0)
    mouth.putpalette(main.getpalette())
    static_frame = main.crop((32, 40, 64, 56))

    for frame in range(6):
        mouth.paste(static_frame, (0, frame * 16))

    return mouth


def write_agb_palette(palette_image: Image.Image, output: Path) -> None:
    palette = palette_image.getpalette()[: 16 * 3]
    result = bytearray()

    for index in range(16):
        red, green, blue = palette[index * 3 : index * 3 + 3]
        gba_color = (red >> 3) | ((green >> 3) << 5) | ((blue >> 3) << 10)
        result.extend(struct.pack("<H", gba_color))

    output.write_bytes(result)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("name")
    parser.add_argument("--output-dir", type=Path, default=Path("graphics/portrait"))
    parser.add_argument("--flip", action="store_true")
    parser.add_argument(
        "--accent-color",
        help="reserve one palette entry as R,G,B for a small identity-defining accent",
    )
    args = parser.parse_args()

    source, bounds = keyed_subject(Image.open(args.source))
    main_rgb = repair_small_gaps(fit_subject(source, bounds, (96, 80), flip=args.flip))
    chibi_rgb = main_rgb.crop((16, 0, 80, 64)).resize(
        (32, 32),
        Image.Resampling.NEAREST,
    )
    accent_color = None
    if args.accent_color:
        channels = tuple(int(channel) for channel in args.accent_color.split(","))
        if len(channels) != 3 or any(not 0 <= channel <= 255 for channel in channels):
            parser.error("--accent-color must be R,G,B with channels from 0 to 255")
        accent_color = channels
    palette = build_shared_palette([main_rgb, chibi_rgb], accent_color)
    main = apply_palette(main_rgb, palette)
    chibi = apply_palette(chibi_rgb, palette)
    tileset = pack_tileset(main)
    mouth = build_mouth(main)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    prefix = args.output_dir / f"portrait_{args.name}"
    tileset.save(prefix.with_name(prefix.name + "_tileset.png"), bits=4)
    chibi.save(prefix.with_name(prefix.name + "_chibi.png"), bits=4)
    mouth.save(prefix.with_name(prefix.name + "_mouth.png"), bits=4)
    main.save(prefix.with_name(prefix.name + "_preview.png"), bits=4)
    write_agb_palette(palette, prefix.with_name(prefix.name + "_palette.agbpal"))


if __name__ == "__main__":
    main()
