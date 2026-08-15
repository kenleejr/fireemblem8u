#!/usr/bin/env python3
"""Build Ashen Knight's key-pose battle animation for FE8.

The editable source is eleven 96x64 indexed PNG files plus a JSON timing
manifest.  The script packs two poses per 256x64 FE8 sheet and generates the
motion/OAM assembly, including mirrored approach and return offsets. Use
--refresh-keyposes only to recreate the editable poses from the checked-in
ImageGen references; normal builds preserve edits.
"""

from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "graphics" / "banim" / "source" / "ashen_knight"
POSE_DIR = SOURCE / "poses"
MANIFEST = SOURCE / "animation.json"
REFERENCE = SOURCE / "generated_keyposes_chroma.png"
FOLLOW_REFERENCE = SOURCE / "generated_follow_through_chroma.png"
TRANSITION_REFERENCE = SOURCE / "generated_transitions_chroma.png"
DOWNSWING_REFERENCE = SOURCE / "generated_downswing_chroma.png"
BASE_REFERENCE_A = SOURCE / "generated_base_poses_a_chroma.png"
BASE_REFERENCE_B = SOURCE / "generated_base_poses_b_chroma.png"
BANIM = ROOT / "graphics" / "banim"
PALETTE = BANIM / "character_palette" / "banim_pal_ashen.agbpal"
MOTION = ROOT / "banim" / "banim_ashen_sw1_motion.s"
PREVIEW = ROOT / "preview" / "ashen_knight_keyposes.png"
WHITE_QA_PREVIEW = ROOT / "preview" / "ashen_knight_white_qa.png"
GIF = ROOT / "preview" / "ashen_knight_attack.gif"

POSE_SIZE = (96, 64)
POSES_PER_SHEET = 2
POSE_NAMES = (
    "idle",
    "ready",
    "step",
    "windup",
    "overhead",
    "downswing",
    "impact",
    "rise",
    "follow_through",
    "settle",
    "recover",
)
BASE_POSE_NAMES = (
    "idle",
    "ready",
    "windup",
    "overhead",
    "impact",
    "follow_through",
    "recover",
)
SHEET_COUNT = (len(POSE_NAMES) + POSES_PER_SHEET - 1) // POSES_PER_SHEET

# The source illustrations were generated on several different reference
# sheets. A whole-silhouette fit made sword-heavy poses shrink the knight's
# body to make room for the weapon. These corrections preserve the body's
# apparent scale and deliberately allow the extreme blade tip to crop instead.
POSE_SCALE_CORRECTIONS = {
    "overhead": 1.38,
    "downswing": 1.16,
    "follow_through": 1.12,
}


def is_green_key(pixel: tuple[int, int, int, int]) -> bool:
    red, green, blue, _ = pixel
    return green > 135 and green > red * 1.45 and green > blue * 1.45


def extract_subject(image: Image.Image) -> Image.Image:
    image = image.convert("RGBA")
    pixels = image.load()

    for y in range(image.height):
        for x in range(image.width):
            if is_green_key(pixels[x, y]):
                pixels[x, y] = (0, 0, 0, 0)
            elif pixels[x, y][3]:
                red, green, blue, _ = pixels[x, y]
                pixels[x, y] = (red, green, blue, 255)

    bounds = image.getbbox()
    if bounds is None:
        raise ValueError("no foreground found in Ashen Knight reference")
    return image.crop(bounds)


def fit_pose(subject: Image.Image) -> Image.Image:
    max_width, max_height = 92, 60
    scale = min(max_width / subject.width, max_height / subject.height)
    size = (
        max(1, round(subject.width * scale)),
        max(1, round(subject.height * scale)),
    )
    subject = subject.resize(size, Image.Resampling.NEAREST)
    canvas = Image.new("RGBA", POSE_SIZE, (0, 0, 0, 0))
    x = (POSE_SIZE[0] - size[0]) // 2
    y = 61 - size[1]
    canvas.alpha_composite(subject, (x, y))
    return canvas


