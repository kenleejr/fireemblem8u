# Air Bender Air Spiral animation

This integration adds Aang as a playable level-1 Air Bender and translates the
four-stage concept into a readable FE8 close-range attack.

## Motion design

Air Spiral uses sixteen editable drawings and sixty-nine displayed ticks:

1. ground in a ready stance;
2. compress into a crouched coil;
3. sweep an air ribbon around the ankles;
4. raise the orbit to the waist;
5. plant and rotate through the back pose;
6. widen the vortex around the body;
7. hold the full spiral with Aang visible at its center;
8. narrow the vortex upward;
9. release a compressed gust with both palms;
10. carry the gust into the enemy-side OAM object;
11. burst upward at contact; and
12. settle and recover.

Aang's revised actor reduction targets a 38-pixel idle silhouette, four pixels
shorter than Toph. The high-resolution source anatomy uses a smaller head and
longer torso/limbs so the native sprite reads as a compact child rather than a
large chibi figure.

The separate enemy-side air column lets the hit read at FE8's actual close
battle anchors without moving or rescaling Aang. Air Spiral is intentionally
range 1; its motion does not fake long-distance projectile travel.

## Sources and outputs

- Portrait source: `graphics/portrait/source/portrait_Aang_chroma.png`
- Map-sprite source: `graphics/unit_icon/source/aang_map_sprite_reference.png`
- High-resolution pose sheets: `graphics/banim/source/air_bender/air_spiral_[a-d]_chroma.png`
- Editable native poses: `graphics/banim/source/air_bender/poses/`
- Timing manifest: `graphics/banim/source/air_bender/animation.json`
- Compiler: `scripts/build_air_bender_animation.py`
- Packed animation sheets: `graphics/banim/banim_air_at1_sheet_0.png` through `_7.png`
- Motion: `banim/banim_air_at1_motion.s`
- Character palette: `graphics/banim/character_palette/banim_pal_aang.agbpal`
- Key-pose preview: `preview/air_bender_air_spiral_keyposes.png`
- White-background QA: `preview/air_bender_air_spiral_white_qa.png`
- Playback preview: `preview/air_bender_air_spiral.gif`

Normal regeneration preserves the editable 96x64 poses:

```sh
python3 scripts/build_air_bender_animation.py
```

Only refresh them from the high-resolution chroma sheets intentionally:

```sh
python3 scripts/build_air_bender_animation.py --refresh-keyposes
```

The wind-up keeps the established source scale so crouches, turns, and the
vortex retain their authored motion. Its first eight source poses receive an
anatomy pass using the recovery guard as the proportion reference. The same
recovery guard is reused as the opening idle. From release through recovery,
the compiler normalizes Aang's measured body height back to the 38-pixel idle
stature; this prevents the taller generated tail poses from making him grow
after the hit and then snap smaller when battle idle resumes.

The map sprite is rebuilt with:

```sh
python3 scripts/build_aang_map_sprite.py
```

Its selected frames are class-action poses: a grounded guard followed by two
arm sweeps with compact air crescents. The compiler measures the connected
actor independently of the air effect so the selected frames do not shrink.
The former Tent channel retains its required 16x32 wait-frame geometry, with
the one-tile actor anchored in the lower half.

## Runtime integration

Aang uses character slot `0x32`, Air Bender class slot `0x79`, Air Spiral item
slot `0xBE`, and portrait/FID `0xB2`. Chapter 1 loads him permanently at
`(10, 8)` with Air Spiral and a Vulnerary.
