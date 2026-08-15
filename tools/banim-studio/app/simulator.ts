import type { IndexedPng } from "./png";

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

export type SimulationMode = {
  id: string;
  label: string;
  frames: SimulationFrame[];
  sounds: SimulationSoundEvent[];
};

export type SimulationSoundEvent = {
  frameIndex: number;
  id: string;
  label: string;
  asset: string;
};

export type SimulationData = {
  prefix: string;
  sourcePrefix: string;
  modes: SimulationMode[];
};

export type BattleDistance = "close" | "range";

export type BattleSimulationOptions = {
  distance: BattleDistance;
  backdrop: "white" | "battlefield";
  annotations?: boolean;
};

// These are the engine's actual FE8 battle positions from BanimTypesPosLeft
// and BanimTypesPosRight. Keeping them here makes contact and ranged spacing
// match the game instead of merely looking plausible in the editor.
export const FE8_BATTLE_ANCHORS = {
  close: { enemyX: 0x5c, actorX: 0x94 },
  range: { enemyX: 0x44 - 0x20, actorX: 0xac },
} as const;

const OBJECT_SIZES = [
  [[8, 8], [16, 16], [32, 32], [64, 64]],
  [[16, 8], [32, 8], [32, 16], [64, 32]],
  [[8, 16], [8, 32], [16, 32], [32, 64]],
] as const;

export type FrameEditorViewport = {
  x: number;
  y: number;
  width: number;
  height: number;
};

const DEFAULT_FRAME_EDITOR_VIEWPORT: FrameEditorViewport = {
  x: 134,
  y: 68,
  width: 80,
  height: 72,
};

export type SimulationPixelTarget = {
  pieceIndex: number;
  tile: number;
  sourceX: number;
  sourceY: number;
  paletteIndex: number;
};

export function objectSize(piece: SimulationPiece) {
  const shape = (piece.attr0 >>> 14) & 3;
  const size = (piece.attr1 >>> 14) & 3;
  return OBJECT_SIZES[shape]?.[size] ?? [8, 8];
}

export function getFrameEditorViewport(
  frames: SimulationFrame[],
  sheets: Map<string, IndexedPng>,
): FrameEditorViewport {
  let minX = Number.POSITIVE_INFINITY;
  let minY = Number.POSITIVE_INFINITY;
  let maxX = Number.NEGATIVE_INFINITY;
  let maxY = Number.NEGATIVE_INFINITY;

  const include = (x: number, y: number) => {
    minX = Math.min(minX, x);
    minY = Math.min(minY, y);
    maxX = Math.max(maxX, x + 1);
    maxY = Math.max(maxY, y + 1);
  };

  for (const frame of frames) {
    const sheet = sheets.get(frame.sheetName);
    if (!sheet) continue;
    for (const piece of frame.pieces) {
      const [width, height] = objectSize(piece);
      const affineEnabled = (piece.attr0 & 0x100) !== 0;
      const flipX = !affineEnabled && (piece.attr1 & 0x1000) !== 0;
      const flipY = !affineEnabled && (piece.attr1 & 0x2000) !== 0;
      const matrixIndex = (piece.attr1 >>> 9) & 0x1f;
      const matrix = frame.affines[Math.min(matrixIndex, frame.affines.length - 1)];

      for (let localY = 0; localY < height; localY += 1) {
        for (let localX = 0; localX < width; localX += 1) {
          const source = sourcePointForLocalPixel(piece, localX, localY);
          if (
            source.x >= sheet.width ||
            source.y >= sheet.height ||
            sheet.pixels[source.y * sheet.width + source.x] === 0
          ) continue;

          if (affineEnabled && matrix) {
            const dx = localX + 0.5 - width / 2;
            const dy = localY + 0.5 - height / 2;
            include(
              Math.floor(174 + piece.x + width / 2 + (matrix.pa * dx + matrix.pb * dy) / 256),
              Math.floor(124 + piece.y + height / 2 + (matrix.pc * dx + matrix.pd * dy) / 256),
            );
          } else {
            include(
              174 + piece.x + (flipX ? width - 1 - localX : localX),
              124 + piece.y + (flipY ? height - 1 - localY : localY),
            );
          }
        }
      }
    }
  }

  if (!Number.isFinite(minX)) return DEFAULT_FRAME_EDITOR_VIEWPORT;
  const padding = 6;
  const x = Math.floor((minX - padding) / 8) * 8;
  const y = Math.floor((minY - padding) / 8) * 8;
  const width = Math.max(48, Math.ceil((maxX + padding - x) / 8) * 8);
  const height = Math.max(48, Math.ceil((maxY + padding - y) / 8) * 8);
  return { x, y, width, height };
}

