export type SimulationPiece = {
  attr0: number;
  attr1: number;
  attr2: number;
  x: number;
  y: number;
};

export type SimulationAffine = {
  pa: number;
  pb: number;
  pc: number;
  pd: number;
};

export type SimulationFrame = {
  duration: number;
  sheetName: string;
  frameNumber: number;
  oamFrame: number | string;
  pieces: SimulationPiece[];
  affines: SimulationAffine[];
};

export type SimulationSoundEvent = {
  frameIndex: number;
  id: string;
  label: string;
  asset: string;
};

export type SimulationMode = {
  id: string;
  label: string;
  frames: SimulationFrame[];
  sounds: SimulationSoundEvent[];
};

const SOUND_COMMANDS: Record<string, Omit<SimulationSoundEvent, "frameIndex">> = {
  banim_code_sound_step_heavy_quick: {
    id: "heavy-step-quick",
    label: "Quick heavy step",
    asset: "/sfx/heavy-step.wav",
  },
  banim_code_sound_hit_eliwood: {
    id: "sword-hit",
    label: "Sword impact",
    asset: "/sfx/sword-impact.wav",
  },
  banim_code_sound_hit_eliwood_promoted_durandal: {
    id: "greatsword-hit",
    label: "Heavy greatsword impact",
    asset: "/sfx/greatsword-impact.wav",
  },
  banim_code_sound_earth_impact: {
    id: "earth-impact",
    label: "Stone shatter",
    asset: "/sfx/greatsword-impact.wav",
  },
  banim_code_sound_hit_eliwood_promoted: {
    id: "promoted-sword-hit",
    label: "Promoted sword impact",
    asset: "/sfx/promoted-sword-impact.wav",
  },
  banim_code_sound_sword_swing_short: {
    id: "sword-swing",
    label: "Sword swing",
    asset: "/sfx/sword-swing.wav",
  },
  banim_code_sound_sword_swing_shorter: {
    id: "sword-swing-light",
    label: "Light sword swing",
    asset: "/sfx/sword-swing-light.wav",
  },
  banim_code_sound_sword_slash_air: {
    id: "slash-air",
    label: "Blade through air",
    asset: "/sfx/slash-air.wav",
  },
  banim_code_sound_armor_leap: {
    id: "armor-shift",
    label: "Heavy armor shift",
    asset: "/sfx/armor-shift.wav",
  },
  banim_code_sound_step_heavy: {
    id: "heavy-step",
    label: "Heavy landing step",
    asset: "/sfx/heavy-step.wav",
  },
  banim_code_sound_sword_unsheath: {
    id: "sword-unsheath",
    label: "Sword unsheathed",
    asset: "/sfx/sword-unsheath.wav",
  },
  banim_code_sound_sword_click: {
    id: "sword-click",
    label: "Sword and armor click",
    asset: "/sfx/sword-click.wav",
  },
  banim_code_sound_axe_swing_short: {
    id: "heavy-swing-short",
    label: "Short heavy-weapon swing",
    asset: "/sfx/heavy-weapon-swing.wav",
  },
  banim_code_sound_axe_swing_long: {
    id: "heavy-swing-long",
    label: "Long greatsword swing",
    asset: "/sfx/heavy-weapon-swing.wav",
  },
  banim_code_sound_weapon_stance: {
    id: "weapon-stance",
    label: "Weapon stance",
    asset: "/sfx/weapon-stance.wav",
  },
};

const MODE_LABELS: Record<string, string> = {
  attack_close: "Normal attack",
  attack_close_back: "Normal attack · return",
  attack_close_critical: "Critical attack",
  attack_close_critical_back: "Critical attack · return",
  attack_range: "Ranged attack",
  attack_range_critical: "Ranged critical",
  dodge_close: "Close dodge",
  dodge_range: "Ranged dodge",
  stand_close: "Close idle",
  stand: "Idle",
  stand_range: "Ranged idle",
  attack_miss: "Missed attack",
};

function number(value: string) {
  const clean = value.trim();
  const negative = clean.startsWith("-");
  const unsigned = negative ? clean.slice(1) : clean;
  const parsed = unsigned.toLowerCase().startsWith("0x")
    ? Number.parseInt(unsigned.slice(2), 16)
    : Number.parseInt(unsigned, 10);
  return negative ? -parsed : parsed;
}

function friendlyModeName(id: string) {
  return MODE_LABELS[id] ?? id.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function parseBanimMotion(source: string) {
  const oamFrames = new Map<string, { pieces: SimulationPiece[]; affines: SimulationAffine[] }>();
  const lines = source.split(/\r?\n/);
  let inRightOam = false;
  let currentOam: { pieces: SimulationPiece[]; affines: SimulationAffine[] } | null = null;

  for (const line of lines) {
    const section = line.match(/\.section\s+\.data\.([a-z_]+)/);
    if (section) {
      inRightOam = section[1] === "oam_r";
      currentOam = null;
      continue;
    }
    if (!inRightOam) continue;
    const frameLabel = line.match(/_oam_frame_([A-Za-z0-9_]+)_r:/);
    if (frameLabel) {
      currentOam = { pieces: [], affines: [] };
      oamFrames.set(frameLabel[1], currentOam);
      continue;
    }
    if (!currentOam) continue;
    const piece = line.match(/banim_frame_oam\s+([^,]+),\s*([^,]+),\s*([^,]+),\s*([^,]+),\s*([^,\s]+)/);
    if (piece) {
      currentOam.pieces.push({
        attr0: number(piece[1]), attr1: number(piece[2]), attr2: number(piece[3]),
        x: number(piece[4]), y: number(piece[5]),
      });
      continue;
    }
    const affine = line.match(/banim_frame_affine\s+([^,]+),\s*([^,]+),\s*([^,]+),\s*([^,]+),/);
    if (affine) {
      currentOam.affines.push({
        pa: number(affine[1]), pb: number(affine[2]), pc: number(affine[3]), pd: number(affine[4]),
      });
    }
  }

  const modes: SimulationMode[] = [];
  let currentMode: SimulationMode | null = null;
  for (const line of lines) {
    const modeLabel = line.match(/_mode_([a-z0-9_]+):/);
    if (modeLabel) {
      currentMode = { id: modeLabel[1], label: friendlyModeName(modeLabel[1]), frames: [], sounds: [] };
      modes.push(currentMode);
      continue;
    }
    if (!currentMode) continue;
    const sound = line.match(/^\s*(banim_code_sound_[A-Za-z0-9_]+)/)?.[1];
    if (sound && SOUND_COMMANDS[sound]) {
      currentMode.sounds.push({ ...SOUND_COMMANDS[sound], frameIndex: currentMode.frames.length });
      continue;
    }
    const frame = line.match(/banim_code_frame\s+([^,]+),\s*([A-Za-z0-9_]+),\s*([^,]+),\s*[A-Za-z0-9_]*_oam_frame_([A-Za-z0-9_]+)_r/);
    if (!frame) continue;
    const oamFrame = frame[4];
    const oam = oamFrames.get(oamFrame);
    if (!oam) continue;
    currentMode.frames.push({
      duration: Math.max(1, number(frame[1])), sheetName: `${frame[2]}.png`,
      frameNumber: number(frame[3]), oamFrame, pieces: oam.pieces, affines: oam.affines,
    });
  }
  return modes.filter((mode) => mode.frames.length).map((mode) => ({
    ...mode,
    sounds: mode.sounds.map((sound) => ({
      ...sound,
      frameIndex: Math.min(sound.frameIndex, mode.frames.length - 1),
    })),
  }));
}
