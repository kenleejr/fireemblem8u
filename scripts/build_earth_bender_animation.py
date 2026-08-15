#!/usr/bin/env python3
"""Build Toph's standalone Earth Bender Stomp-and-Spin Rock Kick for FE8.

The ImageGen references are four 2x2 chroma sheets. Unlike the original Ashen
prototype, every cell is reduced with one shared body scale and a fixed
body/foot anchor. RGBA Lanczos reduction preserves curves, a semantic 15-color
palette restores hard GBA color clusters, and the final silhouette is repaired
and outlined after quantization. Normal builds preserve the editable poses;
use --refresh-keyposes only to rebuild them from the high-resolution sources.
"""

from __future__ import annotations

import argparse
import json
import struct
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "graphics" / "banim" / "source" / "earth_bender"
POSE_DIR = SOURCE / "poses"
MANIFEST = SOURCE / "animation.json"
REFERENCE_PATHS = tuple(SOURCE / f"rock_kick_{letter}_chroma.png" for letter in "abcd")
PROJECTILE_REFERENCE = SOURCE / "rock_projectile_chroma.png"
BANIM = ROOT / "graphics" / "banim"
PREFIX = "banim_earth_at1"
PALETTE = BANIM / f"{PREFIX}.agbpal"
CHARACTER_PALETTE = BANIM / "character_palette" / "banim_pal_toph.agbpal"
MOTION = ROOT / "banim" / f"{PREFIX}_motion.s"
PREVIEW = ROOT / "preview" / "earth_bender_rock_kick_keyposes.png"
WHITE_QA = ROOT / "preview" / "earth_bender_rock_kick_white_qa.png"
GIF = ROOT / "preview" / "earth_bender_rock_kick.gif"

POSE_SIZE = (96, 64)
BASELINE = 61
BODY_CENTER_X = 56
# Toph is a child. Adult-sized FE8 infantry commonly approach 48-52 pixels;
# her 42-pixel standing silhouette stays visibly smaller without becoming a
# chibi or losing the hands/face after palette reduction.
TARGET_IDLE_HEIGHT = 42
PROJECTILE_SIZE = 22
PROJECTILE_Y = 29
POSES_PER_SHEET = 2
POSE_NAMES = (
    "idle",
    "stomp_raise",
    "stomp_drop",
    "stomp_impact",
    "rock_bud",
    "rock_rise",
    "spin_start",
    "spin_back",
    "spin_chamber",
    "spin_extend",
    "kick_ready",
    "kick_contact",
    "follow_through",
    "spin_finish",
    "impact",
    "recover",
)
SHEET_COUNT = (len(POSE_NAMES) + POSES_PER_SHEET - 1) // POSES_PER_SHEET

# Transparent + outline/hair, greens, creams, skin, and stone. Values are
# already aligned to GBA BGR555 precision so the Studio and ROM agree.
COLORS = [
    (0, 0, 0),
    (16, 16, 16),
    (32, 32, 24),
    (32, 56, 24),
    (56, 88, 32),
    (104, 120, 48),
    (184, 144, 48),
    (136, 120, 80),
    (192, 176, 120),
    (232, 216, 168),
    (120, 72, 48),
    (208, 144, 96),
    (72, 56, 40),
    (120, 88, 56),
    (184, 144, 88),
    (224, 192, 128),
]


def is_magenta(pixel: tuple[int, int, int, int]) -> bool:
    red, green, blue, _alpha = pixel
    return red > 180 and blue > 165 and green < 115 and red + blue > green * 3.2


def keyed_cell(image: Image.Image, column: int, row: int) -> Image.Image:
    cell_width = image.width // 2
    cell_height = image.height // 2
    cell = image.crop(
        (
            column * cell_width,
            row * cell_height,
            (column + 1) * cell_width,
            (row + 1) * cell_height,
        )
    ).convert("RGBA")
    pixels = cell.load()
    for y in range(cell.height):
        for x in range(cell.width):
            red, green, blue, _alpha = pixels[x, y]
            if is_magenta(pixels[x, y]):
                pixels[x, y] = (0, 0, 0, 0)
            else:
                pixels[x, y] = (red, green, blue, 255)
    return cell