def scale_pose_from_baseline(image: Image.Image, scale: float) -> Image.Image:
    """Scale a fitted pose around FE8's shared center and foot baseline."""
    if scale == 1:
        return image
    size = (round(image.width * scale), round(image.height * scale))
    enlarged = image.resize(size, Image.Resampling.NEAREST)
    canvas = Image.new("RGBA", POSE_SIZE, (0, 0, 0, 0))
    x = (POSE_SIZE[0] - size[0]) // 2
    y = 61 - round(61 * scale)
    canvas.alpha_composite(enlarged, (x, y))
    return canvas


def source_poses() -> list[Image.Image]:
    reference = Image.open(REFERENCE).convert("RGBA")
    foreground: set[tuple[int, int]] = set()
    for y in range(reference.height):
        for x in range(reference.width):
            if not is_green_key(reference.getpixel((x, y))):
                foreground.add((x, y))

    components: list[set[tuple[int, int]]] = []
    while foreground:
        start = foreground.pop()
        component = {start}
        pending = [start]
        while pending:
            x, y = pending.pop()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    point = (x + dx, y + dy)
                    if point in foreground:
                        foreground.remove(point)
                        component.add(point)
                        pending.append(point)
        components.append(component)

    main_components = sorted(components, key=len, reverse=True)[:6]
    main_components.sort(key=lambda component: min(x for x, _y in component))
    result = []

    for main in main_components:
        left = min(x for x, _y in main)
        top = min(y for _x, y in main)
        right = max(x for x, _y in main) + 1
        bottom = max(y for _x, y in main) + 1
        included = set(main)

        # Retain detached ember flecks that live inside a pose's silhouette
        # bounds, without allowing a neighboring pose to leak into the crop.
        for component in components:
            if component is main or len(component) > 500:
                continue
            center_x = sum(x for x, _y in component) // len(component)
            center_y = sum(y for _x, y in component) // len(component)
            if left <= center_x < right and top <= center_y < bottom:
                included.update(component)

        subject = Image.new("RGBA", (right - left, bottom - top), (0, 0, 0, 0))
        source_pixels = reference.load()
        subject_pixels = subject.load()
        for x, y in included:
            red, green, blue, _alpha = source_pixels[x, y]
            subject_pixels[x - left, y - top] = (red, green, blue, 255)
        result.append(fit_pose(subject))

    follow = fit_pose(extract_subject(Image.open(FOLLOW_REFERENCE)))
    # ImageGen's six-pose sheet ends with recovery. Insert the separately
    # authored follow-through immediately before it.
    result.insert(5, follow)
    return result


def separated_subjects(path: Path, count: int) -> list[Image.Image]:
    """Extract left-to-right chroma-key subjects from an ImageGen sheet."""
    reference = Image.open(path).convert("RGBA")
    foreground: set[tuple[int, int]] = set()
    for y in range(reference.height):
        for x in range(reference.width):
            if not is_green_key(reference.getpixel((x, y))):
                foreground.add((x, y))

    components: list[set[tuple[int, int]]] = []
    while foreground:
        start = foreground.pop()
        component = {start}
        pending = [start]
        while pending:
            x, y = pending.pop()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    point = (x + dx, y + dy)
                    if point in foreground:
                        foreground.remove(point)
                        component.add(point)
                        pending.append(point)
        components.append(component)

    main_components = sorted(components, key=len, reverse=True)[:count]
    if len(main_components) != count:
        raise ValueError(f"expected {count} subjects in {path}")
    main_components.sort(key=lambda component: min(x for x, _y in component))
    subjects: list[Image.Image] = []

    for main in main_components:
        left = min(x for x, _y in main)
        top = min(y for _x, y in main)
        right = max(x for x, _y in main) + 1
        bottom = max(y for _x, y in main) + 1
        included = set(main)
        for component in components:
            if component is main or len(component) > 500:
                continue
            center_x = sum(x for x, _y in component) // len(component)
            center_y = sum(y for _x, y in component) // len(component)
            if left <= center_x < right and top <= center_y < bottom:
                included.update(component)

        subject = Image.new("RGBA", (right - left, bottom - top), (0, 0, 0, 0))
        source_pixels = reference.load()
        subject_pixels = subject.load()
        for x, y in included:
            red, green, blue, _alpha = source_pixels[x, y]
            subject_pixels[x - left, y - top] = (red, green, blue, 255)
        subjects.append(fit_pose(subject))

    return subjects


