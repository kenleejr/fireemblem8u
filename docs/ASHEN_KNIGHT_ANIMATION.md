# Ashen Knight key-pose animation workflow

Ashen is the first original battle animation in this project that treats
recognizable poses as source art instead of treating FE8's packed sheets as a
storyboard.

## Design model

The normal attack is authored as eleven source drawings:

1. `idle`
2. `ready`
3. `step`
4. `windup`
5. `overhead`
6. `downswing`
7. `impact`
8. `rise`
9. `follow_through`
10. `settle`
11. `recover`

Timing lives in
`graphics/banim/source/ashen_knight/animation.json`. Holding, repeating, and
quickly advancing those drawings creates anticipation, impact, hit pause, and
recovery without redrawing a full sprite for every game tick.

## Editable source

The source poses are indexed 96x64 PNGs under
`graphics/banim/source/ashen_knight/poses/`. Every file shares the same
16-entry palette and uses index zero for transparency. The wider canvas lets
the greatsword and trailing cape keep their silhouette without shrinking the
armored body to fit a conventional 64x64 box.

The checked-in concept and generated chroma references live one directory
above the poses. They are provenance/reference assets, not files the ROM
loads.

Do not use `--refresh-keyposes` after hand-editing the pose PNGs: that option
intentionally replaces all seven editable files from the generated reference.

## Build the animation assets

From the repository root:

```sh
./.deps/venv/bin/python scripts/build_ashen_knight_animation.py
```

The normal command preserves the editable poses and regenerates:

- six `graphics/banim/banim_ashen_sw1_sheet_*.png` packed sheets;
- `banim/banim_ashen_sw1_motion.s` with both facing directions;
- `graphics/banim/character_palette/banim_pal_ashen.agbpal`;
- `preview/ashen_knight_keyposes.png`; and
- `preview/ashen_knight_white_qa.png`, which exposes transparent leaks; and
- `preview/ashen_knight_attack.gif`.

To recreate the initial poses from the ImageGen reference exactly once:

```sh
./.deps/venv/bin/python scripts/build_ashen_knight_animation.py \
  --refresh-keyposes
```

## FE8 packing and OAM

Each FE8 sheet remains 256x64, indexed, and 4bpp. Two 96x64 poses are stored
at x=0 and x=128. A frame is displayed as three adjacent 32x64 hardware
objects. The left-side OAM reverses the object order and flips each object, so
the same source pose works on both sides of the battle screen.

The timing manifest gives each displayed state an integer horizontal offset.
The compiler expands those offsets into OAM positions: Ashen advances 34
pixels toward the opponent for impact, then returns during settle and recover.
The offset is mirrored automatically for the other side of the battlefield.
Several states can reuse one drawing at different offsets, producing smooth
movement without duplicating packed art.

Ashen's OAM pieces use y=-45. With the authored pose baseline at y=61, this
places his feet on the same FE8 battle ground line as stock classes rather than
leaving the custom animation eleven pixels above the opponent.

The source references were generated on several canvases, so fitting every
whole silhouette independently made weapon-heavy poses appear to shrink. The
compiler now applies named, baseline-anchored corrections to the overhead,
downswing, and follow-through poses. The blade may crop at an extreme pose so
the armored body keeps its apparent scale. Before packing, small enclosed holes,
diagonal leaks, and short one-to-three-pixel transparency cracks are repaired;
large intentional spaces between the body, limbs, cape, and weapon remain.

The motion script supplies all twelve FE8 modes. Normal and critical attacks
share the same pose sequence but use different hit commands. Miss, dodge,
stand, and ranged fallbacks are valid and terminate safely. Ashen currently
uses the same greatsword sequence even if an axe is equipped; add a separately
routed axe animation before giving him an axe in a chapter inventory.

## Sound design

Ashen uses existing FE8 effects selected from comparable heavy classes and
weapons: the General's armored shift at the first committed step, the long axe
swing as a weightier greatsword whoosh, the promoted/Durandal impact at
contact, and the heaviest human footstep during recovery.

The Battle Sprite Studio reads sound commands from motion scripts, labels each
cue on the exact frame where it fires, and previews the corresponding FE8
sample. Its mute preference is kept locally in the browser.

## Runtime routing

Ashen is character ID `0x30`, portrait `0xB0`, and uses the new
`CLASS_ASHEN_KNIGHT` class in the formerly empty class slot `0x77`. Its class
record defines the Ashen Knight name and description, heavy bases and caps,
five movement, sword/axe ranks, and promoted-class behavior. It currently
reuses the Hero standing map sprite and movement tables, but its class data
and battle animation are independent. `GetCustomBattleAnimation()` in
`src/banim-ekrmain.c` routes Ashen to the original key-pose animation.

The Battle Sprite Studio lists this asset as **Ashen Knight · Sword**. Its
motion uses named OAM poses (`idle`, `ready`, and so on); the studio parser
supports those names instead of falling back to an unrelated numeric motion.
The Studio plays the full sequence against a Soldier at the engine's close and
ranged anchors. Palette edits are previewed live, while pose and silhouette
changes remain in this reproducible compiler workflow.

When another original character is added, copy this architecture rather than
copying the generated Ashen art: editable key poses, a timing manifest, an
asset compiler, character-only routing, a native-size preview, and a complete
ROM build.
