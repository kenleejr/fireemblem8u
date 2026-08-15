#!/usr/bin/env python3
"""Build Toph's one-tile FE8 standing and movement map sprites.

The ImageGen source is a 4-column by 3-row chroma sheet:
front, left, right, back; idle, step A, step B.  Class slot 0x78 uses the
Fallen Prince icon/motion channel, whose wait sheet is three 16x16 frames and
whose movement sheet is fifteen 32x32 frames.
"""

from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "graphics/unit_icon/source/toph_map_sprite_reference.png"
WAIT_OUT = ROOT / "graphics/unit_icon/wait/unit_icon_wait_Fallen_Prince_sheet.png"
MOVE_OUT = ROOT / "graphics/unit_icon/move/unit_icon_move_Fallen_Prince_sheet.png"
PREVIEW_OUT = ROOT / "graphics/unit_icon/source/toph_map_sprite_preview.png"
PALETTE_SOURCE = ROOT / "graphics/unit_icon/wait/unit_icon_wait_General_sheet.png"

FRAME_SIZE = 32
TILE_SIZE = 16


def is_green(pixel):
    red, green, blue, *_ = pixel
    return green > 145 and green > red * 1.35 and green > blue * 1.35


def extract_pose(source, column, row):
    cell_w = source.width // 4
    cell_h = source.height // 3
    cell = source.crop(
        (column * cell_w, row * cell_h, (column + 1) * cell_w, (row + 1) * cell_h)
    ).convert("RGBA")

    pixels = cell.load()
    points = []
    for y in range(cell.height):
        for x in range(cell.width):
            if is_green(pixels[x, y]):
                pixels[x, y] = (0, 0, 0, 0)
            else:
                points.append((x, y))

    if not points:
        raise RuntimeError(f"No sprite found in source cell {column}, {row}")

    left = min(x for x, _ in points)
    top = min(y for _, y in points)
    right = max(x for x, _ in points) + 1
    bottom = max(y for _, y in points) + 1
    return cell.crop((left, top, right, bottom))


def fit_pose(pose):
    # Toph is a child and should read smaller than FE8's adult infantry while
    # still occupying one logical map tile.
    scale = min(14 / pose.width, 15 / pose.height)
    size = (max(1, round(pose.width * scale)), max(1, round(pose.height * scale)))
    pose = pose.resize(size, Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (FRAME_SIZE, FRAME_SIZE), (0, 0, 0, 0))
    x = (FRAME_SIZE - pose.width) // 2
    y = FRAME_SIZE - pose.height - 1
    canvas.alpha_composite(pose, (x, y))
    return canvas


def to_fe8_palette(image, palette):
    out = Image.new("P", image.size, 0)
    out.putpalette(list(palette[:48]) + [0] * (768 - 48))

    for y in range(image.height):
        for x in range(image.width):
            red, green, blue, alpha = image.getpixel((x, y))
            if alpha < 96:
                out.putpixel((x, y), 0)
                continue

            light = (red + green + blue) / 3
            is_skin = red > green * 1.12 and red > blue * 1.35 and light > 75
            is_cream = red > 130 and green > 110 and blue < red * 0.82
            is_gold = red > 120 and green > 80 and blue < 85
            is_clothing = green > red * 0.86 and green > blue * 1.12

            if light < 34:
                index = 15
            elif is_gold and light > 150:
                index = 12
            elif is_gold:
                index = 5
            elif is_skin and light > 175:
                index = 6
            elif is_skin:
                index = 5
            elif is_cream and light > 170:
                index = 14
            elif is_cream:
                index = 6
            elif is_clothing and light > 150:
                index = 10
            elif is_clothing and light > 100:
                index = 9
            elif is_clothing and light > 60:
                index = 8
            elif is_clothing:
                index = 7
            elif light < 70:
                index = 4
            elif light < 130:
                index = 13
            else:
                index = 14

            out.putpixel((x, y), index)

    return out


def stack_frames(frames, palette):
    width, height = frames[0].size
    sheet = Image.new("P", (width, height * len(frames)), 0)
    sheet.putpalette(list(palette[:48]) + [0] * (768 - 48))
    for index, frame in enumerate(frames):
        sheet.paste(frame, (0, index * height))
    return sheet


def main():
    source = Image.open(SOURCE).convert("RGBA")
    palette = Image.open(PALETTE_SOURCE).getpalette()
    poses = {
        (column, row): to_fe8_palette(fit_pose(extract_pose(source, column, row)), palette)
        for column in range(4)
        for row in range(3)
    }

    wait_box = ((FRAME_SIZE - TILE_SIZE) // 2, 16, (FRAME_SIZE + TILE_SIZE) // 2, 32)
    wait = stack_frames(
        [poses[(0, 0)].crop(wait_box), poses[(0, 1)].crop(wait_box), poses[(0, 2)].crop(wait_box)],
        palette,
    )

    cycle = (0, 1, 0, 2)
    move_frames = (
        [poses[(1, row)] for row in cycle]
        + [poses[(0, row)] for row in cycle]
        + [poses[(3, row)] for row in cycle]
        + [poses[(0, 0)], poses[(0, 1)], poses[(0, 2)]]
    )
    move = stack_frames(move_frames, palette)

    wait.save(WAIT_OUT, bits=4, optimize=False)
    move.save(MOVE_OUT, bits=4, optimize=False)

    preview = Image.new("RGBA", (4 * 96, 3 * 96), (236, 236, 229, 255))
    for row in range(3):
        for column in range(4):
            scaled = poses[(column, row)].convert("RGBA").resize((96, 96), Image.Resampling.NEAREST)
            preview.alpha_composite(scaled, (column * 96, row * 96))
    preview.save(PREVIEW_OUT)

    print(f"wrote {WAIT_OUT.relative_to(ROOT)} ({wait.width}x{wait.height})")
    print(f"wrote {MOVE_OUT.relative_to(ROOT)} ({move.width}x{move.height})")
    print(f"wrote {PREVIEW_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
