#!/usr/bin/env python3
"""Build Aang's child-sized standing and movement map sprites."""

from pathlib import Path

import build_toph_map_sprite as base
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
base.SOURCE = ROOT / "graphics/unit_icon/source/aang_map_sprite_reference.png"
base.WAIT_OUT = ROOT / "graphics/unit_icon/wait/unit_icon_wait_Tent_sheet.png"
base.MOVE_OUT = ROOT / "graphics/unit_icon/move/unit_icon_move_Tent_sheet.png"
base.PREVIEW_OUT = ROOT / "graphics/unit_icon/source/aang_map_sprite_preview.png"


def to_aang_fe8_palette(image, palette):
    """Route Aang's robe through FE8's faction-color ramp."""
    out = Image.new("P", image.size, 0)
    out.putpalette(list(palette[:48]) + [0] * (768 - 48))

    for y in range(image.height):
        for x in range(image.width):
            red, green, blue, alpha = image.getpixel((x, y))
            if alpha < 96:
                continue

            light = (red + green + blue) / 3
            is_air_or_arrow = blue > red * 1.12 and green > red * 1.03
            is_skin = (
                red > 155
                and green > 95
                and blue > 65
                and red > blue * 1.12
            )
            is_garment = red > 105 and green > 45 and blue < 135

            if light < 35:
                index = 15
            elif is_air_or_arrow and light > 210:
                index = 14
            elif is_air_or_arrow and light > 155:
                index = 3
            elif is_air_or_arrow:
                index = 2
            elif is_skin and light > 175:
                index = 6
            elif is_skin:
                index = 5
            elif is_garment and light > 175:
                index = 10
            elif is_garment and light > 125:
                index = 9
            elif is_garment and light > 80:
                index = 8
            elif is_garment:
                index = 7
            elif light < 80:
                index = 4
            elif light < 145:
                index = 13
            else:
                index = 6

            out.putpixel((x, y), index)

    return out


def expand_wait_sheet_for_tent_slot() -> None:
    """Keep slot 0x68's native three-frame, 16x32 wait-sheet layout."""
    compact = Image.open(base.WAIT_OUT)
    palette = compact.getpalette()
    expanded = Image.new("P", (16, 96), 0)
    expanded.putpalette(list(palette[:48]) + [0] * (768 - 48))

    # Aang remains a one-tile child sprite, anchored to the bottom half of
    # each double-height frame expected by the former Tent sprite channel.
    for frame in range(3):
        top = frame * 16
        pose = compact.crop((0, top, 16, top + 16))
        expanded.paste(pose, (0, frame * 32 + 16))

    expanded.save(base.WAIT_OUT, bits=4, optimize=False)


def main() -> None:
    base.to_fe8_palette = to_aang_fe8_palette
    base.main()
    expand_wait_sheet_for_tent_slot()
    print(f"expanded {base.WAIT_OUT.relative_to(ROOT)} to 16x96 for slot 0x68")


if __name__ == "__main__":
    main()
