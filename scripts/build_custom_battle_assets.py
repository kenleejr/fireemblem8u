#!/usr/bin/env python3
"""Build Nick, Cody, and Kreb's character-specific battle assets.

The battle sheets are indexed 4bpp images.  This script deliberately edits
palette indices instead of re-quantizing the art, preserving the exact tile
layout expected by the original Mercenary and Myrmidon animation scripts.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
import re
import struct

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
BANIM = ROOT / "graphics" / "banim"
PALETTES = BANIM / "character_palette"
PREVIEW = ROOT / "preview" / "custom_battle_assets.png"
MERCENARY_MOTION = ROOT / "banim" / "banim_merm_sw1_motion.s"
NICK_MOTION = ROOT / "banim" / "banim_nick_merm_sw1_motion.s"
NICK_CAPE_TILE = 0xDD

# Screen-space cape clasp positions for the complete normal attack. FE8's
# right-side OAM faces left, so the cape tile extends to the right from these
# shoulder points. The left-side OAM is generated as its exact mirror.
NICK_CAPE_CLASPS_R = {
    0: (84, 86),
    1: (86, 87),
    2: (85, 91),
    3: (86, 50),
    4: (83, 45),
    5: (82, 40),
    6: (76, 37),
    13: (61, 45),
    14: (61, 49),
    15: (58, 50),
    16: (59, 46),
    17: (58, 50),
    18: (45, 75),
    19: (47, 88),
    20: (47, 87),
    21: (46, 86),
    22: (45, 79),
    23: (54, 50),
    24: (56, 48),
    29: (77, 67),
    30: (79, 73),
    31: (81, 78),
}

OBJECT_SIZES = (
    ((8, 8), (16, 16), (32, 32), (64, 64)),
    ((16, 8), (32, 8), (32, 16), (64, 32)),
    ((8, 16), (8, 32), (16, 32), (32, 64)),
)


def gba_color(red: int, green: int, blue: int) -> bytes:
    """Encode an RGB color as a little-endian GBA BGR555 value."""
    value = (red // 8) | ((green // 8) << 5) | ((blue // 8) << 10)
    return struct.pack("<H", value)


def decode_palette(data: bytes) -> list[tuple[int, int, int]]:
    colors = []
    for (value,) in struct.iter_unpack("<H", data[:32]):
        colors.append(
            (
                (value & 0x1F) * 8,
                ((value >> 5) & 0x1F) * 8,
                ((value >> 10) & 0x1F) * 8,
            )
        )
    return colors


def make_character_palette(
    source_name: str,
    output_name: str,
    replacements: dict[int, tuple[int, int, int]],
) -> list[tuple[int, int, int]]:
    """Copy a five-bank FE8 palette and recolor semantic indices in each bank."""
    source = PALETTES / source_name
    output = PALETTES / output_name
    data = bytearray(source.read_bytes())

    if len(data) != 5 * 16 * 2:
        raise ValueError(f"{source} is {len(data)} bytes; expected 160")

    for bank in range(5):
        for index, rgb in replacements.items():
            offset = (bank * 16 + index) * 2
            data[offset : offset + 2] = gba_color(*rgb)

    output.write_bytes(data)
    return decode_palette(data)


def components(
    pixels, width: int, height: int, indices: set[int]
) -> list[set[tuple[int, int]]]:
    unseen = {
        (x, y)
        for y in range(height)
        for x in range(width)
        if pixels[x, y] in indices
    }
    result = []

    while unseen:
        start = unseen.pop()
        component = {start}
        queue = deque([start])

        while queue:
            x, y = queue.popleft()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    point = (x + dx, y + dy)
                    if point in unseen:
                        unseen.remove(point)
                        component.add(point)
                        queue.append(point)

        result.append(component)

    return result


def bbox(points: set[tuple[int, int]]) -> tuple[int, int, int, int]:
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return min(xs), min(ys), max(xs), max(ys)


def nearby(
    first: set[tuple[int, int]], second: set[tuple[int, int]], distance: int = 1
) -> bool:
    expanded = {
        (x + dx, y + dy)
        for x, y in first
        for dx in range(-distance, distance + 1)
        for dy in range(-distance, distance + 1)
    }
    return not expanded.isdisjoint(second)


def find_faces(
    image: Image.Image,
    hair_indices: set[int],
    skin_indices: set[int],
) -> list[set[tuple[int, int]]]:
    """Find small skin clusters touching a small hair cluster.

    Battle sheets are tile montages, so a character's head appears in several
    disconnected locations.  Pairing compact hair and skin components finds
    those heads without depending on absolute sheet coordinates.
    """
    pixels = image.load()
    width, height = image.size
    hair = components(pixels, width, height, hair_indices)
    skin = components(pixels, width, height, skin_indices)
    faces = []

    for skin_component in skin:
        left, top, right, bottom = bbox(skin_component)
        if not (3 <= len(skin_component) <= 45):
            continue
        if right - left > 10 or bottom - top > 10:
            continue

        for hair_component in hair:
            hleft, htop, hright, hbottom = bbox(hair_component)
            if not (3 <= len(hair_component) <= 50):
                continue
            if hright - hleft > 12 or hbottom - htop > 12:
                continue
            if htop > bottom or not nearby(skin_component, hair_component, 1):
                continue

            faces.append(skin_component)
            break

    return faces


def add_mustache(
    image: Image.Image,
    hair_indices: set[int],
    skin_indices: set[int],
    mid_hair_index: int,
    dark_hair_index: int,
) -> int:
    pixels = image.load()
    changed = 0

    for face in find_faces(image, hair_indices, skin_indices):
        left, top, right, bottom = bbox(face)
        height = bottom - top + 1
        target_y = min(bottom - 1, top + max(1, (height * 2) // 3))
        rows = [
            (y, sorted(x for x, point_y in face if point_y == y))
            for y in (target_y, min(bottom, target_y + 1))
        ]
        moustache_y, row = max(rows, key=lambda entry: len(entry[1]))
        if not row:
            continue

        # All source battle sheets face right. Preserve the nose at the end of
        # the row, but use a three-pixel dark band plus a brown lower center.
        # Two pixels vanished at native GBA scale; this cluster stays readable
        # without turning the whole lower face into a beard.
        moustache = row[-4:-1] if len(row) >= 4 else row[-3:]
        for x in moustache:
            if pixels[x, moustache_y] in skin_indices:
                pixels[x, moustache_y] = dark_hair_index
                changed += 1

        lower_y = min(bottom, moustache_y + 1)
        lower_row = sorted(
            x
            for x, point_y in face
            if point_y == lower_y and x in moustache[1:]
        )
        if lower_row:
            x = lower_row[len(lower_row) // 2]
            if pixels[x, lower_y] in skin_indices:
                pixels[x, lower_y] = mid_hair_index
                changed += 1

    return changed


def add_beard(
    image: Image.Image,
    hair_indices: set[int],
    skin_indices: set[int],
    mid_hair_index: int,
    dark_hair_index: int,
) -> int:
    pixels = image.load()
    changed = 0

    for face in find_faces(image, hair_indices, skin_indices):
        left, top, right, bottom = bbox(face)
        height = bottom - top + 1
        beard_start = top + max(1, (height * 2) // 3)

        candidates = sorted(
            (
                (x, y)
                for x, y in face
                if y >= beard_start and x < right
            ),
            key=lambda point: (point[1], point[0]),
        )

        for x, y in candidates:
            # A darker bottom edge reads as a beard at native GBA scale.
            new_index = dark_hair_index if y >= bottom - 1 else mid_hair_index
            if pixels[x, y] in skin_indices:
                pixels[x, y] = new_index
                changed += 1

    return changed


def parse_number(value: str) -> int:
    return int(value.strip(), 0)


def parse_mercenary_motion():
    """Read FE8's right-facing Mercenary OAM and sheet/frame sequence."""
    source = MERCENARY_MOTION.read_text()
    right_oam = source.split(".section .data.oam_r", 1)[1].split(
        ".section .data.modes", 1
    )[0]
    frame_blocks = re.split(
        r"banim_(?:nick_)?merm_sw1_oam_frame_(\d+)_r:", right_oam
    )[1:]
    oam_frames = {}

    for index in range(0, len(frame_blocks), 2):
        frame_number = int(frame_blocks[index])
        body = frame_blocks[index + 1]
        pieces = []
        for match in re.finditer(
            r"banim_frame_oam\s+([^,]+),\s*([^,]+),\s*([^,]+),"
            r"\s*([^,]+),\s*([^,\s]+)",
            body,
        ):
            pieces.append(tuple(parse_number(value) for value in match.groups()))
        oam_frames[frame_number] = {
            "pieces": pieces,
            "affine": "banim_frame_affine" in body,
        }

    sequence = []
    for match in re.finditer(
        r"banim_code_frame\s+[^,]+,\s*banim_(?:nick_)?merm_sw1_sheet_(\d+),"
        r"\s*[^,]+,\s*banim_(?:nick_)?merm_sw1_oam_frame_(\d+)_r",
        source,
    ):
        sequence.append((int(match.group(1)), int(match.group(2))))

    return oam_frames, sequence


