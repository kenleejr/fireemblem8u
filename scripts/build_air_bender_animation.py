#!/usr/bin/env python3
"""Build Aang's standalone Air Bender Air Spiral animation for FE8.

This reuses the fixed-anchor, palette-aware compiler proven by Earth Bender,
while supplying Air Spiral's own sources, palette, timing, and sound events.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import build_earth_bender_animation as base


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "graphics/banim/source/air_bender"
POSE_NAMES = (
    "idle", "crouch", "sweep_low", "orbit_rise",
    "spin_start", "spin_back", "spin_chamber", "vortex_full",
    "vortex_peak", "release", "follow_through", "spin_finish",
    "gust_far", "impact", "settle", "recover",
)
NORMALIZED_UPRIGHT_POSES = {
    "idle",
    "release",
    "follow_through",
    "spin_finish",
    "gust_far",
    "impact",
    "settle",
    "recover",
}
# Preserve the approved action scale even when the ImageGen anatomy pass moves
# the top of the idle head. This is the pre-edit source height that established
# Aang's 38-pixel child-sized battle scale.
REFERENCE_IDLE_SOURCE_HEIGHT = 205
PREFIX = "banim_air_at1"

base.SOURCE = SOURCE
base.POSE_DIR = SOURCE / "poses"
base.MANIFEST = SOURCE / "animation.json"
base.REFERENCE_PATHS = tuple(SOURCE / f"air_spiral_{letter}_chroma.png" for letter in "abcd")
base.POSE_NAMES = POSE_NAMES
base.SHEET_COUNT = 8
base.PREFIX = PREFIX
base.PALETTE = ROOT / "graphics/banim" / f"{PREFIX}.agbpal"
base.CHARACTER_PALETTE = ROOT / "graphics/banim/character_palette/banim_pal_aang.agbpal"
base.MOTION = ROOT / "banim" / f"{PREFIX}_motion.s"
base.PREVIEW = ROOT / "preview/air_bender_air_spiral_keyposes.png"
base.WHITE_QA = ROOT / "preview/air_bender_air_spiral_white_qa.png"
base.GIF = ROOT / "preview/air_bender_air_spiral.gif"
# Keep Aang visibly child-sized beside FE8's adult infantry and Toph's
# deliberately compact 42-pixel Earth Bender silhouette.
base.TARGET_IDLE_HEIGHT = 38
base.BODY_CENTER_X = 59
base.COLORS = [
    (0, 0, 0),
    (16, 24, 32),
    (40, 48, 64),
    (64, 88, 120),
    (88, 144, 200),
    (152, 208, 232),
    (232, 248, 248),
    (88, 40, 16),
    (144, 56, 16),
    (216, 72, 16),
    (248, 120, 24),
    (160, 104, 40),
    (240, 176, 56),
    (248, 216, 112),
    (200, 120, 72),
    (248, 192, 120),
]


def no_projectile_install() -> None:
    # The generated poses already reserve the left OAM object for gust/contact
    # art. Air Spiral is a close-range attack, so no projectile translation is
    # needed and Aang remains fixed at the battle anchor.
    return None


def actor_body_metrics(image):
    """Anchor on Aang's warm-colored body, never a larger wind component."""
    alpha = image.getchannel("A")
    foreground = {
        (x, y)
        for y in range(image.height)
        for x in range(round(image.width * 0.30), image.width)
        if alpha.getpixel((x, y)) >= 128
    }
    components = []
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
        raise ValueError("no Aang subject found in Air Bender source cell")

    pixels = image.load()

    def warm_score(component):
        return sum(
            1
            for x, y in component
            if pixels[x, y][0] > pixels[x, y][2] * 1.25
            and pixels[x, y][0] > pixels[x, y][1] * 1.02
        )

    body = max(components, key=lambda component: (warm_score(component), len(component)))
    top = min(y for _x, y in body)
    bottom = max(y for _x, y in body) + 1
    upper_cutoff = top + round((bottom - top) * 0.55)
    upper_x = sorted(x for x, y in body if y < upper_cutoff)
    center_x = float(upper_x[len(upper_x) // 2])
    return center_x, top, bottom


def refresh_keyposes() -> None:
    """Reduce Aang's sources without a taller post-attack recovery."""
    cells = base.source_cells()
    # The approved recovery guard has the strongest proportions, so reuse it
    # exactly as the opening battle idle instead of the older chibi stance.
    cells[0] = cells[POSE_NAMES.index("recover")]
    shared_scale = base.TARGET_IDLE_HEIGHT / REFERENCE_IDLE_SOURCE_HEIGHT
    base.POSE_DIR.mkdir(parents=True, exist_ok=True)
    expected = {f"{name}.png" for name in POSE_NAMES}
    for obsolete in base.POSE_DIR.glob("*.png"):
        if obsolete.name not in expected:
            obsolete.unlink()

    for name, (cell, body_bounds) in zip(POSE_NAMES, cells, strict=True):
        scale = shared_scale
        if name in NORMALIZED_UPRIGHT_POSES:
            # The generated tail poses have a longer torso/leg silhouette than
            # the idle source. Match their actor height to idle so returning
            # from the attack does not make Aang visibly grow and then shrink.
            body_height = body_bounds[2] - body_bounds[1]
            scale = base.TARGET_IDLE_HEIGHT / body_height
        pose = base.index_pose(base.render_pose(cell, body_bounds, scale))
        pose.save(base.POSE_DIR / f"{name}.png", bits=4, optimize=False)

    no_projectile_install()
    base.write_palette()


def attack_script(
    manifest: dict,
    *,
    critical: bool = False,
    miss: bool = False,
    ranged: bool = False,
) -> str:
    lines = ["\tbanim_code_start_attack_1", "\tbanim_code_start_attack_2"]
    states = base.motion_states(manifest)
    for state in states:
        event = state["id"]
        if event == "sweep_low":
            lines.append("\tbanim_code_sound_whoosh")
        if event == "vortex_full":
            lines.append("\tbanim_code_sound_magic_sage")
        if event == "release":
            lines.append("\tbanim_code_sound_whoosh")
        if event == "impact":
            lines.append("\tbanim_code_prepare_hp_deplete")
            if not miss:
                lines.extend([
                    "\tbanim_code_shake_screnn_slightly",
                    "\tbanim_code_hit_critical_1" if critical else "\tbanim_code_hit_normal",
                    "\tbanim_code_sound_whoosh",
                ])
        lines.append(base.frame_line(state))
        if event == "impact":
            lines.append("\tbanim_code_wait_hp_deplete")
    lines.extend([
        "\tbanim_code_start_opposite_turn",
        "\tbanim_code_end_dodge",
        "\tbanim_code_end_mode",
    ])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh-keyposes", action="store_true")
    args = parser.parse_args()
    base.install_large_projectiles = no_projectile_install
    base.body_metrics = actor_body_metrics
    base.attack_script = attack_script
    if args.refresh_keyposes:
        refresh_keyposes()
    manifest = json.loads(base.MANIFEST.read_text())
    if tuple(manifest["poses"]) != POSE_NAMES:
        raise ValueError("animation.json pose order does not match the compiler")
    poses = base.load_poses()
    sheets = base.pack_sheets(poses)
    base.generate_motion(manifest)
    base.MOTION.write_text(base.MOTION.read_text().replace(
        "Generated by scripts/build_earth_bender_animation.py",
        "Generated by scripts/build_air_bender_animation.py",
        1,
    ))
    base.make_previews(poses, manifest)
    print(f"Editable poses: {base.POSE_DIR.relative_to(ROOT)}")
    print("Packed sheets: " + ", ".join(str(path.relative_to(ROOT)) for path in sheets))
    print(f"Motion: {base.MOTION.relative_to(ROOT)}")
    print(f"Palette: {base.PALETTE.relative_to(ROOT)}")
    print(f"Character palette: {base.CHARACTER_PALETTE.relative_to(ROOT)}")
    print(f"Preview: {base.PREVIEW.relative_to(ROOT)}")
    print(f"White QA: {base.WHITE_QA.relative_to(ROOT)}")
    print(f"Animation: {base.GIF.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