def repair_indexed_pose(image: Image.Image) -> Image.Image:
    """Close tiny accidental alpha holes without erasing intentional gaps."""
    repaired = image.copy()
    pixels = repaired.load()
    width, height = repaired.size
    transparent = {
        (x, y)
        for y in range(height)
        for x in range(width)
        if pixels[x, y] == 0
    }
    visited: set[tuple[int, int]] = set()

    def neighbor_points(x: int, y: int):
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                point = (x + dx, y + dy)
                if 0 <= point[0] < width and 0 <= point[1] < height:
                    yield point

    def cardinal_points(x: int, y: int):
        for point in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= point[0] < width and 0 <= point[1] < height:
                yield point

    for start in transparent:
        if start in visited:
            continue
        region = {start}
        pending = [start]
        visited.add(start)
        touches_edge = False
        while pending:
            x, y = pending.pop()
            touches_edge |= x in (0, width - 1) or y in (0, height - 1)
            # Four-way connectivity treats diagonal pinholes as enclosed. At
            # native size those diagonal openings read as accidental white
            # leaks, not useful negative space.
            for point in cardinal_points(x, y):
                if point in transparent and point not in visited:
                    visited.add(point)
                    region.add(point)
                    pending.append(point)

        if touches_edge or len(region) > 48:
            continue
        neighboring_colors = [
            pixels[nx, ny]
            for x, y in region
            for nx, ny in neighbor_points(x, y)
            if pixels[nx, ny] != 0
        ]
        if not neighboring_colors:
            continue
        color = max(set(neighboring_colors), key=neighboring_colors.count)
        for x, y in region:
            pixels[x, y] = color

    # Two conservative closing passes repair one-pixel cracks that stay
    # connected to the exterior only through a diagonal or narrow channel.
    # Requiring both a sandwich and nearby support avoids filling the larger
    # deliberate negative spaces between limbs, sword, and cape.
    for _pass in range(3):
        original = repaired.copy()
        original_pixels = original.load()
        for y in range(1, height - 1):
            for x in range(1, width - 1):
                if original_pixels[x, y] != 0:
                    continue
                colors = [
                    original_pixels[nx, ny]
                    for nx, ny in neighbor_points(x, y)
                    if original_pixels[nx, ny] != 0
                ]
                horizontal = original_pixels[x - 1, y] and original_pixels[x + 1, y]
                vertical = original_pixels[x, y - 1] and original_pixels[x, y + 1]
                if len(colors) >= 4 or ((horizontal or vertical) and len(colors) >= 3):
                    pixels[x, y] = max(set(colors), key=colors.count)

    # Seal short transparent runs caught between opaque pixels. This catches
    # two- and three-pixel downsampling cracks that remain connected to the
    # exterior while preserving the broad spaces between limbs and weapons.
    for _pass in range(2):
        original = repaired.copy()
        original_pixels = original.load()
        candidates: set[tuple[int, int]] = set()
        for y in range(1, height - 1):
            x = 1
            while x < width - 1:
                if original_pixels[x, y] != 0:
                    x += 1
                    continue
                start = x
                while x < width - 1 and original_pixels[x, y] == 0:
                    x += 1
                if (
                    x - start <= 3
                    and original_pixels[start - 1, y] != 0
                    and original_pixels[x, y] != 0
                ):
                    candidates.update((run_x, y) for run_x in range(start, x))
        for x in range(1, width - 1):
            y = 1
            while y < height - 1:
                if original_pixels[x, y] != 0:
                    y += 1
                    continue
                start = y
                while y < height - 1 and original_pixels[x, y] == 0:
                    y += 1
                if (
                    y - start <= 3
                    and original_pixels[x, start - 1] != 0
                    and original_pixels[x, y] != 0
                ):
                    candidates.update((x, run_y) for run_y in range(start, y))

        for x, y in candidates:
            colors = [
                original_pixels[nx, ny]
                for nx, ny in neighbor_points(x, y)
                if original_pixels[nx, ny] != 0
            ]
            if len(colors) >= 2:
                pixels[x, y] = max(set(colors), key=colors.count)
    return repaired


