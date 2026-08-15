# FE8 source map and Eirika walkthrough

This map describes the source-complete `laqieer/fireemblem8u` layout at commit
`7b47dec8da6ff7c2ff9aad2bfa9bf40cc8b07b90`. Generated binary files are build
outputs; change the source files named below.

## Eirika: one complete data chain

### Identity and personal data

`include/constants/characters.h` assigns
`CHARACTER_EIRIKA = 0x01`. That identifier indexes
`gCharacterData` in `src/data_characters.c`.

Eirika's character record supplies:

- name text `0x212` and description text `0x26E`;
- default class `CLASS_EIRIKA_LORD`;
- portrait ID `0x02`;
- level 1, Light affinity, female attribute, support data, and visit group;
- personal base offsets of zero for HP, power, skill, speed, defense, and
  resistance, plus 5 luck and 0 constitution;
- personal sword rank E;
- natural level-up growths of 70% HP, 40% power, 60% skill, 60% speed,
  30% defense, 30% resistance, and 60% luck.

The corresponding text entries are `MSG_212` and `MSG_26E` in
`texts/texts.txt`.

### Class data and displayed level-1 stats

`include/constants/classes.h` assigns `CLASS_EIRIKA_LORD = 0x02`.
`src/data_classes.c` defines that class with:

- bases: 16 HP, 4 power, 8 skill, 9 speed, 3 defense, 1 resistance,
  5 constitution, and 5 movement;
- caps of 60 HP and 20 in the six main combat stats;
- sword rank E and `AnimConf_1`;
- promotion to `CLASS_EIRIKA_MASTER_LORD`;
- Lord and personal weapon-lock attributes;
- normal, rain, and snow movement-cost tables.

`UnitLoadStatsFromChracter` in `src/bmunit.c` proves that initial HP, power,
skill, speed, defense, and resistance are:

```text
personal base offset + class base
```

Luck comes directly from the character record. Constitution is the character
base plus class base plus any runtime constitution bonus. Weapon ranks begin
with class ranks, but a nonzero personal rank overrides the class rank.

Therefore Eirika's initial displayed stats are 16 HP, 4 power, 8 skill,
9 speed, 3 defense, 1 resistance, 5 luck, 5 constitution, 5 movement, and
E swords.

Natural player level-ups use the personal growths in
`src/data_characters.c` (`src/bmbattle.c`). Class growth fields in
`src/data_classes.c` are used by autoleveling and enemy/NPC generation
(`src/bmunit.c`).

### Prologue placement, faction, inventory, and movement

`src/events/prologue-eventinfo.h` binds the Prologue chapter to
`UnitDef_Event_PrologueAlly`, its turn/misc/tutorial event lists, traps, and
beginning/ending scenes.

`src/events/prologue-eventudefs.h` gives Eirika's playable Prologue definition:

- character `CHARACTER_EIRIKA`;
- class `CLASS_EIRIKA_LORD`;
- blue/player faction;
- level 1;
- initial definition position `(8, 5)`;
- one REDA movement step to `(9, 5)`;
- starting inventory containing one Vulnerary.

The same file contains separate cutscene-only Eirika definitions for the
Renais throne room and escape scene. A character can therefore appear several
times in event-unit arrays without creating several persistent playable
characters.

`src/events/prologue-eventscript.h` loads the playable ally array, runs the
opening movements and dialogue, and then grants the Rapier with:

```c
SVAL(EVT_SLOT_3, ITEM_SWORD_RAPIER)
GIVEITEMTO(CHARACTER_EIRIKA)
```

The Rapier is not in her initial unit-definition inventory. Its stats and
Eirika-specific lock are in `src/data_items.c`; its identifier is
`ITEM_SWORD_RAPIER` in `include/constants/items.h`.

The Prologue objective is registered in
`src/events/prologue-eventinfo.h` as `DefeatBoss`, with
`CauseGameOverIfLordDies`. Turn events, O'Neill's behavior, tutorials, and the
ending scene are also connected there.

### Map, dialogue, and portrait

- The Prologue chapter ID is `CHAPTER_L_PROLOGUE` in
  `include/constants/chapters.h`.
- Chapter settings come from `src/data/chapter_settings.json`; the first `L00`
  record selects asset IDs for the Prologue map and events. Do not edit its
  generated `.h` file.
- `src/data/data_8B363C.c` maps those numeric asset IDs to `PrologueMap`,
  `PrologueMapChanges`, and `PrologueEvents`.
- The editable map layout is `graphics/map/layout/PrologueMap.mar`
  (15 by 10, also described by `PrologueMap.json`). Map changes are under
  `src/data/map/change/`.