function sourcePointForLocalPixel(
  piece: SimulationPiece,
  localX: number,
  localY: number,
) {
  const [width, height] = objectSize(piece);
  const affineEnabled = (piece.attr0 & 0x100) !== 0;
  let x = localX;
  let y = localY;
  if (!affineEnabled) {
    if (piece.attr1 & 0x1000) x = width - 1 - x;
    if (piece.attr1 & 0x2000) y = height - 1 - y;
  }
  const firstTile = piece.attr2 & 0x3ff;
  const tile = firstTile + Math.floor(x / 8) + Math.floor(y / 8) * 32;
  return {
    x: (tile % 32) * 8 + (x % 8),
    y: Math.floor(tile / 32) * 8 + (y % 8),
  };
}

function localPixelForScreenPoint(
  piece: SimulationPiece,
  affines: SimulationAffine[],
  screenX: number,
  screenY: number,
) {
  const [width, height] = objectSize(piece);
  const affineEnabled = (piece.attr0 & 0x100) !== 0;
  let localX: number;
  let localY: number;

  if (affineEnabled && affines.length) {
    const matrixIndex = (piece.attr1 >>> 9) & 0x1f;
    const matrix = affines[Math.min(matrixIndex, affines.length - 1)] ?? affines[0];
    const a = matrix.pa / 256;
    const b = matrix.pc / 256;
    const c = matrix.pb / 256;
    const d = matrix.pd / 256;
    const determinant = a * d - b * c;
    if (Math.abs(determinant) < 0.0001) return null;
    const dx = screenX + 0.5 - (174 + piece.x + width / 2);
    const dy = screenY + 0.5 - (124 + piece.y + height / 2);
    localX = Math.floor((d * dx - c * dy) / determinant + width / 2);
    localY = Math.floor((-b * dx + a * dy) / determinant + height / 2);
  } else {
    localX = Math.floor(screenX - (174 + piece.x));
    localY = Math.floor(screenY - (124 + piece.y));
  }

  if (localX < 0 || localY < 0 || localX >= width || localY >= height) return null;
  return { x: localX, y: localY };
}

export function getSimulationPixelTargets(
  frame: SimulationFrame,
  sheet: IndexedPng,
  screenX: number,
  screenY: number,
) {
  const targets: SimulationPixelTarget[] = [];
  frame.pieces.forEach((piece, pieceIndex) => {
    const local = localPixelForScreenPoint(
      piece,
      frame.affines,
      screenX,
      screenY,
    );
    if (!local) return;
    const source = sourcePointForLocalPixel(piece, local.x, local.y);
    if (source.x >= sheet.width || source.y >= sheet.height) return;
    targets.push({
      pieceIndex,
      tile: piece.attr2 & 0x3ff,
      sourceX: source.x,
      sourceY: source.y,
      paletteIndex: sheet.pixels[source.y * sheet.width + source.x],
    });
  });
  return targets;
}

function pieceImage(
  sheet: IndexedPng,
  palette: [number, number, number][],
  piece: SimulationPiece,
) {
  const [width, height] = objectSize(piece);
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d")!;
  const output = context.createImageData(width, height);
  const firstTile = piece.attr2 & 0x3ff;

  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const tile = firstTile + Math.floor(x / 8) + Math.floor(y / 8) * 32;
      const sourceX = (tile % 32) * 8 + (x % 8);
      const sourceY = Math.floor(tile / 32) * 8 + (y % 8);
      const paletteIndex =
        sourceX < sheet.width && sourceY < sheet.height
          ? sheet.pixels[sourceY * sheet.width + sourceX]
          : 0;
      const color = palette[paletteIndex] ?? [255, 0, 255];
      const target = (y * width + x) * 4;
      output.data[target] = color[0];
      output.data[target + 1] = color[1];
      output.data[target + 2] = color[2];
      output.data[target + 3] = paletteIndex === 0 ? 0 : 255;
    }
  }
  context.putImageData(output, 0, 0);
  return canvas;
}

