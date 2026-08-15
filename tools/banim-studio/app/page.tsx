"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { friendlyAnimationName, sheetSort } from "./banim";
import { drawMapSpritePreview, type MapDirection } from "./map-sprite";
import {
  decodeGbaPalette,
  decodeIndexedPng,
  hexToRgb,
  rgbToHex,
  writeGbaColor,
  type IndexedPng,
} from "./png";
import {
  drawBattleSimulation,
  type BattleDistance,
  type SimulationData,
  type SimulationMode,
} from "./simulator";

type AnimationSet = {
  prefix: string;
  label: string;
  sheets: string[];
};

type PaletteEntry = {
  path: string;
  label: string;
};

type SequenceKind = "normal" | "critical" | "miss";
type Backdrop = "white" | "battlefield";

const EMPTY_PALETTE = Array.from(
  { length: 16 },
  (_, index) => [index * 16, index * 16, index * 16] as [number, number, number],
);

async function apiJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  const detail = (await response.json().catch(() => null)) as (T & { error?: string }) | null;
  if (!response.ok) throw new Error(detail?.error ?? `Could not load ${path}.`);
  return detail as T;
}

async function apiBytes(path: string) {
  const response = await fetch(`/__fe8/file?path=${encodeURIComponent(path)}`);
  if (!response.ok) {
    const detail = (await response.json().catch(() => null)) as { error?: string } | null;
    throw new Error(detail?.error ?? `Could not read ${path}.`);
  }
  return new Uint8Array(await response.arrayBuffer());
}

async function apiPng(path: string) {
  const bytes = await apiBytes(path);
  return decodeIndexedPng(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength));
}

async function apiMapPng(path: string) {
  const response = await fetch(`/__fe8/map-file?path=${encodeURIComponent(path)}`);
  if (!response.ok) throw new Error("Could not load the map sprite.");
  const bytes = new Uint8Array(await response.arrayBuffer());
  return decodeIndexedPng(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength));
}

function paletteLabel(path: string) {
  const name = path.split("/").at(-1) ?? path;
  const owner = name
    .replace(/^banim_pal_/, "")
    .replace(/^banim_/, "")
    .replace(/\.agbpal$/, "")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
  return path.startsWith("character_palette/")
    ? `${owner} — character palette`
    : `${owner} — class palette`;
}

function animationMode(
  data: SimulationData | null,
  distance: BattleDistance,
  sequence: SequenceKind,
) {
  if (!data) return null;
  const preferred =
    sequence === "miss"
      ? ["attack_miss", "attack_close"]
      : sequence === "critical"
        ? distance === "close"
          ? ["attack_close_critical", "attack_close"]
          : ["attack_range_critical", "attack_close_critical", "attack_range"]
        : distance === "close"
          ? ["attack_close"]
          : ["attack_range", "attack_close"];
  return preferred
    .map((id) => data.modes.find((mode) => mode.id === id))
    .find((mode): mode is SimulationMode => Boolean(mode)) ?? data.modes[0] ?? null;
}

function idleMode(data: SimulationData | null, distance: BattleDistance) {
  if (!data) return null;
  const ids = distance === "close" ? ["stand_close", "stand"] : ["stand_range", "stand"];
  return ids
    .map((id) => data.modes.find((mode) => mode.id === id))
    .find((mode): mode is SimulationMode => Boolean(mode)) ?? data.modes[0] ?? null;
}

function ownerPalette(prefix: string, palettes: PaletteEntry[]) {
  const matches = palettes.filter((entry) => {
    if (!entry.path.startsWith("character_palette/")) return false;
    const owner = entry.path
      .split("/").at(-1)!
      .replace(/^banim_pal_/, "")
      .replace(/\.agbpal$/, "");
    return prefix.startsWith(`banim_${owner}_`);
  });
  return matches.sort((a, b) => b.path.length - a.path.length)[0] ??
    palettes.find((entry) => entry.path === `${prefix}.agbpal`) ?? null;
}

