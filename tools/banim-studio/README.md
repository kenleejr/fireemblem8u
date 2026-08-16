# FE8 Battle Sprite Studio

A local browser-based full-motion reviewer and palette editor for the battle
animations in this `fireemblem8u` checkout.

## Start

From the repository root:

```sh
./tools/banim-studio/start-studio.command
```

Then open <http://localhost:3000>. The studio connects to this checkout
automatically, so there is no folder to select. Use **Reload FE8 files** if
files change outside the studio.

The studio works in Codex's built-in browser as well as Chrome or Edge. Its
small local helper reads and saves only supported files inside
`graphics/banim/`; the files never leave the Mac.

## Review workflow

- Every `graphics/banim/banim_*_sheet_*.png` is discovered automatically.
- Selecting an animation immediately plays its full FE8 motion against a
  Soldier dummy; there is no packed-sheet or per-pixel editing mode.
- **Close combat** uses FE8's native x=92/148 anchors. **Ranged distance** uses
  x=36/172, matching the engine constants instead of an estimated layout.
- Normal, critical, and missed attacks can be replayed at several speeds.
- Ashen Knight's review includes a one-tile map-sprite simulator with animated
  left, right, up, and down movement, so map scale and facing can be checked
  without launching the ROM.
- The white inspection background exposes accidental transparent gaps. The
  battlefield background shows a more game-like presentation.
- Base and character palettes can be searched, switched by bank, recolored,
  previewed live over the entire animation, and saved without changing sprite
  geometry.
- Five-bank character palettes in
  `graphics/banim/character_palette/*.agbpal` can be edited one faction bank at
  a time.

The custom library currently includes **Nick — Mercenary · Sword**, reset to
an exact stock Mercenary starting point, and **Ashen Knight · Sword**, which
uses Ashen's own named key-pose motion rather than an existing class timeline.
It also includes the standalone **Earth Bender · Stomp & Spin Rock Kick**
prototype: sixteen drawings with independent stone flight and shatter frames.
The standalone **Air Bender · Air Spiral** animation uses the same fixed-anchor
compiler and appears beside Earth Bender for close-range timing and contact QA.

Sprite shapes, poses, timing, and transparency are revised through the source
asset/compiler workflow and then reviewed here. See
`../../docs/ASHEN_KNIGHT_ANIMATION.md` for the first example.
The newer fixed-anchor, palette-aware downsampling workflow is documented in
`../../docs/EARTH_BENDER_ANIMATION.md`.

## Safety

Use a character-specific palette for recruits. Saving over a generic base
animation palette intentionally changes every unit that uses that asset. Review
`git diff` after each design session.