def body_metrics(image: Image.Image) -> tuple[float, int, int]:
    alpha = image.getchannel("A")
    # The attack effect always lives on the left and Toph on the right. Measure
    # anatomy only in the right-hand actor region: a rising stone pillar can be
    # larger than the child, and a kick can connect both into one component.
    # Neither case is allowed to change her scale or torso anchor.
    actor_region_left = round(image.width * 0.38)
    foreground = {
        (x, y)
        for y in range(image.height)
        for x in range(actor_region_left, image.width)
        if alpha.getpixel((x, y)) >= 128
    }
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
    if not components:
        raise ValueError("no subject found in Earth Bender source cell")
    body = max(components, key=len)
    top = min(y for _x, y in body)
    bottom = max(y for _x, y in body) + 1
    # Anchor on the head/torso rather than a wide kicking leg.
    upper_cutoff = top + round((bottom - top) * 0.55)
    upper_x = sorted(x for x, y in body if y < upper_cutoff)
    center_x = float(upper_x[len(upper_x) // 2])
    return center_x, top, bottom


def render_pose(
    cell: Image.Image,
    body: tuple[float, int, int],
    scale: float,
) -> Image.Image:
    subject_bounds = cell.getbbox()
    if subject_bounds is None:
        raise ValueError("empty Earth Bender source cell")
    subject = cell.crop(subject_bounds)
    size = (
        max(1, round(subject.width * scale)),
        max(1, round(subject.height * scale)),
    )
    # Alpha-aware antialiasing is intentional here. The next stage snaps the
    # result back to the fixed semantic palette and a binary silhouette.
    reduced = subject.resize(size, Image.Resampling.LANCZOS)

    left, top, _right, _bottom = subject_bounds
    body_source_x, _body_top, body_bottom = body
    body_center = (body_source_x - left) * scale
    body_floor = (body_bottom - top) * scale
    destination = (
        round(BODY_CENTER_X - body_center),
        round(BASELINE - body_floor),
    )
    canvas = Image.new("RGBA", POSE_SIZE, (0, 0, 0, 0))
    canvas.alpha_composite(reduced, destination)
    return canvas


def palette_image() -> Image.Image:
    palette = Image.new("P", (1, 1), 0)
    flat = [channel for color in COLORS for channel in color]
    palette.putpalette(flat + [0] * (768 - len(flat)))
    return palette


def nearest_color(rgb: tuple[int, int, int]) -> int:
    return min(
        range(1, 16),
        key=lambda index: sum(
            (COLORS[index][channel] - rgb[channel]) ** 2 for channel in range(3)
        ),
    )


def index_pose(image: Image.Image) -> Image.Image:
    indexed = Image.new("P", image.size, 0)
    indexed.putpalette(palette_image().getpalette())
    source = image.load()
    pixels = indexed.load()
    for y in range(image.height):
        for x in range(image.width):
            red, green, blue, alpha = source[x, y]
            if alpha >= 72:
                pixels[x, y] = nearest_color((red, green, blue))
    return repair_and_outline(indexed)


def repair_and_outline(image: Image.Image) -> Image.Image:
    repaired = image.copy()
    pixels = repaired.load()
    width, height = repaired.size

    def neighbors(x: int, y: int):
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < width and 0 <= ny < height:
                yield nx, ny

    # Close only strongly supported one-pixel leaks. Detached dust and rock
    # chips remain separate because their exterior regions are not surrounded.
    for _pass in range(2):
        original = repaired.copy()
        original_pixels = original.load()
        for y in range(1, height - 1):
            for x in range(1, width - 1):
                if original_pixels[x, y] != 0:
                    continue
                colors = [
                    original_pixels[nx, ny]
                    for nx, ny in neighbors(x, y)
                    if original_pixels[nx, ny] != 0
                ]
                if len(colors) >= 5:
                    pixels[x, y] = Counter(colors).most_common(1)[0][0]

    # A one-pixel dark boundary restores the decisive FE8 silhouette after the
    # antialiased reduction, without sacrificing the smoother internal shapes.
    original = repaired.copy()
    original_pixels = original.load()
    for y in range(height):
        for x in range(width):
            if original_pixels[x, y] == 0:
                continue
            if any(original_pixels[nx, ny] == 0 for nx, ny in neighbors(x, y)):
                pixels[x, y] = 1
    return repaired


def source_cells() -> list[tuple[Image.Image, tuple[float, int, int]]]:
    result = []
    for path in REFERENCE_PATHS:
        image = Image.open(path).convert("RGBA")
        for row in range(2):
            for column in range(2):
                cell = keyed_cell(image, column, row)
                result.append((cell, body_metrics(cell)))
    if len(result) != len(POSE_NAMES):
        raise ValueError("Earth Bender source sheets do not match the pose list")
    return result


def refresh_keyposes() -> None:
    cells = source_cells()
    idle_body = cells[0][1]
    shared_scale = TARGET_IDLE_HEIGHT / (idle_body[2] - idle_body[1])
    POSE_DIR.mkdir(parents=True, exist_ok=True)
    expected = {f"{name}.png" for name in POSE_NAMES}
    for obsolete in POSE_DIR.glob("*.png"):
        if obsolete.name not in expected:
            obsolete.unlink()
    for name, (cell, body_bounds) in zip(POSE_NAMES, cells, strict=True):
        pose = index_pose(render_pose(cell, body_bounds, shared_scale))
        pose.save(POSE_DIR / f"{name}.png", bits=4, optimize=False)
    install_large_projectiles()
    write_palette()


def projectile_variants() -> list[Image.Image]:
    source = Image.open(PROJECTILE_REFERENCE).convert("RGBA")
    variants: list[Image.Image] = []
    for row in range(2):
        for column in range(2):
            cell = keyed_cell(source, column, row)
            bounds = cell.getbbox()
            if bounds is None:
                raise ValueError("empty Earth Bender projectile source cell")
            rock = cell.crop(bounds)
            scale = PROJECTILE_SIZE / max(rock.width, rock.height)
            size = (max(1, round(rock.width * scale)), max(1, round(rock.height * scale)))
            reduced = rock.resize(size, Image.Resampling.LANCZOS)
            canvas = Image.new("RGBA", (PROJECTILE_SIZE, PROJECTILE_SIZE), (0, 0, 0, 0))
            canvas.alpha_composite(
                reduced,
                ((PROJECTILE_SIZE - size[0]) // 2, (PROJECTILE_SIZE - size[1]) // 2),
            )
            variants.append(index_pose(canvas))
    return variants


def install_large_projectiles() -> None:
    """Replace the tiny generated flight pebbles with one stable boulder."""
    variants = projectile_variants()
    for pose_name, variant_index in (("follow_through", 0), ("spin_finish", 1)):
        path = POSE_DIR / f"{pose_name}.png"
        pose = Image.open(path).copy()
        # The first 32-pixel OAM object is reserved for the projectile. Clearing
        # it lets the motion script move the boulder without moving Toph.
        ImageDraw.Draw(pose).rectangle((0, 0, 31, 63), fill=0)
        mask = Image.new("L", variants[variant_index].size, 0)
        mask.putdata(
            [255 if value else 0 for value in variants[variant_index].get_flattened_data()]
        )
        pose.paste(variants[variant_index], (0, PROJECTILE_Y), mask)
        pose.save(path, bits=4, optimize=False)


def write_palette() -> None:
    data = bytearray()
    for red, green, blue in COLORS:
        value = (red >> 3) | ((green >> 3) << 5) | ((blue >> 3) << 10)
        data.extend(struct.pack("<H", value))
    PALETTE.write_bytes(data)
    # Character palettes contain one 16-color bank for each allegiance. Toph
    # keeps the same authored greens and creams in every faction slot.
    CHARACTER_PALETTE.parent.mkdir(parents=True, exist_ok=True)
    CHARACTER_PALETTE.write_bytes(data * 5)


def load_poses() -> list[Image.Image]:
    paths = [POSE_DIR / f"{name}.png" for name in POSE_NAMES]
    missing = [path for path in paths if not path.exists()]
    if missing:
        raise FileNotFoundError("missing Earth Bender poses; run with --refresh-keyposes")
    poses = [Image.open(path) for path in paths]
    expected_palette = poses[0].getpalette()[: 16 * 3]
    for path, pose in zip(paths, poses, strict=True):
        if pose.mode != "P" or pose.size != POSE_SIZE:
            raise ValueError(f"{path} must be a 96x64 indexed PNG")
        if pose.getpalette()[: 16 * 3] != expected_palette:
            raise ValueError(f"{path} does not share the Earth Bender palette")
        if max(pose.get_flattened_data()) > 15:
            raise ValueError(f"{path} uses palette indices above 15")
    write_palette()
    return poses


def pack_sheets(poses: list[Image.Image]) -> list[Path]:
    paths = []
    for sheet_index in range(SHEET_COUNT):
        sheet = Image.new("P", (256, 64), 0)
        sheet.putpalette(poses[0].getpalette())
        for slot in range(POSES_PER_SHEET):
            pose_index = sheet_index * POSES_PER_SHEET + slot
            if pose_index < len(poses):
                sheet.paste(poses[pose_index], (slot * 128, 0))
        path = BANIM / f"{PREFIX}_sheet_{sheet_index}.png"
        sheet.save(path, bits=4, optimize=False)
        paths.append(path)
    return paths


def motion_states(manifest: dict) -> list[dict]:
    return [{**state, "x": int(state.get("x", 0))} for state in manifest["normal_attack"]]


def ranged_motion_states(manifest: dict) -> list[dict]:
    states = []
    for state in motion_states(manifest):
        ranged = {**state, "id": f"{state['id']}_range"}
        if "range_projectile_x" in state:
            ranged["projectile_x"] = int(state["range_projectile_x"])
        states.append(ranged)
    return states


def oam_frame(state: dict, direction: str) -> str:
    pose_index = POSE_NAMES.index(state["pose"])
    base_tile = (pose_index % POSES_PER_SHEET) * 16
    travel = int(state.get("x", 0)) * (1 if direction == "r" else -1)
    chunks = [(base_tile, -56), (base_tile + 4, -24), (base_tile + 8, 8)]
    if direction == "l":
        chunks = [(base_tile, 8), (base_tile + 4, -24), (base_tile + 8, -56)]
    if "projectile_x" in state:
        # Rock/debris lives entirely in the first 32-pixel object. Move just
        # that object along the authored path while Toph remains fixed.
        tile, x = chunks[0]
        shift = int(state["projectile_x"])
        chunks[0] = (tile, x + shift * (1 if direction == "r" else -1))
    attr1 = "0xD000" if direction == "l" else "0xC000"
    lines = [f"{PREFIX}_oam_frame_{state['id']}_{direction}:"]
    for tile, x in chunks:
        lines.append(
            f"\tbanim_frame_oam 0x8000, {attr1}, 0x{tile:X}, {x + travel}, -45"
        )
    lines.append("\tbanim_frame_end")
    return "\n".join(lines)


def frame_line(state: dict) -> str:
    pose_index = POSE_NAMES.index(state["pose"])
    sheet = pose_index // POSES_PER_SHEET
    return (
        f"\tbanim_code_frame {state['ticks']}, {PREFIX}_sheet_{sheet}, {pose_index}, "
        f"{PREFIX}_oam_frame_{state['id']}_r - {PREFIX}_oam_r"
    )


def attack_script(
    manifest: dict,
    *,
    critical: bool = False,
    miss: bool = False,
    ranged: bool = False,
) -> str:
    lines = ["\tbanim_code_start_attack_1", "\tbanim_code_start_attack_2"]
    states = ranged_motion_states(manifest) if ranged else motion_states(manifest)
    for state in states:
        event = state["id"].removesuffix("_range")
        if event == "stomp_raise":
            lines.append("\tbanim_code_sound_step_heavy_quick")
        if event == "stomp_impact":
            lines.append("\tbanim_code_sound_axe_drop_ground")
            lines.append("\tbanim_code_shake_screnn_slightly")
        if event == "rock_rise":
            lines.append("\tbanim_code_sound_step_heavy")
        if event == "kick_contact":
            lines.append("\tbanim_code_sound_whoosh")
        if event == "impact":
            lines.append("\tbanim_code_prepare_hp_deplete")
            if not miss:
                lines.extend(
                    [
                        "\tbanim_code_shake_screnn_heavily",
                        "\tbanim_code_hit_critical_1" if critical else "\tbanim_code_hit_normal",
                        "\tbanim_code_sound_earth_impact",
                    ]
                )
        lines.append(frame_line(state))
        if event == "impact":
            lines.append("\tbanim_code_wait_hp_deplete")
    lines.extend(
        [
            "\tbanim_code_start_opposite_turn",
            "\tbanim_code_end_dodge",
            "\tbanim_code_end_mode",
        ]
    )
    return "\n".join(lines)


def generate_motion(manifest: dict) -> None:
    static_states = [
        {"id": "idle_static", "pose": "idle", "ticks": 1, "x": 0},
        {"id": "guard_static", "pose": "recover", "ticks": 3, "x": 0},
    ]
    states = motion_states(manifest) + ranged_motion_states(manifest) + static_states
    externs = "\n".join(f"\t.extern {PREFIX}_sheet_{index}" for index in range(SHEET_COUNT))
    oam_left = "\n".join(oam_frame(state, "l") for state in states)
    oam_right = "\n".join(oam_frame(state, "r") for state in states)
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
    ranged = attack_script(manifest, ranged=True)
    ranged_critical = attack_script(manifest, critical=True, ranged=True)
    source = f"""@ Generated by scripts/build_earth_bender_animation.py
\t.global {PREFIX}_script
\t.global {PREFIX}_oam_r
\t.global {PREFIX}_oam_l
\t.include "../include/banim_sheet.inc"
\t.include "../include/banim_code.inc"
\t.include "../include/banim_code_frame.inc"
{externs}

\t.section .data.oam_l
{PREFIX}_oam_l:
{oam_left}

\t.section .data.oam_r
{PREFIX}_oam_r:
{oam_right}

\t.section .data.script
{PREFIX}_script:
{PREFIX}_mode_attack_close:
{normal}
{PREFIX}_mode_attack_close_back:
{normal}
{PREFIX}_mode_attack_close_critical:
{critical}
{PREFIX}_mode_attack_close_critical_back:
{critical}
{PREFIX}_mode_attack_range:
{ranged}
{PREFIX}_mode_attack_range_critical:
{ranged_critical}
{PREFIX}_mode_dodge_close:
{dodge}
{PREFIX}_mode_dodge_range:
{dodge}
{PREFIX}_mode_stand_close:
{stand}
{PREFIX}_mode_stand:
{stand}
{PREFIX}_mode_stand_range:
{stand}
{PREFIX}_mode_attack_miss:
{miss}

\t.section .data.modes
\t.word {PREFIX}_mode_attack_close - {PREFIX}_script
\t.word {PREFIX}_mode_attack_close_back - {PREFIX}_script
\t.word {PREFIX}_mode_attack_close_critical - {PREFIX}_script
\t.word {PREFIX}_mode_attack_close_critical_back - {PREFIX}_script
\t.word {PREFIX}_mode_attack_range - {PREFIX}_script
\t.word {PREFIX}_mode_attack_range_critical - {PREFIX}_script
\t.word {PREFIX}_mode_dodge_close - {PREFIX}_script
\t.word {PREFIX}_mode_dodge_range - {PREFIX}_script
\t.word {PREFIX}_mode_stand_close - {PREFIX}_script
\t.word {PREFIX}_mode_stand - {PREFIX}_script
\t.word {PREFIX}_mode_stand_range - {PREFIX}_script
\t.word {PREFIX}_mode_attack_miss - {PREFIX}_script
\t.rept 12
\t.word 0
\t.endr
"""
    MOTION.write_text(source)


def transparent_rgba(pose: Image.Image) -> Image.Image:
    rgba = pose.convert("RGBA")
    rgba.putalpha(pose.convert("L").point(lambda value: 0 if value == 0 else 255))
    return rgba


def make_previews(poses: list[Image.Image], manifest: dict) -> None:
    scale = 3
    label_height = 18
    columns = 4
    rows = (len(poses) + columns - 1) // columns
    cell = (POSE_SIZE[0] * scale, POSE_SIZE[1] * scale + label_height)
    preview = Image.new("RGB", (columns * cell[0], rows * cell[1]), (24, 24, 20))
    white = Image.new("RGB", preview.size, (255, 255, 255))
    preview_draw = ImageDraw.Draw(preview)
    white_draw = ImageDraw.Draw(white)
    for index, (name, pose) in enumerate(zip(POSE_NAMES, poses, strict=True)):
        x = index % columns * cell[0]
        y = index // columns * cell[1]
        label = name.replace("_", " ").title()
        preview_draw.text((x + 5, y + 3), label, fill=(224, 216, 168))
        white_draw.text((x + 5, y + 3), label, fill=(32, 48, 24))
        sprite = transparent_rgba(pose).resize(
            (POSE_SIZE[0] * scale, POSE_SIZE[1] * scale), Image.Resampling.NEAREST
        )
        preview.paste(sprite, (x, y + label_height), sprite)
        white.paste(sprite, (x, y + label_height), sprite)
    PREVIEW.parent.mkdir(parents=True, exist_ok=True)
    preview.save(PREVIEW)
    white.save(WHITE_QA)

    frames = []
    durations = []
    for state in motion_states(manifest):
        pose = poses[POSE_NAMES.index(state["pose"])]
        stage = Image.new("RGBA", (640, 256), (24, 24, 20, 255))
        rgba = transparent_rgba(pose)
        if "projectile_x" in state:
            # Mirror the independent first OAM object used by the ROM/Studio so
            # the GIF also shows the boulder crossing the screen.
            projectile = rgba.crop((0, 0, 32, 64)).resize(
                (128, 256), Image.Resampling.NEAREST
            )
            actor = rgba.crop((32, 0, 96, 64)).resize(
                (256, 256), Image.Resampling.NEAREST
            )
            stage.alpha_composite(actor, (256, 0))
            stage.alpha_composite(projectile, (128 + int(state["projectile_x"]) * 4, 0))
        else:
            sprite = rgba.resize((384, 256), Image.Resampling.NEAREST)
            stage.alpha_composite(sprite, (128, 0))
        frames.append(stage.convert("P", palette=Image.Palette.ADAPTIVE, colors=64))
        durations.append(round(state["ticks"] * 1000 / 60))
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
        help="overwrite editable poses from the checked-in high-resolution chroma sheets",
    )
    args = parser.parse_args()
    if args.refresh_keyposes:
        refresh_keyposes()

    manifest = json.loads(MANIFEST.read_text())
    if tuple(manifest["poses"]) != POSE_NAMES:
        raise ValueError("animation.json pose order does not match the compiler")
    poses = load_poses()
    sheets = pack_sheets(poses)
    generate_motion(manifest)
    make_previews(poses, manifest)
    print(f"Editable poses: {POSE_DIR.relative_to(ROOT)}")
    print("Packed sheets: " + ", ".join(str(path.relative_to(ROOT)) for path in sheets))
    print(f"Motion: {MOTION.relative_to(ROOT)}")
    print(f"Palette: {PALETTE.relative_to(ROOT)}")
    print(f"Character palette: {CHARACTER_PALETTE.relative_to(ROOT)}")
    print(f"Preview: {PREVIEW.relative_to(ROOT)}")
    print(f"White QA: {WHITE_QA.relative_to(ROOT)}")
    print(f"Animation: {GIF.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