- Prologue dialogue uses message IDs such as `0x90D`, `0x90E`, and `0x90F` in
  `src/events/prologue-eventscript.h`. Edit the matching `MSG_90D`,
  `MSG_90E`, and `MSG_90F` blocks in `texts/texts.txt`.
- `texts/textdefs.txt` maps `[FID_Eirika]` to portrait ID `0x02`.
- `src/portrait_data.c` connects that portrait slot to Eirika's tileset,
  chibi, palette, mouth frames, coordinates, and blink mode.
- Raw portrait assets live under `graphics/portrait/portrait_Eirika_*`.
  `src/data/data_portrait.c` includes the built graphics, and
  `include/portrait_pointer.h` declares their symbols.

## Repository source map

| Area | Primary source locations | What changes there |
| --- | --- | --- |
| Identifiers | `include/constants/characters.h`, `classes.h`, `items.h`, `chapters.h` | Stable IDs used across data, events, text, and engine code |
| Characters | `src/data_characters.c`, `src/data_supports.c` | Personal bases, growths, default class, portrait, affinity, ranks, attributes, supports |
| Classes | `src/data_classes.c`, `graphics/unit_icon/` | Class bases/caps, movement, weapon access, promotion, attributes, map sprites, battle-animation configuration |
| Items | `src/data_items.c`, `src/data_itembonus.c`, `include/constants/items.h` | Might, hit, weight, uses, range, rank, price, effectiveness, locks, stat bonuses |
| Chapter settings | `src/data/chapter_settings.json`, `src/data/data_8B363C.c` | Map/event asset selection, weather, music, camera, preparation screen, difficulty adjustments |
| Chapter events | `src/events/*-eventinfo.h`, `*-eventscript.h`, `*-eventudefs.h`, `*-tutorials.h`, `*-wm.h` | Objectives, turn/location/talk events, cutscenes, shops, recruitments, reinforcements, units, AI, inventory, world map |
| Event aggregation | `src/events_info.c`, `src/events_script.c`, `src/events_udefs.c` | Includes chapter-local event definitions into compiled data |
| Maps | `graphics/map/layout/*.mar`, `src/data/map/change/*.json`, map object/palette animation JSON | Terrain layout, destructible/changed tiles, animated map assets |
| Dialogue and labels | `texts/texts.txt`, `texts/textdefs.txt` | Names, descriptions, dialogue, control codes, face aliases; build generates `src/msg_data.c` and `include/constants/msg.h` |
| Portraits | `graphics/portrait/`, `src/portrait_data.c`, `src/data/data_portrait.c`, `include/portrait_pointer.h` | Full face, chibi, mouth frames, palette, coordinates, blink mode, portrait table slot |
| Battle animations | `src/data_banimconf.c`, `banim/`, `graphics/banim/`, `include/constants/banims.h` | Class/weapon-to-animation mapping, motion/OAM scripts, frame sheets, palettes, spell effects |
| Combat engine | `src/bmbattle.c`, `src/bmitem.c`, `src/bmunit.c` | Attack, defense, speed, hit, avoid, crit, effectiveness, follow-ups, unit stat access |
| Enemy AI | `src/cp_*.c`, unit-definition `.ai` fields, event scripts | Targeting/scoring logic and per-unit AI modes |
| Core event engine | `src/event*.c`, `include/event*.h`, `include/EA_Standard_Library/` | Event commands, triggers, flags, map changes, scripted battles |

## Where the next common edits go

- Character stat or growth tweak: the character's record in
  `src/data_characters.c`; change the class record only when every unit of that
  class should be affected.
- Item rebalance: the item record in `src/data_items.c`; inspect effectiveness,
  bonus, use-effect, and lock tables when changing special behavior.
- Enemy placement or reinforcement: the chapter's `*-eventudefs.h` unit/REDA
  array and the loading/turn trigger in `*-eventscript.h` or
  `*-eventinfo.h`.
- Dialogue edit: the message block in `texts/texts.txt`, located from the
  message ID used by the event or data record.
- New portrait: add the graphics set under `graphics/portrait/`, add its
  declarations/inclusions and `portrait_data` entry, then use the new portrait
  ID in the character record and any needed `FID_` alias.
- New recruitable character: reserve a character ID, add personal data and
  portrait/text, create a blue unit definition, add a talk/turn/location
  recruitment event, and validate persistence, inventory, supports, death/game
  over behavior, ending data, and every route where the character can appear.

## Safe iteration loop

1. Make one cohesive source change.
2. Build the explicit `fireemblem8.gba` target.
3. Review `git diff` and ensure generated artifacts remain ignored.
4. Launch the ROM in mGBA and test from a fresh save when unit initialization,
   chapter setup, or recruitment data changed.
5. Record what was tested before beginning the next change.