def build_palette(images: list[Image.Image]) -> list[tuple[int, int, int]]:
    if not any(image.getbbox() for image in images):
        raise ValueError("Ashen Knight poses contain no opaque pixels")

    # Authored semantic palette: transparent, seven armor/outline shades,
    # five ash/ember cloth shades, and two leather/warm metal shades.
    # Every value is already aligned to GBA BGR555 precision.
    return [
        (0, 0, 0),
        (8, 8, 16),
        (24, 16, 24),
        (40, 32, 48),
        (64, 56, 72),
        (96, 88, 112),
        (144, 144, 160),
        (208, 208, 216),
        (48, 8, 16),
        (80, 16, 24),
        (120, 24, 32),
        (176, 32, 32),
        (232, 56, 24),
        (248, 120, 32),
        (104, 56, 40),
        (160, 104, 72),
    ]


def palette_image(colors: list[tuple[int, int, int]]) -> Image.Image:
    palette = Image.new("P", (1, 1), 0)
    flat = [channel for color in colors for channel in color]
    palette.putpalette(flat + [0] * (768 - len(flat)))
    return palette


def index_pose(image: Image.Image, palette: Image.Image) -> Image.Image:
    rgb = Image.new("RGB", image.size, (0, 0, 0))
    rgb.paste(image.convert("RGB"), mask=image.getchannel("A"))
    indexed = rgb.quantize(palette=palette, dither=Image.Dither.NONE)
    alpha = image.getchannel("A")
    pixels = indexed.load()
    for y in range(image.height):
        for x in range(image.width):
            if alpha.getpixel((x, y)) == 0:
                pixels[x, y] = 0
    return indexed


def write_agb_palette(colors: list[tuple[int, int, int]]) -> None:
    data = bytearray()
    for _bank in range(5):
        for red, green, blue in colors:
            value = (red >> 3) | ((green >> 3) << 5) | ((blue >> 3) << 10)
            data.extend(struct.pack("<H", value))
    PALETTE.parent.mkdir(parents=True, exist_ok=True)
    PALETTE.write_bytes(data)


def refresh_keyposes() -> None:
    base_a = separated_subjects(BASE_REFERENCE_A, 4)
    base_b = separated_subjects(BASE_REFERENCE_B, 3)
    base = dict(
        zip(
            BASE_POSE_NAMES,
            [*base_a, *base_b],
            strict=True,
        )
    )
    transitions = separated_subjects(TRANSITION_REFERENCE, 4)
    base["step"] = transitions[0]
    base["rise"] = transitions[2]
    base["settle"] = transitions[3]
    base["downswing"] = separated_subjects(DOWNSWING_REFERENCE, 1)[0]
    rgba_poses = [
        scale_pose_from_baseline(base[name], POSE_SCALE_CORRECTIONS.get(name, 1))
        for name in POSE_NAMES
    ]
    colors = build_palette(rgba_poses)
    palette = palette_image(colors)
    POSE_DIR.mkdir(parents=True, exist_ok=True)

    for name, rgba in zip(POSE_NAMES, rgba_poses, strict=True):
        indexed = repair_indexed_pose(index_pose(rgba, palette))
        indexed.save(POSE_DIR / f"{name}.png", optimize=False, bits=4)

    write_agb_palette(colors)


def load_poses() -> tuple[list[Image.Image], list[tuple[int, int, int]]]:
    paths = [POSE_DIR / f"{name}.png" for name in POSE_NAMES]
    missing = [path for path in paths if not path.exists()]
    if missing:
        raise FileNotFoundError(
            "missing Ashen Knight key poses; run with --refresh-keyposes: "
            + ", ".join(str(path) for path in missing)
        )

    poses = [Image.open(path) for path in paths]
    first_palette = poses[0].getpalette()[: 16 * 3]
    for path, pose in zip(paths, poses, strict=True):
        if pose.mode != "P" or pose.size != POSE_SIZE:
            raise ValueError(f"{path} must be a 96x64 indexed PNG")
        if pose.getpalette()[: 16 * 3] != first_palette:
            raise ValueError(f"{path} does not share Ashen Knight's palette")
        if max(pose.get_flattened_data()) > 15:
            raise ValueError(f"{path} uses palette indices above 15")

    colors = [tuple(first_palette[i : i + 3]) for i in range(0, 16 * 3, 3)]
    write_agb_palette(colors)
    return poses, colors


