# Earth Bender Stomp-and-Spin Rock Kick animation

For the reusable process extracted from this experiment, see
`docs/CUSTOM_BATTLE_ANIMATION_WORKFLOW.md`. New original animations should
start there rather than copying Ashen Knight's first-generation reduction.

This milestone creates the animation asset first. It does **not** consume a
character ID, class ID, item slot, portrait slot, or ROM battle-animation
pointer yet. The Studio lists it as **Earth Bender · Stomp & Spin Rock Kick** so its
scale, timing, contact, palette, and sound can be approved before gameplay
data is added.

## Motion design

Rock Kick uses sixteen unique drawings. The action now reads as one connected
physical sequence rather than a rock appearing during an ordinary side kick:

1. idle
2. raise the stomping foot
3. drive the stomp downward
4. stomp impact and ground crack
5. rock bud breaks the surface
6. rock rises into kicking height
7. draw inward and start the spin
8. rotate through the back pose
9. chamber the leg during the spin
10. begin extending the spinning kick
11. heel closes on the rock
12. heel contact and launch
13. near flight and kick follow-through
14. far flight and finish the turn
15. rock impact while Toph settles
16. recover to idle

The exact tick timing and Studio annotations live in
`graphics/banim/source/earth_bender/animation.json`.

## Better high-resolution reduction

Ashen's first prototype fitted each complete silhouette independently and
used nearest-neighbor shrinking. A large weapon or effect therefore changed
the calculated scale, and the reduced armor could contain transparency gaps.

Earth Bender uses a different pipeline:

- four small 2x2 source sheets instead of one dense storyboard, giving every
  pose much more source resolution;
- a deliberately child-sized 42-pixel standing silhouette, around 15-20%
  shorter than a typical adult FE8 infantry sprite;
- one shared scale derived from the idle body, never from the rock or the
  widest silhouette;
- actor-only measurements from the right-hand side of each source cell, so a
  large rising rock or a connected kick cannot shift Toph's torso anchor;
- a head/torso anchor plus fixed foot baseline, so a rock touching the foot
  cannot shove or resize the character;
- alpha-aware Lanczos reduction for curved limbs and clothing;
- explicit snapping into a semantic 15-color GBA palette;
- binary silhouette repair followed by a one-pixel FE8-style outline; and
- a separate 22-pixel boulder primitive that stays the same size while its
  first OAM object moves independently of Toph.

This is not automatic tweening between arbitrary pictures. The smoothness
comes from a readable stomp-to-rise-to-spin sequence, stable anatomy and
anchors, short one- and two-tick transitions, and the projectile moving
independently of the body. Toph remains visible during the impact frame.

The 1× sequence deliberately holds the stomp, rise, spin, contact, and recovery
poses longer than the first prototype. After the kick there are five visible
travel frames plus a separate contact hold before the shatter. Close and ranged
attacks share that timing but use different per-frame projectile offsets so the
boulder reaches the Soldier at both FE8 anchor distances.

## Editable source and outputs

- Concept reference: `graphics/banim/source/earth_bender/concept_toph.png`
- High-resolution chroma sheets: `rock_kick_[a-d]_chroma.png`
- Reusable boulder rotations: `rock_projectile_chroma.png`
- Editable indexed poses: `graphics/banim/source/earth_bender/poses/`
- Compiler: `scripts/build_earth_bender_animation.py`
- Packed FE8 sheets: `graphics/banim/banim_earth_at1_sheet_0.png` through `_7.png`
- Motion: `banim/banim_earth_at1_motion.s`
- Palette: `graphics/banim/banim_earth_at1.agbpal`
- Dark preview: `preview/earth_bender_rock_kick_keyposes.png`
- White gap check: `preview/earth_bender_rock_kick_white_qa.png`
- Animation preview: `preview/earth_bender_rock_kick.gif`

Normal regeneration preserves the editable 96x64 pose files:

```sh
./.deps/venv/bin/python scripts/build_earth_bender_animation.py
```

Only use this command when intentionally replacing those poses from the four
high-resolution source sheets:

```sh
./.deps/venv/bin/python scripts/build_earth_bender_animation.py --refresh-keyposes
```

## Sound and hit timing

The coil uses a compact heavy step, the stone breakout uses the dropped-axe
ground crash, the launch uses a short whoosh, and the shatter uses the heavy
promoted impact plus screen shake. The Studio maps those commands to local
preview sounds and retains its mute control.

At close distance the rock uses the normal three-object frame. At ranged
distance, only the first 32-pixel object containing the in-flight rock or
debris moves to the distant enemy anchor; Toph's two body objects remain fixed.
This lets both Studio distance modes make contact without sliding or scaling
the character.

## Runtime integration

Toph is now integrated as character slot `0x31` and Earth Bender class slot
`0x78`. Rock Kick uses item slot `0xBD` as a physical, 1-2 range attack and
routes Toph to the standalone Earth Bender motion/OAM regardless of the
underlying sword weapon channel. Her authored battle palette is repeated for
all five faction banks and registered as a character-specific palette.

The portrait source is
`graphics/portrait/source/portrait_Toph_chroma.png`. The child-sized, one-tile
map-sprite source is
`graphics/unit_icon/source/toph_map_sprite_reference.png`; rebuild its three
standing frames and fifteen directional movement frames with:

```sh
./.deps/venv/bin/python scripts/build_toph_map_sprite.py
```

The three standing frames now communicate the Earth Bender class rather than
an ordinary walk cycle: grounded guard, raised-knee stomp preparation, and a
low impact pose with rock chips. Actor-only scaling keeps Toph full-sized when
the impact effect widens the source silhouette. Both her green tunic and cream
trousers route through the blue-faction ramp, leaving skin and earth accents
distinct while making her allegiance readable at map scale.

Chapter 1 loads her as a permanent blue level-1 unit beside Nick, Cody, and
Kreb at `(10, 9)`, equipped with Rock Kick and a Vulnerary.
