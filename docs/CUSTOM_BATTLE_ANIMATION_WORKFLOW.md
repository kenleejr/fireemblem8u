# Original FE8 battle-animation workflow

This is the preferred process for creating a new FE8 battle animation in this
project. It was proven with **Earth Bender · Stomp & Spin Rock Kick** and
supersedes the image-reduction assumptions used by the first Ashen Knight
prototype.

The central rule is simple: keep the character stable, treat weapons and
effects as separate objects, and approve the animation in the Studio before
spending class, character, item, or pointer slots in the ROM.

## 1. Design motion as readable actions

Write the attack as named physical beats before generating artwork. Earth
Bender was planned as:

1. grounded idle;
2. lift the foot;
3. drive the stomp;
4. crack the ground;
5. grow the rock;
6. begin the spin;
7. rotate through the back pose;
8. chamber the leg;
9. extend the kick;
10. launch the boulder;
11. show several travel positions;
12. hold enemy contact;
13. shatter; and
14. recover.

Every drawing must communicate one of those beats at native game size. A
beautiful frame that does not clarify the motion should not be added.

## 2. Fix character scale before generating poses

Choose these values once:

- native canvas: 96x64;
- foot baseline;
- horizontal actor anchor;
- intended standing height; and
- body region used for measurements.

Toph uses a 42-pixel standing silhouette because she is a child. Her normal
standing and spinning frames remain about 42-45 pixels tall. Crouches become
shorter because of the pose, not because the source image was rescaled.

Derive one shared reduction scale from the idle body. Never fit each complete
silhouette independently: a raised sword, cape, boulder, spell, or extended
limb would otherwise make the character shrink for one frame.

When an effect occupies one side of a source cell, measure only the actor
region. Earth Bender measures Toph on the right side, so the rising rock cannot
alter her scale or torso anchor even when it becomes the largest connected
shape.

## 3. Generate spacious high-resolution source art

Use small pose groups, such as a 2x2 sheet, instead of one dense storyboard.
Each cell then has enough resolution to survive reduction.

The prompt for every group should repeat the invariants:

- identical head diameter, torso length, limb thickness, costume, palette,
  outline, and body scale;
- one shared ground baseline;
- no cropping or labels;
- strong FE8-readable silhouettes; and
- a flat chroma background that does not appear in the character.

Image generation is reference/pose authoring, not the final conversion. Save
the generated chroma sheets under `graphics/banim/source/<animation>/` so the
inputs and their provenance remain inspectable.

## 4. Separate the actor from effects

Do not bake a projectile's size and screen position into every character
drawing. Author one stable projectile primitive and move it independently.

Earth Bender uses a reusable four-rotation boulder source. The compiler reduces
it to a consistent 22x22 indexed object. In the packed 96x64 pose:

- pixels 0-31 are reserved for the boulder or impact debris;
- pixels 32-95 contain Toph; and
- the motion script moves only the first 32-pixel OAM object.

This keeps Toph stationary while the same boulder crosses the battlefield. It
also prevents projectile scale drift and reduces the number of unique drawings
needed.

Use the same technique for arrows, spell orbs, thrown weapons, dust clouds, or
large hit effects. Reserve an OAM piece for the effect and keep it out of the
actor's scale calculation.

## 5. Reduce deterministically into FE8 art

The project compiler should perform the same operations every time:

1. remove the chroma background;
2. crop the source cell;
3. apply the shared actor scale;
4. place the actor on the fixed anchor and baseline;
5. use alpha-aware Lanczos reduction;
6. snap colors to one explicit 15-color palette plus transparent index zero;
7. close only strongly supported one-pixel leaks;
8. restore a one-pixel dark silhouette boundary;
9. insert separately reduced effect primitives;
10. pack indexed 4bpp sheets; and
11. generate the motion script and QA previews.

The indexed pose PNGs must be 96x64, use no index above 15, share one palette,
and reserve index zero for transparency. Packed sheets remain 256x64.

Normal compiler runs preserve editable native poses. A command such as
`--refresh-keyposes` is destructive by design: it replaces native poses from
the high-resolution references and should only be used intentionally.

## 6. Use timing and duplicate states deliberately

FE8 timing is expressed in 60 Hz ticks. One-tick states are easy to miss at 1x
speed, especially when several occur consecutively.