def pack_sheets(poses: list[Image.Image]) -> list[Path]:
    paths = []
    palette = poses[0].getpalette()
    for sheet_index in range(SHEET_COUNT):
        sheet = Image.new("P", (256, 64), 0)
        sheet.putpalette(palette)
        for slot in range(POSES_PER_SHEET):
            pose_index = sheet_index * POSES_PER_SHEET + slot
            if pose_index >= len(poses):
                break
            sheet.paste(poses[pose_index], (slot * 128, 0))
        path = BANIM / f"banim_ashen_sw1_sheet_{sheet_index}.png"
        sheet.save(path, optimize=False, bits=4)
        paths.append(path)
    return paths


def oam_frame(state: dict, direction: str) -> str:
    name = state["id"]
    pose_index = POSE_NAMES.index(state["pose"])
    travel = int(state.get("x", 0))
    direction_travel = travel if direction == "r" else -travel
    base_tile = (pose_index % POSES_PER_SHEET) * 16
    lines = [f"banim_ashen_sw1_oam_frame_{name}_{direction}:"]
    chunks = [(base_tile, -48), (base_tile + 4, -16), (base_tile + 8, 16)]
    if direction == "l":
        chunks = [(base_tile, 16), (base_tile + 4, -16), (base_tile + 8, -48)]
    attr1 = "0xD000" if direction == "l" else "0xC000"
    for tile, x in chunks:
        lines.append(
            f"\tbanim_frame_oam 0x8000, {attr1}, 0x{tile:X}, "
            f"{x + direction_travel}, -45"
        )
    lines.append("\tbanim_frame_end")
    return "\n".join(lines)


def frame_line(state: dict) -> str:
    name = state["id"]
    pose_index = POSE_NAMES.index(state["pose"])
    sheet = pose_index // POSES_PER_SHEET
    return (
        f"\tbanim_code_frame {state['ticks']}, banim_ashen_sw1_sheet_{sheet}, "
        f"{pose_index}, banim_ashen_sw1_oam_frame_{name}_r - "
        "banim_ashen_sw1_oam_r"
    )


def expand_motion_states(manifest: dict) -> list[dict]:
    """Expand pose targets into integer-pixel, one-tick movement frames."""
    expanded: list[dict] = []
    previous_x = int(manifest["normal_attack"][0].get("x", 0))
    for key_state in manifest["normal_attack"]:
        target_x = int(key_state.get("x", previous_x))
        ticks = int(key_state["ticks"])
        interpolate = key_state.get("interpolate", True) and target_x != previous_x
        if not interpolate:
            expanded.append(
                {
                    **key_state,
                    "event": key_state["id"],
                    "event_first": True,
                    "event_last": True,
                }
            )
        else:
            for tick in range(1, ticks + 1):
                progress = tick / ticks
                expanded.append(
                    {
                        **key_state,
                        "id": f"{key_state['id']}_{tick}",
                        "ticks": 1,
                        "x": round(previous_x + (target_x - previous_x) * progress),
                        "event": key_state["id"],
                        "event_first": tick == 1,
                        "event_last": tick == ticks,
                    }
                )
        previous_x = target_x
    return expanded


def attack_script(manifest: dict, *, critical: bool = False, miss: bool = False) -> str:
    lines = ["\tbanim_code_start_attack_1", "\tbanim_code_start_attack_2"]
    for state in expand_motion_states(manifest):
        event = state["event"]
        if event == "step_1" and state["event_first"]:
            lines.append("\tbanim_code_sound_armor_leap")
        if event == "downswing" and state["event_first"]:
            lines.append("\tbanim_code_sound_axe_swing_long")
        if event == "impact" and state["event_first"]:
            lines.append("\tbanim_code_prepare_hp_deplete")
            if not miss:
                lines += [
                    "\tbanim_code_shake_screnn_heavily",
                    "\tbanim_code_hit_critical_1"
                    if critical
                    else "\tbanim_code_hit_normal",
                    "\tbanim_code_sound_hit_eliwood_promoted_durandal",
                ]
        lines.append(frame_line(state))
        if event == "impact" and state["event_last"]:
            lines.append("\tbanim_code_wait_hp_deplete")
        if event == "recover" and state["event_first"]:
            lines.append("\tbanim_code_sound_step_heavy")
    lines += [
        "\tbanim_code_start_opposite_turn",
        "\tbanim_code_end_dodge",
        "\tbanim_code_end_mode",
    ]
    return "\n".join(lines)


