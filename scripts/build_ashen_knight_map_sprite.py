#!/usr/bin/env python3
"""Build FE8 map-sprite sheets for the Ashen Knight from the concept grid.

The source is a 4-column by 3-row green-screen reference:
front, left, right, back; idle, step A, step B.  This script turns those
poses into FE8's three-frame standing sheet and fifteen-frame movement sheet,
using the game's shared 16-color map-sprite palette.
"""

from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "graphics/unit_icon/source/ashen_knight_map_sprite_reference.png"
WAIT_OUT = ROOT / "graphics/unit_icon/wait/unit_icon_wait_Unk77_sheet.png"
MOVE_OUT = ROOT / "graphics/unit_icon/move/unit_icon_move_Unk77_sheet.png"
PREVIEW_OUT = ROOT / "graphics/unit_icon/source/ashen_knight_map_sprite_preview.png"
PALETTE_SOURCE = ROOT / "graphics/unit_icon/wait/unit_icon_wait_General_sheet.png"

FRAME_SIZE = 32
TILE_SIZE = 16


def is_green(pixel):
    r, g, b, *_ = pixel
    return g > 145 and g > r * 1.35 and g > b * 1.35


def extract_pose(source, column, row):
    cell_w = source.width // 4
    cell_h = source.height // 3
    cell = source.crop((column * cell_w, row * cell_h, (column + 1) * cell_w, (row + 1) * cell_h)).convert("RGBA")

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
    # Keep a one-tile logical footprint, but let the armored silhouette rise a
    # few pixels above it like FE8's native tall infantry map sprites.
    max_w, max_h = 16, 20
    scale = min(max_w / pose.width, max_h / pose.height)
    size = (max(1, round(pose.width * scale)), max(1, round(pose.height * scale)))
    pose = pose.resize(size, Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (FRAME_SIZE, FRAME_SIZE), (0, 0, 0, 0))
    x = (FRAME_SIZE - pose.width) // 2
    y = FRAME_SIZE - pose.height - 1
    canvas.alpha_composite(pose, (x, y))
    return canvas


def to_fe8_palette(image, palette):
    out = Image.new("P", image.size, 0)
    full_palette = list(palette[:48]) + [0] * (768 - 48)
    out.putpalette(full_palette)

    src = image.convert("RGBA")
    for y in range(src.height):
        for x in range(src.width):
            r, g, b, a = src.getpixel((x, y))
            if a < 96:
                out.putpixel((x, y), 0)
                continue

            # Expand the reference's narrow near-black range into FE8's
            # faction-independent neutral ramp, with a restrained bronze/ivory
            # accent ramp for the scorched seams. This preserves the all-target
            # grayscale read while giving the tiny armor enough local contrast.
            light = (r + g + b) / 3
            warm = r > 42 and r > g * 1.18 and r > b * 1.12
            if warm and light > 112:
                best = 6   # hot ivory edge
            elif warm and light > 48:
                best = 5   # muted bronze ember
            elif light < 22:
                best = 15  # outline and deepest plate shadow
            elif light < 45:
                best = 4
            elif light < 78:
                best = 13
            elif light < 125:
                best = 3
            else:
                best = 14
            out.putpixel((x, y), best)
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

    # Columns: front, left, right, back. Rows: idle, step A, step B.
    poses = {
        (column, row): to_fe8_palette(fit_pose(extract_pose(source, column, row)), palette)
        for column in range(4)
        for row in range(3)
    }

    wait_box = ((FRAME_SIZE - TILE_SIZE) // 2, 0, (FRAME_SIZE + TILE_SIZE) // 2, FRAME_SIZE)
    wait = stack_frames(
        [poses[(0, 0)].crop(wait_box), poses[(0, 1)].crop(wait_box), poses[(0, 2)].crop(wait_box)],
        palette,
    )

    # The Unk77 motion definition expects 15 unique 32x32 tiles:
    # four side-facing frames (mirrored by OAM for the opposite direction),
    # four front, four back, and three idle/bob frames.
    cycle = (0, 1, 0, 2)
    move_frames = (
        [poses[(1, row)] for row in cycle]
        + [poses[(0, row)] for row in cycle]
        + [poses[(3, row)] for row in cycle]
        + [poses[(0, 0)], poses[(0, 1)], poses[(0, 2)]]
    )
    move = stack_frames(move_frames, palette)

    WAIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    MOVE_OUT.parent.mkdir(parents=True, exist_ok=True)
    PREVIEW_OUT.parent.mkdir(parents=True, exist_ok=True)
    wait.save(WAIT_OUT, bits=4, optimize=False)
    move.save(MOVE_OUT, bits=4, optimize=False)

    preview = Image.new("RGBA", (4 * 128, 3 * 128), (236, 236, 229, 255))
    for row in range(3):
        for column in range(4):
            scaled = poses[(column, row)].convert("RGBA").resize((128, 128), Image.Resampling.NEAREST)
            preview.alpha_composite(scaled, (column * 128, row * 128))
    preview.save(PREVIEW_OUT)

    print(f"wrote {WAIT_OUT.relative_to(ROOT)} ({wait.width}x{wait.height})")
    print(f"wrote {MOVE_OUT.relative_to(ROOT)} ({move.width}x{move.height})")
    print(f"wrote {PREVIEW_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