Hold anticipation, important contacts, and recovery for several ticks. Reuse a
drawing across multiple motion states when only an OAM position changes. This
is the useful form of a duplicate frame: it makes motion readable without
inventing unnecessary artwork.

Earth Bender uses sixteen unique drawings but twenty-one displayed states:

- five visible boulder travel states;
- one separate enemy-contact hold; and
- one shatter state.

The full 1x attack lasts 77 ticks, about 1.28 seconds. The travel sequence uses
three-tick positions, a four-tick contact hold, and a six-tick shatter. This is
long enough to read without making the attack feel disconnected.

Timing and annotations belong in a manifest such as
`graphics/banim/source/earth_bender/animation.json`, not scattered as magic
numbers throughout the compiler.

## 7. Calibrate actual enemy contact

Do not judge projectile contact from the packed sheet or an actor-only GIF.
Test against the Studio Soldier at FE8's real battle anchors:

| Distance | Enemy anchor | Actor anchor |
| --- | ---: | ---: |
| Close | 92 | 148 |
| Ranged | 36 | 172 |

Earth Bender's close-flight OAM offsets are `30, 24, 18, 12, 6, 0`. The ranged
offsets are `30, 8, -14, -36, -58, -80`. The final intact boulder overlaps the
Soldier at both distances. Impact debris travels slightly farther
(`-15` close, `-95` ranged) so the shatter crosses the enemy instead of
appearing beside Toph.

Those numbers are specific to this canvas and projectile placement. For a new
animation, step through the final approach in both Studio distance modes and
adjust the effect object's OAM offsets until the actual pixels overlap.

The Studio does not add an artificial hit marker. Contact must be legible from
the real projectile, debris, pose, screen shake, and sound.

## 8. Add sound only after visual timing works

Reuse comparable FE8 sounds and place them on semantic events:

- grounded step or weight shift;
- stomp/ground break;
- launch whoosh;
- impact/shatter; and
- recovery footfall when needed.

Hit preparation, HP depletion, hit commands, screen shake, and sound must align
with the authored impact state. The Studio's mute control and per-frame SFX
label make this review possible without entering a battle repeatedly.

## 9. Review in the Battle Sprite Studio

For every iteration:

1. build the standalone animation assets;
2. reload FE8 files in the Studio;
3. watch the complete attack at 1x;
4. pause and step through every state;
5. check both close and ranged distance;
6. use the white background to expose transparent holes and weak outlines;
7. confirm the actor shares the Soldier's ground line;
8. confirm effects overlap the Soldier at contact;
9. listen once with sound and once muted; and
10. inspect the palette without changing geometry.

Do not integrate the animation into a gameplay class until its scale, ground
line, timing, contact, palette, and sound are approved here.

## 10. Build and verification commands

Earth Bender's asset build is:

```sh
./.deps/venv/bin/python scripts/build_earth_bender_animation.py
```

Regenerate native poses from the high-resolution chroma sources only when that
replacement is intentional:

```sh
./.deps/venv/bin/python scripts/build_earth_bender_animation.py \
  --refresh-keyposes
```

Then verify the Studio and patch hygiene:

```sh
npm test --prefix tools/banim-studio
git diff --check
```

For a future animation, create the same structure with a new prefix:

- `graphics/banim/source/<animation>/animation.json`;
- high-resolution reference/chroma images;
- `graphics/banim/source/<animation>/poses/`;
- `scripts/build_<animation>_animation.py`;
- `graphics/banim/banim_<prefix>_sheet_*.png`;
- `graphics/banim/banim_<prefix>.agbpal`;
- `banim/banim_<prefix>_motion.s`; and
- dark, white-background, and animated previews.

## Avoid repeating the Ashen prototype problems

- Do not derive scale from the full silhouette in every pose.
- Do not let weapons, capes, rocks, or spell effects resize the actor.
- Do not ask one crowded concept sheet to provide every frame.
- Do not rely on nearest-neighbor shrinking as the entire reduction strategy.
- Do not use a one-tick chain for motion the player must understand.
- Do not show only a projectile's start and end positions.
- Do not add a Studio-only marker to disguise missing pixel contact.
- Do not allocate ROM data until the standalone animation is approved.

The target is not automatic interpolation between unrelated pictures. The
target is a small set of stable, readable drawings combined with deterministic
reduction, deliberate timing, reusable effect objects, and verified FE8 OAM
motion.