function drawPiece(
  context: CanvasRenderingContext2D,
  image: HTMLCanvasElement,
  piece: SimulationPiece,
  affines: SimulationAffine[],
  anchorX: number,
  anchorY: number,
) {
  const affineEnabled = (piece.attr0 & 0x100) !== 0;
  const flipX = !affineEnabled && (piece.attr1 & 0x1000) !== 0;
  const flipY = !affineEnabled && (piece.attr1 & 0x2000) !== 0;
  context.save();
  context.imageSmoothingEnabled = false;

  if (affineEnabled && affines.length) {
    const matrixIndex = (piece.attr1 >>> 9) & 0x1f;
    const matrix = affines[Math.min(matrixIndex, affines.length - 1)] ?? affines[0];
    context.translate(
      anchorX + piece.x + image.width / 2,
      anchorY + piece.y + image.height / 2,
    );
    context.transform(
      matrix.pa / 256,
      matrix.pc / 256,
      matrix.pb / 256,
      matrix.pd / 256,
      0,
      0,
    );
    context.drawImage(image, -image.width / 2, -image.height / 2);
  } else {
    context.translate(
      anchorX + piece.x + (flipX ? image.width : 0),
      anchorY + piece.y + (flipY ? image.height : 0),
    );
    context.scale(flipX ? -1 : 1, flipY ? -1 : 1);
    context.drawImage(image, 0, 0);
  }
  context.restore();
}

function drawSpriteFrameAt(
  context: CanvasRenderingContext2D,
  frame: SimulationFrame,
  sheets: Map<string, IndexedPng>,
  palette: [number, number, number][],
  anchorX: number,
  anchorY: number,
  mirror = false,
) {
  const sheet = sheets.get(frame.sheetName);
  if (!sheet) return false;

  context.save();
  if (mirror) {
    context.translate(anchorX * 2, 0);
    context.scale(-1, 1);
  }
  for (const piece of [...frame.pieces].reverse()) {
    drawPiece(
      context,
      pieceImage(sheet, palette, piece),
      piece,
      frame.affines,
      anchorX,
      anchorY,
    );
  }
  context.restore();
  return true;
}

function drawBattlefield(
  context: CanvasRenderingContext2D,
  backdrop: BattleSimulationOptions["backdrop"],
) {
  if (backdrop === "white") {
    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, 240, 160);
    context.fillStyle = "#e8e8e8";
    context.fillRect(0, 140, 240, 1);
    context.fillStyle = "#f6f6f6";
    context.fillRect(0, 141, 240, 19);
    return;
  }

  const sky = context.createLinearGradient(0, 0, 0, 116);
  sky.addColorStop(0, "#88b7dc");
  sky.addColorStop(1, "#d9e6cf");
  context.fillStyle = sky;
  context.fillRect(0, 0, 240, 116);
  context.fillStyle = "#718962";
  context.fillRect(0, 116, 240, 44);
  context.fillStyle = "rgba(255,255,255,.16)";
  for (let x = -20; x < 260; x += 28) context.fillRect(x, 128, 18, 1);
  context.fillStyle = "rgba(36,57,41,.2)";
  context.fillRect(0, 140, 240, 2);
}

export function drawBattleSimulation(
  canvas: HTMLCanvasElement,
  actorFrame: SimulationFrame,
  actorSheets: Map<string, IndexedPng>,
  actorPalette: [number, number, number][],
  enemyFrame: SimulationFrame | null,
  enemySheets: Map<string, IndexedPng>,
  enemyPalette: [number, number, number][],
  options: BattleSimulationOptions,
) {
  canvas.width = 240;
  canvas.height = 160;
  const context = canvas.getContext("2d");
  if (!context) return;
  context.imageSmoothingEnabled = false;
  drawBattlefield(context, options.backdrop);

  const anchors = FE8_BATTLE_ANCHORS[options.distance];
  const anchorY = 124;
  if (enemyFrame) {
    drawSpriteFrameAt(
      context,
      enemyFrame,
      enemySheets,
      enemyPalette,
      anchors.enemyX,
      anchorY,
      true,
    );
  }
  drawSpriteFrameAt(
    context,
    actorFrame,
    actorSheets,
    actorPalette,
    anchors.actorX,
    anchorY,
  );

  if (options.annotations) {
    context.fillStyle = "rgba(17, 28, 43, .76)";
    context.fillRect(5, 5, 110, 13);
    context.fillStyle = "#ffffff";
    context.font = "7px ui-monospace, monospace";
    context.fillText(
      `${options.distance === "close" ? "CLOSE" : "RANGED"} · ${String(actorFrame.oamFrame)}`,
      9,
      14,
    );
  }
}