async function decodeAnimationSheets(animation: AnimationSet, data: SimulationData) {
  const requiredNames = new Set(
    data.modes.flatMap((mode) => mode.frames.map((frame) => frame.sheetName)),
  );
  const decoded = new Map<string, IndexedPng>();
  for (const sheetName of requiredNames) {
    const suffix = sheetName.match(/_sheet_.+\.png$/)?.[0] ?? sheetName;
    const actualName = animation.sheets.find((name) => name.endsWith(suffix)) ?? sheetName;
    decoded.set(sheetName, await apiPng(actualName));
  }
  return decoded;
}

export default function Home() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const mapCanvasRef = useRef<HTMLCanvasElement>(null);
  const playingSoundsRef = useRef(new Set<HTMLAudioElement>());
  const soundCursorRef = useRef("");
  const [animations, setAnimations] = useState<AnimationSet[]>([]);
  const [palettes, setPalettes] = useState<PaletteEntry[]>([]);
  const [selectedPrefix, setSelectedPrefix] = useState("");
  const [search, setSearch] = useState("");
  const [paletteSearch, setPaletteSearch] = useState("");
  const [status, setStatus] = useState("Connecting to the local FE8 project…");

  const [animationData, setAnimationData] = useState<SimulationData | null>(null);
  const [actorSheets, setActorSheets] = useState(new Map<string, IndexedPng>());
  const [distance, setDistance] = useState<BattleDistance>("close");
  const [sequence, setSequence] = useState<SequenceKind>("normal");
  const [frameIndex, setFrameIndex] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [speed, setSpeed] = useState(1);
  const [muted, setMuted] = useState(false);
  const [soundReplayToken, setSoundReplayToken] = useState(0);
  const [backdrop, setBackdrop] = useState<Backdrop>("white");
  const [annotations, setAnnotations] = useState(true);
  const [mapSprite, setMapSprite] = useState<IndexedPng | null>(null);
  const [mapDirection, setMapDirection] = useState<MapDirection>("left");
  const [mapFrame, setMapFrame] = useState(0);
  const [mapPlaying, setMapPlaying] = useState(true);

  const [enemyData, setEnemyData] = useState<SimulationData | null>(null);
  const [enemySheets, setEnemySheets] = useState(new Map<string, IndexedPng>());
  const [enemyPalette, setEnemyPalette] = useState(EMPTY_PALETTE);

  const [selectedPalettePath, setSelectedPalettePath] = useState("");
  const [paletteBytes, setPaletteBytes] = useState<Uint8Array | null>(null);
  const [displayPalette, setDisplayPalette] = useState(EMPTY_PALETTE);
  const [paletteBank, setPaletteBank] = useState(0);
  const [selectedColor, setSelectedColor] = useState(1);
  const [paletteDirty, setPaletteDirty] = useState(false);

  const activeAnimation = useMemo(
    () => animations.find((animation) => animation.prefix === selectedPrefix) ?? null,
    [animations, selectedPrefix],
  );
  const activeMode = useMemo(
    () => animationMode(animationData, distance, sequence),
    [animationData, distance, sequence],
  );
  const activeFrame = activeMode?.frames[Math.min(frameIndex, activeMode.frames.length - 1)] ?? null;
  const activeSounds = useMemo(
    () => activeMode?.sounds.filter((sound) => sound.frameIndex === frameIndex) ?? [],
    [activeMode, frameIndex],
  );
  const enemyFrame = idleMode(enemyData, distance)?.frames[0] ?? null;
  const bankCount = Math.max(1, Math.floor((paletteBytes?.length ?? 32) / 32));

  const filteredAnimations = useMemo(() => {
    const query = search.trim().toLowerCase();
    return query
      ? animations.filter((animation) =>
          `${animation.label} ${animation.prefix}`.toLowerCase().includes(query),
        )
      : animations;
  }, [animations, search]);

  const filteredPalettes = useMemo(() => {
    const query = paletteSearch.trim().toLowerCase();
    return query
      ? palettes.filter((palette) =>
          `${palette.label} ${palette.path}`.toLowerCase().includes(query),
        )
      : palettes;
  }, [paletteSearch, palettes]);

  const loadPalette = useCallback(async (path: string, bank = 0) => {
    const bytes = await apiBytes(path);
    if (bytes.length < 32 || bytes.length % 32 !== 0) {
      throw new Error(`${path} is not a valid FE8 palette.`);
    }
    const safeBank = Math.min(bank, bytes.length / 32 - 1);
    setPaletteBytes(bytes);
    setPaletteBank(safeBank);
    setDisplayPalette(decodeGbaPalette(bytes, safeBank));
    setSelectedPalettePath(path);
    setPaletteDirty(false);
  }, []);

  const scanRepository = useCallback(async () => {
    setStatus("Loading battle animations and palettes…");
    const health = await fetch("/__fe8/health");
    if (!health.ok) throw new Error("Restart the Battle Sprite Studio launcher to reconnect it.");
    const [rootEntries, characterEntries] = await Promise.all([
      apiJson<{ kind: "file" | "directory"; name: string }[]>("/__fe8/list?path="),
      apiJson<{ kind: "file" | "directory"; name: string }[]>(
        "/__fe8/list?path=character_palette",
      ),
    ]);

    const groups = new Map<string, string[]>();
    const nextPalettes: PaletteEntry[] = [];
    for (const entry of rootEntries) {
      if (entry.kind !== "file") continue;
      const match = entry.name.match(/^(banim_.+)_sheet_.+\.png$/);
      if (match) {
        const names = groups.get(match[1]) ?? [];
        names.push(entry.name);
        groups.set(match[1], names);
      } else if (entry.name.endsWith(".agbpal")) {
        nextPalettes.push({ path: entry.name, label: paletteLabel(entry.name) });
      }
    }
    for (const entry of characterEntries) {
      if (entry.kind === "file" && entry.name.endsWith(".agbpal")) {
        const path = `character_palette/${entry.name}`;
        nextPalettes.push({ path, label: paletteLabel(path) });
      }
    }

    const nextAnimations = [...groups.entries()]
      .map(([prefix, sheets]) => ({
        prefix,
        label: friendlyAnimationName(prefix),
        sheets: sheets.sort(sheetSort),
      }))
      .sort((a, b) => a.label.localeCompare(b.label));
    nextPalettes.sort((a, b) => a.label.localeCompare(b.label));
    setAnimations(nextAnimations);
    setPalettes(nextPalettes);
    setSelectedPrefix((current) =>
      nextAnimations.some((animation) => animation.prefix === current)
        ? current
        : nextAnimations.find((animation) => animation.prefix === "banim_ashen_sw1")?.prefix ??
          nextAnimations[0]?.prefix ?? "",
    );
    setStatus(`Ready · ${nextAnimations.length} animations available`);
  }, []);

  useEffect(() => {
    void Promise.resolve()
      .then(scanRepository)
      .catch((error: Error) => setStatus(error.message));
  }, [scanRepository]);

  useEffect(() => {
    const timer = window.setTimeout(
      () => setMuted(window.localStorage.getItem("fe8-studio-muted") === "true"),
      0,
    );
    return () => window.clearTimeout(timer);
  }, []);

  useEffect(() => {
    window.localStorage.setItem("fe8-studio-muted", String(muted));
    if (!muted) return;
    playingSoundsRef.current.forEach((audio) => {
      audio.pause();
      audio.currentTime = 0;
    });
    playingSoundsRef.current.clear();
  }, [muted]);

  useEffect(() => {
    if (!activeAnimation) return;
    let cancelled = false;
    void (async () => {
      setStatus(`Loading ${activeAnimation.label}…`);
      const data = await apiJson<SimulationData>(
        `/__fe8/animation?prefix=${encodeURIComponent(activeAnimation.prefix)}`,
      );
      const sheets = await decodeAnimationSheets(activeAnimation, data);
      if (cancelled) return;
      setAnimationData(data);
      setActorSheets(sheets);
      setFrameIndex(0);
      setPlaying(true);

      const defaultPalette = ownerPalette(activeAnimation.prefix, palettes);
      if (defaultPalette) await loadPalette(defaultPalette.path);
      else {
        const embedded = sheets.values().next().value as IndexedPng | undefined;
        if (embedded) setDisplayPalette(embedded.palette.slice(0, 16));
        setSelectedPalettePath("");
        setPaletteBytes(null);
        setPaletteDirty(false);
      }
      if (!cancelled) setStatus(`${activeAnimation.label} ready for review`);
    })().catch((error: Error) => {
      if (!cancelled) setStatus(error.message);
    });
    return () => {
      cancelled = true;
    };
  }, [activeAnimation, loadPalette, palettes]);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const soldier: AnimationSet = {
        prefix: "banim_solm_sp1",
        label: "Soldier · Lance",
        sheets: ["banim_solm_sp1_sheet_0.png", "banim_solm_sp1_sheet_1.png"],
      };
      const data = await apiJson<SimulationData>(
        "/__fe8/animation?prefix=banim_solm_sp1",
      );
      const sheets = await decodeAnimationSheets(soldier, data);
      const bytes = await apiBytes("banim_solm_sp1.agbpal");
      if (cancelled) return;
      setEnemyData(data);
      setEnemySheets(sheets);
      setEnemyPalette(decodeGbaPalette(bytes));
    })().catch((error) => console.warn("Could not load the soldier dummy", error));
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    void apiMapPng("move/unit_icon_move_Unk77_sheet.png")
      .then((sheet) => {
        if (!cancelled) setMapSprite(sheet);
      })
      .catch((error) => console.warn("Could not load the Ashen Knight map sprite", error));
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!mapPlaying || activeAnimation?.prefix !== "banim_ashen_sw1") return;
    const timer = window.setInterval(() => setMapFrame((frame) => (frame + 1) % 4), 145);
    return () => window.clearInterval(timer);
  }, [activeAnimation?.prefix, mapPlaying]);

  useEffect(() => {
    if (!mapCanvasRef.current || !mapSprite) return;
    drawMapSpritePreview(mapCanvasRef.current, mapSprite, mapDirection, mapFrame);
  }, [mapDirection, mapFrame, mapSprite]);

  useEffect(() => {
    const timer = window.setTimeout(() => setFrameIndex(0), 0);
    return () => window.clearTimeout(timer);
  }, [distance, sequence, activeMode?.id]);

  useEffect(() => {
    if (!playing || !activeMode?.frames.length) return;
    const frame = activeMode.frames[frameIndex % activeMode.frames.length];
    const delay = Math.max(24, (frame.duration * 1000) / 60 / speed);
    const timer = window.setTimeout(() => {
      setFrameIndex((index) => (index + 1) % activeMode.frames.length);
    }, delay);
    return () => window.clearTimeout(timer);
  }, [activeMode, frameIndex, playing, speed]);

  useEffect(() => {
    if (!activeMode) return;
    const assets = new Set(activeMode.sounds.map((sound) => sound.asset));
    assets.forEach((asset) => {
      const audio = new Audio(asset);
      audio.preload = "auto";
      audio.load();
    });
  }, [activeMode]);

  useEffect(() => {
    if (!activeMode) return;
    const cursor = `${selectedPrefix}:${activeMode.id}:${frameIndex}:${soundReplayToken}`;
    if (soundCursorRef.current === cursor) return;
    soundCursorRef.current = cursor;
    if (muted) return;

    for (const sound of activeSounds) {
      const audio = new Audio(sound.asset);
      audio.volume = 0.82;
      playingSoundsRef.current.add(audio);
      audio.addEventListener("ended", () => playingSoundsRef.current.delete(audio), { once: true });
      void audio.play().catch(() => {
        playingSoundsRef.current.delete(audio);
      });
    }
  }, [activeMode, activeSounds, frameIndex, muted, selectedPrefix, soundReplayToken]);

  const stepFrame = useCallback((direction: -1 | 1) => {
    if (!activeMode?.frames.length) return;
    setPlaying(false);
    setFrameIndex((index) =>
      (index + direction + activeMode.frames.length) % activeMode.frames.length,
    );
  }, [activeMode]);

  useEffect(() => {
    const handleFrameKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target?.matches("input, select, textarea, button")) return;
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        stepFrame(-1);
      } else if (event.key === "ArrowRight") {
        event.preventDefault();
        stepFrame(1);
      }
    };
    window.addEventListener("keydown", handleFrameKey);
    return () => window.removeEventListener("keydown", handleFrameKey);
  }, [stepFrame]);

  useEffect(() => {
    if (!canvasRef.current || !activeFrame) return;
    drawBattleSimulation(
      canvasRef.current,
      activeFrame,
      actorSheets,
      displayPalette,
      enemyFrame,
      enemySheets,
      enemyPalette,
      { distance, backdrop, annotations },
    );
  }, [
    activeFrame,
    actorSheets,
    annotations,
    backdrop,
    displayPalette,
    distance,
    enemyFrame,
    enemyPalette,
    enemySheets,
  ]);

  const choosePaletteBank = useCallback((bank: number) => {
    if (!paletteBytes) return;
    setPaletteBank(bank);
    setDisplayPalette(decodeGbaPalette(paletteBytes, bank));
    setPaletteDirty(false);
  }, [paletteBytes]);

  const changeColor = useCallback((hex: string) => {
    setDisplayPalette((current) => {
      const next = current.slice() as [number, number, number][];
      next[selectedColor] = hexToRgb(hex);
      return next;
    });
    setPaletteDirty(true);
  }, [selectedColor]);

  const savePalette = useCallback(async () => {
    if (!paletteBytes || !selectedPalettePath) return;
    const next = paletteBytes.slice();
    displayPalette.forEach((color, index) => writeGbaColor(next, paletteBank, index, color));
    const response = await fetch(`/__fe8/file?path=${encodeURIComponent(selectedPalettePath)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/octet-stream" },
      body: next,
    });
    if (!response.ok) throw new Error("The palette could not be saved.");
    setPaletteBytes(next);
    setDisplayPalette(decodeGbaPalette(next, paletteBank));
    setPaletteDirty(false);
    setStatus(`Saved ${selectedPalettePath}`);
  }, [displayPalette, paletteBank, paletteBytes, selectedPalettePath]);

  const progress = activeMode?.frames.length
    ? ((frameIndex + 1) / activeMode.frames.length) * 100
    : 0;

  return (
    <main className="simulator-shell">
      <header className="simulator-topbar">
        <div className="brand">
          <div className="brand-mark">FE</div>
          <div>
            <h1>Battle Sprite Studio</h1>
            <p>Review complete FE8 battle animations and palettes</p>
          </div>
        </div>
        <div className="header-actions">
          <span className={`save-state ${paletteDirty ? "dirty" : ""}`}>
            {paletteDirty ? "Palette has unsaved changes" : status}
          </span>
          <button className="button secondary" onClick={() => void scanRepository()}>
            ↻ Reload FE8 files
          </button>
        </div>
      </header>

      <div className="simulator-layout">
        <aside className="animation-browser">
          <div className="panel-title">
            <span>Animation library</span>
            <strong>{animations.length || "—"}</strong>
          </div>
          <label className="search-field">
            <span>⌕</span>
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Find a character or class…"
              aria-label="Search animations"
            />
          </label>
          <div className="simple-animation-list" role="listbox" aria-label="Battle animations">
            {filteredAnimations.map((animation) => (
              <button
                key={animation.prefix}
                className={animation.prefix === selectedPrefix ? "active" : ""}
                role="option"
                aria-selected={animation.prefix === selectedPrefix}
                onClick={() => {
                  if (paletteDirty && !window.confirm("Discard the unsaved palette change?")) return;
                  setSelectedPrefix(animation.prefix);
                }}
              >
                <span className="class-token">{animation.label.slice(0, 2).toUpperCase()}</span>
                <span>
                  <strong>{animation.label}</strong>
                  <small>{animation.sheets.length} source sheets</small>
                </span>
              </button>
            ))}
          </div>
        </aside>

        <section className="review-workspace">
          <div className="review-heading">
            <div>
              <span className="eyebrow">Now reviewing</span>
              <h2>{activeAnimation?.label ?? "Loading animation…"}</h2>
            </div>
            <div className="distance-switch" aria-label="Battle distance">
              <button
                className={distance === "close" ? "active" : ""}
                onClick={() => setDistance("close")}
              >
                Close combat
              </button>
              <button
                className={distance === "range" ? "active" : ""}
                onClick={() => setDistance("range")}
              >
                Ranged distance
              </button>
            </div>
          </div>

          <div className="review-grid">
            <section className="simulation-card">
              <div className="simulation-toolbar">
                <label>
                  Motion
                  <select
                    value={sequence}
                    onChange={(event) => setSequence(event.target.value as SequenceKind)}
                  >
                    <option value="normal">Normal attack</option>
                    <option value="critical">Critical attack</option>
                    <option value="miss">Missed attack</option>
                  </select>
                </label>
                <div className="playback-controls">
                  <button
                    className="step-button"
                    onClick={() => stepFrame(-1)}
                    disabled={!activeMode?.frames.length}
                    aria-label="Previous animation frame"
                  >
                    ← Frame
                  </button>
                  <button
                    className="play-button"
                    onClick={() => setPlaying((value) => !value)}
                    aria-label={playing ? "Pause simulation" : "Play simulation"}
                  >
                    {playing ? "Ⅱ" : "▶"}
                  </button>
                  <button
                    className="step-button"
                    onClick={() => stepFrame(1)}
                    disabled={!activeMode?.frames.length}
                    aria-label="Next animation frame"
                  >
                    Frame →
                  </button>
                  <button
                    onClick={() => {
                      setFrameIndex(0);
                      setPlaying(true);
                      setSoundReplayToken((value) => value + 1);
                    }}
                  >
                    ↺ Restart
                  </button>
                  <button
                    className={`sound-button ${muted ? "muted" : ""}`}
                    onClick={() => setMuted((value) => !value)}
                    aria-label={muted ? "Turn sound effects on" : "Mute sound effects"}
                    aria-pressed={muted}
                    title={muted ? "Sound effects are muted" : "Sound effects are on"}
                  >
                    {muted ? "🔇 Muted" : "🔊 Sound"}
                  </button>
                  <label>
                    Speed
                    <select value={speed} onChange={(event) => setSpeed(Number(event.target.value))}>
                      <option value={0.5}>0.5×</option>
                      <option value={0.75}>0.75×</option>
                      <option value={1}>1×</option>
                      <option value={1.5}>1.5×</option>
                      <option value={2}>2×</option>
                    </select>
                  </label>
                </div>
              </div>

              <div className={`battle-stage ${backdrop}`}>
                <canvas ref={canvasRef} aria-label="Full battle animation simulation" />
                <div className="fighter-label enemy-label">Enemy Soldier</div>
                <div className="fighter-label actor-label">{activeAnimation?.label ?? "Character"}</div>
              </div>

              <div className="simulation-progress" aria-label="Animation progress">
                <span style={{ width: `${progress}%` }} />
              </div>
              <div className="frame-readout">
                <span>
                  Frame {activeMode?.frames.length ? frameIndex + 1 : 0} of {activeMode?.frames.length ?? 0}
                </span>
                <strong>{String(activeFrame?.oamFrame ?? "Waiting for motion data")}</strong>
                <span className={`sound-cue ${activeSounds.length ? "active" : ""}`}>
                  {activeSounds.length
                    ? `SFX · ${activeSounds.map((sound) => sound.label).join(" + ")}`
                    : "SFX · —"}
                </span>
              </div>

              <div className="view-options">
                <label>
                  <input
                    type="checkbox"
                    checked={backdrop === "white"}
                    onChange={(event) => setBackdrop(event.target.checked ? "white" : "battlefield")}
                  />
                  White inspection background
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={annotations}
                    onChange={(event) => setAnnotations(event.target.checked)}
                  />
                  Show motion annotation
                </label>
                <span>
                  FE8 anchors: {distance === "close" ? "92 ↔ 148" : "36 ↔ 172"}
                </span>
                <span>← / → steps one frame</span>
              </div>

              {activeAnimation?.prefix === "banim_ashen_sw1" && (
                <section className="map-sprite-review" aria-label="Ashen Knight map sprite preview">
                  <div className="map-sprite-heading">
                    <div>
                      <span className="eyebrow">Chapter map sprite</span>
                      <h3>One-tile movement preview</h3>
                      <p>The gold square is the single 16×16 map tile Ashen occupies.</p>
                    </div>
                    <button onClick={() => setMapPlaying((value) => !value)}>
                      {mapPlaying ? "Ⅱ Pause walk" : "▶ Play walk"}
                    </button>
                  </div>
                  <canvas ref={mapCanvasRef} aria-label="Animated Ashen Knight map sprite on one grid tile" />
                  <div className="map-direction-controls" aria-label="Map movement direction">
                    {([
                      ["left", "← Left"],
                      ["down", "↓ Down"],
                      ["up", "↑ Up"],
                      ["right", "Right →"],
                    ] as [MapDirection, string][]).map(([direction, label]) => (
                      <button
                        key={direction}
                        className={mapDirection === direction ? "active" : ""}
                        onClick={() => {
                          setMapDirection(direction);
                          setMapFrame(0);
                        }}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </section>
              )}
            </section>

            <aside className="palette-card">
              <div className="palette-heading">
                <span className="eyebrow">Live character palette</span>
                <h3>Change colors, watch the full motion</h3>
                <p>Every color change appears immediately on the simulator.</p>
              </div>

              <label className="palette-search">
                Search palettes
                <input
                  value={paletteSearch}
                  onChange={(event) => setPaletteSearch(event.target.value)}
                  placeholder="Character suffix or file name…"
                />
              </label>
              <label>
                Palette file
                <select
                  value={selectedPalettePath}
                  onChange={(event) =>
                    void loadPalette(event.target.value).catch((error: Error) => setStatus(error.message))
                  }
                >
                  {filteredPalettes.map((palette) => (
                    <option key={palette.path} value={palette.path}>{palette.label}</option>
                  ))}
                </select>
              </label>

              {bankCount > 1 && (
                <div className="bank-switch" aria-label="Palette bank">
                  {Array.from({ length: bankCount }, (_, bank) => (
                    <button
                      key={bank}
                      className={paletteBank === bank ? "active" : ""}
                      onClick={() => choosePaletteBank(bank)}
                    >
                      Bank {bank + 1}
                    </button>
                  ))}
                </div>
              )}

              <div className="palette-swatches" aria-label="Palette colors">
                {displayPalette.map((color, index) => (
                  <button
                    key={index}
                    className={selectedColor === index ? "active" : ""}
                    style={{ backgroundColor: rgbToHex(color) }}
                    onClick={() => setSelectedColor(index)}
                    aria-label={`Select palette color ${index}`}
                    title={`Index ${index}: ${rgbToHex(color)}`}
                  >
                    {index.toString(16).toUpperCase()}
                  </button>
                ))}
              </div>

              <div className="color-control">
                <input
                  type="color"
                  value={rgbToHex(displayPalette[selectedColor] ?? [0, 0, 0])}
                  onChange={(event) => changeColor(event.target.value)}
                  aria-label="Edit selected palette color"
                />
                <div>
                  <span>Color {selectedColor.toString(16).toUpperCase()}</span>
                  <strong>{rgbToHex(displayPalette[selectedColor] ?? [0, 0, 0])}</strong>
                </div>
              </div>

              <div className="palette-actions">
                <button
                  className="button primary"
                  disabled={!paletteDirty || !paletteBytes}
                  onClick={() => void savePalette().catch((error: Error) => setStatus(error.message))}
                >
                  Save palette
                </button>
                <button
                  className="button secondary"
                  disabled={!selectedPalettePath}
                  onClick={() =>
                    void loadPalette(selectedPalettePath, paletteBank).catch((error: Error) =>
                      setStatus(error.message),
                    )
                  }
                >
                  Reset colors
                </button>
              </div>
              <p className="palette-note">
                Palette-only editing keeps the sprite geometry safe. Codex can revise silhouettes,
                scale, gaps, and motion from your review notes.
              </p>
            </aside>
          </div>
        </section>
      </div>
    </main>
  );
}
