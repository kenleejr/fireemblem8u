# Ashen Knight map sprite

The Ashen Knight owns the formerly unused class slot `0x77` and standing-map
sprite slot `0x66`. It does not replace Mercenary, Archer, or any other class.

## Editable source

- Concept grid: `graphics/unit_icon/source/ashen_knight_map_sprite_reference.png`
- Enlarged QA preview: `graphics/unit_icon/source/ashen_knight_map_sprite_preview.png`
- Conversion script: `scripts/build_ashen_knight_map_sprite.py`

The concept grid is four columns by three rows. Columns are front, left, right,
and back. Rows are idle, step A, and step B. The conversion script removes the
green background and gives the unit a 16x16 logical footprint with a 16x20
visible silhouette. The extra four pixels rise above the occupied tile, like
FE8's native tall infantry, rather than consuming another map square. It uses
seven shared-palette colors: a neutral metallic ramp plus restrained
bronze/ivory highlights for the scorched armor seams. The script writes:

- `graphics/unit_icon/wait/unit_icon_wait_Unk77_sheet.png`: three 16x32 standing frames
- `graphics/unit_icon/move/unit_icon_move_Unk77_sheet.png`: fifteen movement frames

Run `.deps/venv/bin/python3 scripts/build_ashen_knight_map_sprite.py`, then
rebuild the ROM. The regular build regenerates the `.4bpp` and compressed
`.4bpp.lz` files consumed by the game.

## Image-generation brief

> Using the attached Ashen Knight concept art as the design reference, create
> a clean 4-column by 3-row pixel-art map-sprite reference sheet for a GBA-era
> tactical RPG. Use a flat chroma-green background and no labels. Columns are
> front, left profile, right profile, and back. Rows are idle, walk step A, and
> walk step B. Preserve the horned blackened plate armor, ember-red torn cape,
> and oversized greatsword. Keep every pose at consistent scale and baseline,
> with crisp nearest-neighbor pixel edges and generous separation between cells.

## Chapter 1 arrival

Ashen is not in the initial Chapter 1 roster. The existing Turn 2 ally event
loads `UnitDef_Event_Ch1AshenArrival`, which enters from `(0, 9)` and walks to
`(1, 9)`. The character is displayed as `????`, speaks on arrival, and remains
a green NPC with a character-specific all-target AI rule. The stock attack and
move-towards-enemy scripts therefore consider both player and enemy units,
without displaying a Berserk status effect. He arrives as a level 20 Ashen
Knight with the Greatsword equipped.