def generate_motion(manifest: dict) -> None:
    externs = "\n".join(
        f"\t.extern banim_ashen_sw1_sheet_{index}" for index in range(SHEET_COUNT)
    )
    static_states = [
        {"id": "idle_static", "pose": "idle", "ticks": 1, "x": 0},
        {"id": "ready_static", "pose": "ready", "ticks": 3, "x": 0},
    ]
    states = expand_motion_states(manifest) + static_states
    oam_left = "\n".join(
        oam_frame(state, "l") for state in states
    )
    oam_right = "\n".join(
        oam_frame(state, "r") for state in states
    )
    stand = "\n".join(
        [frame_line(static_states[0]), "\tbanim_code_wait_hp_deplete", "\tbanim_code_end_mode"]
    )
    dodge = "\n".join(
        [
            frame_line(static_states[0]),
            "\tbanim_code_start_dodge",
            frame_line(static_states[1]),
            frame_line(static_states[0]),
            "\tbanim_code_wait_hp_deplete",
            "\tbanim_code_end_dodge",
            "\tbanim_code_end_mode",
        ]
    )
    normal = attack_script(manifest)
    critical = attack_script(manifest, critical=True)
    miss = attack_script(manifest, miss=True)

    source = f"""@ Generated by scripts/build_ashen_knight_animation.py
\t.global banim_ashen_sw1_script
\t.global banim_ashen_sw1_oam_r
\t.global banim_ashen_sw1_oam_l
\t.include \"../include/banim_sheet.inc\"
\t.include \"../include/banim_code.inc\"
\t.include \"../include/banim_code_frame.inc\"
{externs}

\t.section .data.oam_l
banim_ashen_sw1_oam_l:
{oam_left}

\t.section .data.oam_r
banim_ashen_sw1_oam_r:
{oam_right}

\t.section .data.script
banim_ashen_sw1_script:
banim_ashen_sw1_mode_attack_close:
{normal}
banim_ashen_sw1_mode_attack_close_back:
{normal}
banim_ashen_sw1_mode_attack_close_critical:
{critical}
banim_ashen_sw1_mode_attack_close_critical_back:
{critical}
banim_ashen_sw1_mode_attack_range:
{normal}
banim_ashen_sw1_mode_attack_range_critical:
{critical}
banim_ashen_sw1_mode_dodge_close:
{dodge}
banim_ashen_sw1_mode_dodge_range:
{dodge}
banim_ashen_sw1_mode_stand_close:
{stand}
banim_ashen_sw1_mode_stand:
{stand}
banim_ashen_sw1_mode_stand_range:
{stand}
banim_ashen_sw1_mode_attack_miss:
{miss}

\t.section .data.modes
\t.word banim_ashen_sw1_mode_attack_close - banim_ashen_sw1_script
\t.word banim_ashen_sw1_mode_attack_close_back - banim_ashen_sw1_script
\t.word banim_ashen_sw1_mode_attack_close_critical - banim_ashen_sw1_script
\t.word banim_ashen_sw1_mode_attack_close_critical_back - banim_ashen_sw1_script
\t.word banim_ashen_sw1_mode_attack_range - banim_ashen_sw1_script
\t.word banim_ashen_sw1_mode_attack_range_critical - banim_ashen_sw1_script
\t.word banim_ashen_sw1_mode_dodge_close - banim_ashen_sw1_script
\t.word banim_ashen_sw1_mode_dodge_range - banim_ashen_sw1_script
\t.word banim_ashen_sw1_mode_stand_close - banim_ashen_sw1_script
\t.word banim_ashen_sw1_mode_stand - banim_ashen_sw1_script
\t.word banim_ashen_sw1_mode_stand_range - banim_ashen_sw1_script
\t.word banim_ashen_sw1_mode_attack_miss - banim_ashen_sw1_script
\t.rept 12
\t.word 0
\t.endr
"""
    MOTION.write_text(source)


