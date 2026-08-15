# Local FE8 development guide

This checkout is the Apple Silicon development copy of
`laqieer/fireemblem8u`. Work on the local `mod/main` branch and do not push or
publish unless the user explicitly asks.

## Verified baseline

- Upstream commit: `7b47dec8da6ff7c2ff9aad2bfa9bf40cc8b07b90`
- `mgfembp` submodule: `c87e74dcd6c8878b809e013cd8ff0c52baa75332`
- Vanilla ROM SHA-1: `c25b145e37456171ada4b0d440bf88a19f4d509f`
- Vanilla ROM size: 16,777,216 bytes
- ROM identity: `FIREEMBLEM2E` / `BE8E01` / revision 0
- No `baserom.gba` is required or present.
- mGBA 0.10.5 is installed at `/Applications/mGBA.app`.

The vanilla build, checksum, mGBA title/new-game flow, 60 FPS rendering, and
save-file creation were verified on this Mac.

## Repository rules

- Never commit or distribute a ROM, save, save state, ELF, map, object, or
  toolchain output. The existing `.gitignore` covers `.deps/`, `*.gba`,
  `*.sav`, `*.elf`, `*.map`, `*.o`, and `*.dSYM/`.
- Do not add an original Nintendo ROM to the repository.
- Preserve the clean upstream commit above as the known-good reference.
- Edit source inputs, not generated files. In particular:
  - edit `src/data/chapter_settings.json`, not generated
    `src/data/chapter_settings.h`;
  - edit `texts/texts.txt` and `texts/textdefs.txt`, not generated
    `src/msg_data.c` or `include/constants/msg.h`;
  - edit map `.mar` files and map-change JSON, not generated `.bin`, `.lz`, or
    `.inc` files.
- Before and after each gameplay change, inspect `git diff` and
  `git status --short`.
- See `docs/LOCAL_SOURCE_MAP.md` before changing gameplay data.
- See `docs/CUSTOM_CHARACTER_WORKFLOW.md` when adding another playable
  character or portrait.
- See `docs/ASHEN_KNIGHT_ANIMATION.md` when creating an original key-pose
  battle animation rather than modifying a packed class sheet.
- See `docs/EARTH_BENDER_ANIMATION.md` for the newer fixed-anchor,
  palette-aware high-resolution reduction workflow.
- See `docs/CUSTOM_BATTLE_ANIMATION_WORKFLOW.md` before building another
  original animation. It captures the reusable Earth Bender process: stable
  scale, separate effects, OAM travel, timing holds, and Studio contact QA.
- Use `tools/banim-studio/start-studio.command` for hand-editing indexed battle
  sheets and character palettes without changing their FE8 file format.

## Known-good native environment

- Homebrew `arm-none-eabi-gcc` 16.1.0
- Homebrew `libpng` 1.6.58
- Homebrew `pkgconf` 2.4.3
- `.deps/venv`: Python 3.11 with NumPy 2.4.6 and Pillow 12.3.0
- Main `pret/agbcc`: commit
  `da598c1d918402c42c0c0d7128ba14567f3175e9`
- Nested `StanHash/agbcc` (`tpcs_frame`): commit
  `63b22f3eb8a8051af30bd80c4795b355e439e7ef`

The ARM compiler, binutils, agbcc binaries, helper tools, and Python runtime
were verified as native `arm64` (the Python executable is universal and runs
the arm64 slice).

## Recreate the local dependencies

Run these from the repository root:

```sh
brew install arm-none-eabi-gcc libpng pkg-config python@3.11

python3.11 -m venv .deps/venv
.deps/venv/bin/python -m pip install numpy==2.4.6 pillow==12.3.0

git clone https://github.com/pret/agbcc.git .deps/agbcc
git -C .deps/agbcc checkout da598c1d918402c42c0c0d7128ba14567f3175e9
FE8_ROOT="$(pwd)"
(cd .deps/agbcc && ./build.sh && ./install.sh "$FE8_ROOT")

git clone --branch tpcs_frame --single-branch \
  https://github.com/StanHash/agbcc.git .deps/mgfembp-agbcc
git -C .deps/mgfembp-agbcc checkout \
  63b22f3eb8a8051af30bd80c4795b355e439e7ef
(cd .deps/mgfembp-agbcc && \
  CC=clang CXX=clang++ ./build.sh && \
  ./install.sh "$FE8_ROOT/mgfembp")

mkdir -p .deps/bin
ln -sf /opt/homebrew/bin/arm-none-eabi-cpp .deps/bin/cpp
./build_tools.sh
```

The local `cpp` shim is required because the top-level Makefile explicitly
invokes `cpp` for the `mgfembp` sub-build, while `/usr/bin/cpp` on current
macOS is an incompatible Apple toolchain shim.

## Build commands

Use macOS's processor-count command, not Linux-only `nproc`:

```sh
FE8_ROOT="$(pwd)"
FE8_JOBS="$(sysctl -n hw.logicalcpu)"

env PATH="$FE8_ROOT/.deps/bin:$PATH" \
make -j"$FE8_JOBS" \
  PYTHON="$FE8_ROOT/.deps/venv/bin/python" \
  FETSATOOL="$FE8_ROOT/.deps/venv/bin/python scripts/gfxtools/tsa_generator.py" \
  TMAP2TSA="$FE8_ROOT/.deps/venv/bin/python scripts/tmap2tsa.py" \
  MARTOMAP="$FE8_ROOT/.deps/venv/bin/python scripts/mar_to_map.py" \
  compare
```

`compare` is the clean-baseline validation target. It must print:

```text
fireemblem8.gba: OK
```

The equivalent explicit checksum check is:

```sh
shasum fireemblem8.gba
```

For a modified ROM, build the ROM target directly so the expected vanilla
checksum does not intentionally fail:

```sh
FE8_ROOT="$(pwd)"
FE8_JOBS="$(sysctl -n hw.logicalcpu)"

env PATH="$FE8_ROOT/.deps/bin:$PATH" \
make -j"$FE8_JOBS" \
  PYTHON="$FE8_ROOT/.deps/venv/bin/python" \
  FETSATOOL="$FE8_ROOT/.deps/venv/bin/python scripts/gfxtools/tsa_generator.py" \
  TMAP2TSA="$FE8_ROOT/.deps/venv/bin/python scripts/tmap2tsa.py" \
  MARTOMAP="$FE8_ROOT/.deps/venv/bin/python scripts/mar_to_map.py" \
  fireemblem8.gba
```

Prefer incremental builds. `make clean_fast` preserves the very slow battle
animation compression outputs; use a full `make clean` only when necessary.

## Launch and validate

```sh
FE8_ROOT="$(pwd)"
open -a mGBA "$FE8_ROOT/fireemblem8.gba"
```

For every gameplay iteration:

1. Review the source diff.
2. Build `fireemblem8.gba`.
3. Confirm the ROM loads in mGBA without warnings.
4. Play the affected chapter from a fresh save when initialization data
   changed.
5. Check graphics, input, audio, victory/failure conditions, reinforcements,
   dialogue, and save creation.
6. Confirm `git status --short` lists only intentional source/documentation
   changes.

If the project is shared later, distribute a patch such as BPS or UPS, never
the generated ROM.