def object_size(attr0: int, attr1: int) -> tuple[int, int]:
    shape = (attr0 >> 14) & 3
    size = (attr1 >> 14) & 3
    if shape >= len(OBJECT_SIZES):
        return 8, 8
    return OBJECT_SIZES[shape][size]


def piece_source_point(
    piece: tuple[int, int, int, int, int],
    local_x: int,
    local_y: int,
) -> tuple[int, int]:
    attr0, attr1, attr2, _, _ = piece
    width, height = object_size(attr0, attr1)
    if not (attr0 & 0x100):
        if attr1 & 0x1000:
            local_x = width - 1 - local_x
        if attr1 & 0x2000:
            local_y = height - 1 - local_y
    tile = (attr2 & 0x3FF) + local_x // 8 + (local_y // 8) * 32
    return (tile % 32) * 8 + local_x % 8, (tile // 32) * 8 + local_y % 8


def add_nick_affine_capes(paths: list[Path]) -> int:
    """Embed capes only in the two 32x32 objects FE8 rotates as a unit."""
    oam_frames, sequence = parse_mercenary_motion()
    groups = [
        {
            "sheet": 0,
            "base_frame": 7,
            "allowed_frames": set(range(7, 13)),
            "polygon": [
                (16, 9),
                (12, 8),
                (8, 9),
                (5, 12),
                (3, 16),
                (4, 20),
                (7, 23),
                (12, 23),
                (15, 19),
                (14, 14),
            ],
            "highlight": [(14, 10), (11, 12), (8, 16), (7, 20)],
            "fold": [(12, 9), (10, 14), (10, 22)],
        },
        {
            "sheet": 1,
            "base_frame": 25,
            "allowed_frames": set(range(25, 29)),
            "polygon": [
                (18, 10),
                (15, 7),
                (11, 3),
                (5, 1),
                (3, 5),
                (6, 10),
                (12, 14),
                (17, 13),
            ],
            "highlight": [(16, 9), (12, 6), (7, 4)],
            "fold": [(14, 8), (10, 9), (7, 8)],
        },
    ]
    total_changed = 0

    for group in groups:
        sheet_number = group["sheet"]
        base = Image.open(BANIM / f"banim_merm_sw1_sheet_{sheet_number}.png")
        output = Image.open(paths[sheet_number])
        base_pixels = base.load()
        output_pixels = output.load()
        flip_piece = oam_frames[group["base_frame"]]["pieces"][0]
        width, height = object_size(flip_piece[0], flip_piece[1])
        if (width, height) != (32, 32):
            raise ValueError("Mercenary affine object is no longer 32x32")

        mask = Image.new("P", (width, height), 0)
        draw = ImageDraw.Draw(mask)
        polygon = group["polygon"]
        draw.polygon(polygon, fill=9)
        draw.line(polygon + [polygon[0]], fill=14, width=1)
        draw.line(group["highlight"], fill=3, width=1)
        draw.line(group["fold"], fill=14, width=1)

        occurrences: dict[tuple[int, int], set[int]] = {}
        for current_sheet, frame_number in dict.fromkeys(sequence):
            if current_sheet != sheet_number:
                continue
            frame = oam_frames.get(frame_number)
            if frame is None:
                continue
            for piece in frame["pieces"]:
                piece_width, piece_height = object_size(piece[0], piece[1])
                for local_y in range(piece_height):
                    for local_x in range(piece_width):
                        source_point = piece_source_point(piece, local_x, local_y)
                        occurrences.setdefault(source_point, set()).add(frame_number)

        rejected = []
        mask_pixels = mask.load()
        for local_y in range(height):
            for local_x in range(width):
                cape_index = mask_pixels[local_x, local_y]
                if not cape_index:
                    continue
                source_x, source_y = piece_source_point(
                    flip_piece, local_x, local_y
                )
                if base_pixels[source_x, source_y] != 0:
                    continue
                outside_uses = (
                    occurrences.get((source_x, source_y), set())
                    - group["allowed_frames"]
                )
                if outside_uses:
                    rejected.append((source_x, source_y, sorted(outside_uses)))
                    continue
                output_pixels[source_x, source_y] = cape_index
                total_changed += 1

        if rejected:
            raise ValueError(
                "affine-cape pixels are reused outside their flip: "
                f"{rejected[:5]}"
            )
        output.save(paths[sheet_number], optimize=False, bits=4)

    return total_changed


def add_nick_overlay_cape_tiles(paths: list[Path]) -> int:
    """Store one independent 16x16 cape OBJ in unused tiles on each sheet."""
    changed = 0
    tile_piece = (0, 0x4000, NICK_CAPE_TILE, 0, 0)
    mask = Image.new("P", (16, 16), 0)
    draw = ImageDraw.Draw(mask)
    polygon = [
        (1, 3),
        (5, 2),
        (10, 3),
        (14, 7),
        (13, 12),
        (10, 15),
        (5, 14),
        (2, 9),
    ]
    draw.polygon(polygon, fill=9)
    draw.line(polygon + [polygon[0]], fill=14, width=1)
    draw.line([(3, 4), (7, 5), (11, 8), (11, 12)], fill=3, width=1)
    draw.line([(5, 3), (7, 8), (7, 13)], fill=14, width=1)

    for sheet_number, path in enumerate(paths):
        base = Image.open(BANIM / f"banim_merm_sw1_sheet_{sheet_number}.png")
        output = Image.open(path)
        base_pixels = base.load()
        output_pixels = output.load()
        for local_y in range(16):
            for local_x in range(16):
                source_x, source_y = piece_source_point(
                    tile_piece, local_x, local_y
                )
                if base_pixels[source_x, source_y] != 0:
                    raise ValueError(
                        f"cape tile {NICK_CAPE_TILE:#x} is occupied on sheet "
                        f"{sheet_number} at {(source_x, source_y)}"
                    )
                cape_index = mask.getpixel((local_x, local_y))
                if cape_index:
                    output_pixels[source_x, source_y] = cape_index
                    changed += 1
        output.save(path, optimize=False, bits=4)

    return changed


def generate_nick_motion(
    frame_numbers: set[int] | None = None,
    output_path: Path | None = None,
) -> int:
    """Mirror the Mercenary motion and add Nick's behind-the-body cape OBJ."""
    source = MERCENARY_MOTION.read_text()
    inserted = 0

    selected_clasps = (
        NICK_CAPE_CLASPS_R
        if frame_numbers is None
        else {
            frame: clasp
            for frame, clasp in NICK_CAPE_CLASPS_R.items()
            if frame in frame_numbers
        }
    )
    for frame_number, (clasp_x, clasp_y) in selected_clasps.items():
        right_x = clasp_x - 80 - 1
        right_y = clasp_y - 96 - 3
        left_x = -right_x - 16
        overlays = {
            "r": (
                f"\tbanim_frame_oam 0x0, 0x4000, {NICK_CAPE_TILE:#X}, "
                f"{right_x}, {right_y}\n"
            ),
            "l": (
                f"\tbanim_frame_oam 0x0, 0x5000, {NICK_CAPE_TILE:#X}, "
                f"{left_x}, {right_y}\n"
            ),
        }
        for direction, overlay in overlays.items():
            pattern = re.compile(
                rf"(banim_merm_sw1_oam_frame_{frame_number}_{direction}:"
                rf".*?)(\tbanim_frame_end)",
                re.DOTALL,
            )
            source, count = pattern.subn(
                lambda match: match.group(1) + overlay + match.group(2),
                source,
                count=1,
            )
            if count != 1:
                raise ValueError(
                    f"could not add Nick cape OAM to frame "
                    f"{frame_number}_{direction}"
                )
            inserted += 1

    source = source.replace("banim_merm_sw1", "banim_nick_merm_sw1")
    externs = (
        "\t.extern banim_nick_merm_sw1_sheet_0\n"
        "\t.extern banim_nick_merm_sw1_sheet_1\n"
        "\t.extern banim_nick_merm_sw1_sheet_2\n"
    )
    source = source.replace(
        '\t.include "../include/banim_sheet.inc"\n',
        '\t.include "../include/banim_sheet.inc"\n' + externs,
        1,
    )
    (output_path or NICK_MOTION).write_text(source.rstrip() + "\n")
    return inserted


def copy_with_facial_hair(
    source_prefix: str,
    output_prefix: str,
    sheet_count: int,
    kind: str,
) -> tuple[list[Path], int]:
    outputs = []
    total_changes = 0

    for sheet in range(sheet_count):
        source = BANIM / f"{source_prefix}_sheet_{sheet}.png"
        output = BANIM / f"{output_prefix}_sheet_{sheet}.png"
        image = Image.open(source)

        if image.mode != "P" or image.size != (256, 64):
            raise ValueError(f"unexpected sheet format: {source}")

        if kind == "mustache":
            total_changes += add_mustache(
                image,
                hair_indices={6, 7, 12},
                skin_indices={2, 10, 11, 13},
                mid_hair_index=7,
                dark_hair_index=12,
            )
        elif kind == "beard":
            total_changes += add_beard(
                image,
                hair_indices={4, 5, 6, 7},
                skin_indices={2, 3},
                mid_hair_index=6,
                dark_hair_index=7,
            )
        else:
            raise ValueError(f"unknown facial-hair kind: {kind}")

        image.save(output, optimize=False, bits=4)
        outputs.append(output)

    return outputs, total_changes


def copy_base_animation_sheets(
    source_prefix: str,
    output_prefix: str,
    sheet_count: int,
) -> list[Path]:
    """Create a character-specific, pixel-identical base-class starting point."""
    outputs = []
    for sheet in range(sheet_count):
        source = BANIM / f"{source_prefix}_sheet_{sheet}.png"
        output = BANIM / f"{output_prefix}_sheet_{sheet}.png"
        image = Image.open(source)
        if image.mode != "P" or image.size != (256, 64):
            raise ValueError(f"unexpected sheet format: {source}")
        image.save(output, optimize=False, bits=4)
        outputs.append(output)
    return outputs


def make_preview(
    sheets: list[tuple[str, list[Path], list[tuple[int, int, int]]]]
) -> None:
    scale = 3
    label_height = 24
    width = 256 * scale
    height = sum(label_height + len(paths) * 64 * scale for _, paths, _ in sheets)
    preview = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(preview)
    cursor_y = 0

    for label, paths, colors in sheets:
        draw.text((6, cursor_y + 4), label, fill="black")
        cursor_y += label_height
        flat_palette = [channel for color in colors for channel in color]
        flat_palette.extend([0] * (768 - len(flat_palette)))

        for path in paths:
            image = Image.open(path).copy()
            image.putpalette(flat_palette)
            rgb = image.convert("RGB").resize(
                (256 * scale, 64 * scale), Image.Resampling.NEAREST
            )
            preview.paste(rgb, (0, cursor_y))
            cursor_y += 64 * scale

    PREVIEW.parent.mkdir(parents=True, exist_ok=True)
    preview.save(PREVIEW)


def main() -> None:
    nick_palette = make_character_palette(
        "banim_pal_xys_3.agbpal",
        "banim_pal_nick.agbpal",
        {
            3: (96, 200, 112),
            6: (200, 136, 72),
            7: (136, 72, 32),
            9: (48, 144, 72),
            12: (72, 32, 16),
            14: (16, 72, 40),
        },
    )
    cody_palette = make_character_palette(
        "banim_pal_fra_3.agbpal",
        "banim_pal_cody.agbpal",
        {
            3: (128, 216, 248),
            5: (48, 120, 216),
            8: (192, 224, 248),
            9: (112, 176, 240),
            10: (48, 112, 208),
            11: (24, 56, 120),
        },
    )
    kreb_palette = make_character_palette(
        "banim_pal_jho_2.agbpal",
        "banim_pal_kreb.agbpal",
        {
            4: (72, 24, 16),
            5: (224, 80, 32),
            6: (176, 32, 24),
            7: (104, 8, 16),
            8: (248, 176, 160),
            9: (224, 104, 96),
            10: (176, 56, 64),
            11: (200, 64, 72),
            12: (152, 32, 48),
            13: (104, 16, 32),
            14: (56, 8, 16),
        },
    )

    nick_sheets = [
        BANIM / f"banim_nick_merm_sw1_sheet_{sheet}.png"
        for sheet in range(3)
    ]
    if not all(path.exists() for path in nick_sheets):
        raise FileNotFoundError(
            "Nick's editable sheets are missing; copy the base Mercenary sheets "
            "before running complete_nick_battle_animation.py"
        )
    kreb_sheets, kreb_changes = copy_with_facial_hair(
        "banim_myrm_sw1", "banim_kreb_myrm_sw1", 4, "beard"
    )
    make_preview(
        [
            (
                "Nick — base Mercenary starting point",
                nick_sheets,
                nick_palette,
            ),
            ("Kreb — red Myrmidon, red hair and beard", kreb_sheets, kreb_palette),
        ]
    )

    print("Nick's hand-edited sheets and motion were preserved")
    print(f"Kreb facial-hair pixels changed: {kreb_changes}")
    print(f"Preview: {PREVIEW.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