def make_previews(poses: list[Image.Image], manifest: dict) -> None:
    def transparent_rgba(pose: Image.Image) -> Image.Image:
        rgba = pose.convert("RGBA")
        rgba.putalpha(pose.convert("L").point(lambda value: 0 if value == 0 else 255))
        return rgba

    scale = 4
    label_height = 18
    preview = Image.new(
        "RGB",
        (POSE_SIZE[0] * scale, len(poses) * (POSE_SIZE[1] * scale + label_height)),
        (30, 27, 31),
    )
    draw = ImageDraw.Draw(preview)
    y = 0
    for name, pose in zip(POSE_NAMES, poses, strict=True):
        draw.text((6, y + 3), name.replace("_", " ").title(), fill=(224, 216, 208))
        y += label_height
        rgb = transparent_rgba(pose).resize(
            (POSE_SIZE[0] * scale, POSE_SIZE[1] * scale),
            Image.Resampling.NEAREST,
        )
        stage = Image.new("RGBA", rgb.size, (30, 27, 31, 255))
        stage.alpha_composite(rgb)
        preview.paste(stage.convert("RGB"), (0, y))
        y += POSE_SIZE[1] * scale
    PREVIEW.parent.mkdir(parents=True, exist_ok=True)
    preview.save(PREVIEW)

    qa_scale = 3
    qa_columns = 3
    qa_rows = (len(poses) + qa_columns - 1) // qa_columns
    qa_cell = (POSE_SIZE[0] * qa_scale, POSE_SIZE[1] * qa_scale + label_height)
    white_qa = Image.new(
        "RGB",
        (qa_columns * qa_cell[0], qa_rows * qa_cell[1]),
        (255, 255, 255),
    )
    qa_draw = ImageDraw.Draw(white_qa)
    for index, (name, pose) in enumerate(zip(POSE_NAMES, poses, strict=True)):
        column = index % qa_columns
        row = index // qa_columns
        x = column * qa_cell[0]
        y = row * qa_cell[1]
        qa_draw.text((x + 5, y + 3), name.replace("_", " ").title(), fill=(42, 48, 58))
        rgba = transparent_rgba(pose).resize(
            (POSE_SIZE[0] * qa_scale, POSE_SIZE[1] * qa_scale),
            Image.Resampling.NEAREST,
        )
        white_qa.paste(rgba, (x, y + label_height), rgba)
    white_qa.save(WHITE_QA_PREVIEW)

    frames = []
    durations = []
    for entry in expand_motion_states(manifest):
        pose = poses[POSE_NAMES.index(entry["pose"])]
        rgba = transparent_rgba(pose).resize((384, 256), Image.Resampling.NEAREST)
        stage = Image.new("RGBA", (640, 256), (30, 27, 31, 255))
        stage.alpha_composite(rgba, ((48 + int(entry.get("x", 0))) * 4, 0))
        frames.append(stage.convert("P", palette=Image.Palette.ADAPTIVE, colors=64))
        durations.append(round(entry["ticks"] * 1000 / 60))
    frames[0].save(
        GIF,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        disposal=2,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--refresh-keyposes",
        action="store_true",
        help="overwrite editable poses from the checked-in ImageGen references",
    )
    args = parser.parse_args()

    if args.refresh_keyposes:
        refresh_keyposes()

    manifest = json.loads(MANIFEST.read_text())
    if tuple(manifest["poses"]) != POSE_NAMES:
        raise ValueError("animation.json pose order does not match the compiler")
    poses, _colors = load_poses()
    sheets = pack_sheets(poses)
    generate_motion(manifest)
    make_previews(poses, manifest)

    print(f"Editable poses: {POSE_DIR.relative_to(ROOT)}")
    print("Packed sheets: " + ", ".join(str(path.relative_to(ROOT)) for path in sheets))
    print(f"Motion: {MOTION.relative_to(ROOT)}")
    print(f"Palette: {PALETTE.relative_to(ROOT)}")
    print(f"Preview: {PREVIEW.relative_to(ROOT)}")
    print(f"White QA: {WHITE_QA_PREVIEW.relative_to(ROOT)}")
    print(f"Animation: {GIF.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
