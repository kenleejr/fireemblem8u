import type { IndexedPng } from "./png";

export type MapDirection = "left" | "right" | "down" | "up";

const FRAME_SIZE = 32;
const TILE_SIZE = 16;
const SCALE = 6;
const CANVAS_WIDTH = 320;
const CANVAS_HEIGHT = 192;
const FRAME_X = 64;
const FRAME_Y = 0;

const DIRECTION_FRAME_START: Record<MapDirection, number> = {
  left: 0,
  right: 0,
  down: 4,
  up: 8,
};

function rgba(color: [number, number, number], alpha = 1) {
  return `rgba(${color[0]}, ${color[1]}, ${color[2]}, ${alpha})`;
}

export function drawMapSpritePreview(
  canvas: HTMLCanvasElement,
  sheet: IndexedPng,
  direction: MapDirection,
  step: number,
) {
  canvas.width = CANVAS_WIDTH;
  canvas.height = CANVAS_HEIGHT;
  const context = canvas.getContext("2d");
  if (!context) return;

  context.imageSmoothingEnabled = false;
  context.fillStyle = "#91b984";
  context.fillRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);

  const gridX = 16;
  const tilePixels = TILE_SIZE * SCALE;
  for (let row = 0; row < 2; row += 1) {
    for (let column = 0; column < 3; column += 1) {
      context.fillStyle = (row + column) % 2 ? "#8db47f" : "#97bf89";
      context.fillRect(gridX + column * tilePixels, row * tilePixels, tilePixels, tilePixels);
    }
  }
  context.strokeStyle = "rgba(46, 80, 53, .24)";
  context.lineWidth = 2;
  for (let column = 0; column <= 3; column += 1) {
    context.beginPath();
    context.moveTo(gridX + column * tilePixels, 0);
    context.lineTo(gridX + column * tilePixels, CANVAS_HEIGHT);
    context.stroke();
  }
  for (let row = 0; row <= 2; row += 1) {
    context.beginPath();
    context.moveTo(gridX, row * tilePixels);
    context.lineTo(gridX + 3 * tilePixels, row * tilePixels);
    context.stroke();
  }

  // Highlight the single occupied tile. The stored OAM frame is 32x32, but
  // every visible Ashen pixel is deliberately constrained to this 16x16 cell.
  context.fillStyle = "rgba(255, 239, 174, .16)";
  context.fillRect(gridX + tilePixels, tilePixels, tilePixels, tilePixels);
  context.strokeStyle = "rgba(255, 239, 174, .72)";
  context.lineWidth = 3;
  context.strokeRect(gridX + tilePixels + 1.5, tilePixels + 1.5, tilePixels - 3, tilePixels - 3);

  const frame = DIRECTION_FRAME_START[direction] + (step % 4);
  const sourceY = frame * FRAME_SIZE;
  const flip = direction === "right";

  for (let y = 0; y < FRAME_SIZE; y += 1) {
    for (let x = 0; x < FRAME_SIZE; x += 1) {
      const sampleX = flip ? FRAME_SIZE - 1 - x : x;
      const paletteIndex = sheet.pixels[(sourceY + y) * sheet.width + sampleX];
      if (paletteIndex === 0) continue;
      const color = sheet.palette[paletteIndex] ?? [255, 0, 255];
      context.fillStyle = rgba(color);
      context.fillRect(FRAME_X + x * SCALE, FRAME_Y + y * SCALE, SCALE, SCALE);
    }
  }
}