export function drawSimulationFrame(
  canvas: HTMLCanvasElement,
  frame: SimulationFrame,
  sheets: Map<string, IndexedPng>,
  palette: [number, number, number][],
  annotations = false,
) {
  canvas.width = 240;
  canvas.height = 160;
  const context = canvas.getContext("2d");
  if (!context) return;

  const sky = context.createLinearGradient(0, 0, 0, 116);
  sky.addColorStop(0, "#88b7dc");
  sky.addColorStop(1, "#d9e6cf");
  context.fillStyle = sky;
  context.fillRect(0, 0, 240, 116);
  context.fillStyle = "#718962";
  context.fillRect(0, 116, 240, 44);
  context.fillStyle = "rgba(255,255,255,.16)";
  for (let x = -20; x < 260; x += 28) context.fillRect(x, 128, 18, 1);
  context.fillStyle = "rgba(36,57,41,.2)";
  context.fillRect(0, 140, 240, 2);

  const sheet = sheets.get(frame.sheetName);
  if (!sheet) {
    context.fillStyle = "#20344f";
    context.font = "10px ui-monospace";
    context.fillText(`Missing ${frame.sheetName}`, 12, 20);
    return;
  }

  const anchorX = 174;
  const anchorY = 124;
  for (const piece of [...frame.pieces].reverse()) {
    drawPiece(
      context,
      pieceImage(sheet, palette, piece),
      piece,
      frame.affines,
      anchorX,
      anchorY,
    );
  }

  if (annotations) {
    context.font = "6px ui-monospace, monospace";
    context.textBaseline = "top";
    frame.pieces.forEach((piece, index) => {
      const [width, height] = objectSize(piece);
      const x = anchorX + piece.x;
      const y = anchorY + piece.y;
      const color = ["#ffe27a", "#82e8ff", "#ff9c9c", "#a5f59f"][index % 4];
      context.strokeStyle = color;
      context.lineWidth = 1;
      context.strokeRect(x + 0.5, y + 0.5, width - 1, height - 1);
      const label = `${(piece.attr2 & 0x3ff).toString(16).toUpperCase().padStart(2, "0")}`;
      const labelWidth = context.measureText(label).width + 3;
      context.fillStyle = "rgba(11,22,36,.82)";
      context.fillRect(x, y, labelWidth, 8);
      context.fillStyle = color;
      context.fillText(label, x + 1, y + 1);
    });
  }
}

export function drawSimulationFrameEditor(
  canvas: HTMLCanvasElement,
  frame: SimulationFrame,
  sheets: Map<string, IndexedPng>,
  palette: [number, number, number][],
  annotations = false,
  viewport = DEFAULT_FRAME_EDITOR_VIEWPORT,
) {
  canvas.width = viewport.width;
  canvas.height = viewport.height;
  const context = canvas.getContext("2d");
  if (!context) return;

  for (let y = 0; y < viewport.height; y += 8) {
    for (let x = 0; x < viewport.width; x += 8) {
      context.fillStyle = (x / 8 + y / 8) % 2 ? "#d4d9d6" : "#eef1ef";
      context.fillRect(x, y, 8, 8);
    }
  }

  const sheet = sheets.get(frame.sheetName);
  if (!sheet) return;
  const anchorX = 174 - viewport.x;
  const anchorY = 124 - viewport.y;
  for (const piece of [...frame.pieces].reverse()) {
    drawPiece(
      context,
      pieceImage(sheet, palette, piece),
      piece,
      frame.affines,
      anchorX,
      anchorY,
    );
  }

  if (!annotations) return;
  context.font = "6px ui-monospace, monospace";
  context.textBaseline = "top";
  frame.pieces.forEach((piece, index) => {
    const [width, height] = objectSize(piece);
    const x = anchorX + piece.x;
    const y = anchorY + piece.y;
    const color = ["#7a4b00", "#00677d", "#9a2d2d", "#28742c"][index % 4];
    context.strokeStyle = color;
    context.strokeRect(x + 0.5, y + 0.5, width - 1, height - 1);
    context.fillStyle = color;
    context.fillText(
      (piece.attr2 & 0x3ff).toString(16).toUpperCase().padStart(2, "0"),
      x + 1,
      y + 1,
    );
  });
}
