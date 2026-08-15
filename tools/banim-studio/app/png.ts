export type IndexedPng = {
  width: number;
  height: number;
  bitDepth: 4 | 8;
  pixels: Uint8Array;
  palette: [number, number, number][];
  transparency: Uint8Array;
};

const PNG_SIGNATURE = new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]);

function readU32(view: DataView, offset: number) {
  return view.getUint32(offset, false);
}

function paeth(a: number, b: number, c: number) {
  const p = a + b - c;
  const pa = Math.abs(p - a);
  const pb = Math.abs(p - b);
  const pc = Math.abs(p - c);
  if (pa <= pb && pa <= pc) return a;
  if (pb <= pc) return b;
  return c;
}

async function inflate(bytes: Uint8Array) {
  const stream = new Blob([bytes as BlobPart])
    .stream()
    .pipeThrough(new DecompressionStream("deflate"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

async function deflate(bytes: Uint8Array) {
  const stream = new Blob([bytes as BlobPart])
    .stream()
    .pipeThrough(new CompressionStream("deflate"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

export async function decodeIndexedPng(buffer: ArrayBuffer): Promise<IndexedPng> {
  const bytes = new Uint8Array(buffer);
  const view = new DataView(buffer);
  if (!PNG_SIGNATURE.every((value, index) => bytes[index] === value)) {
    throw new Error("This file is not a PNG.");
  }

  let offset = 8;
  let width = 0;
  let height = 0;
  let bitDepth: 4 | 8 = 4;
  let colorType = -1;
  let palette: [number, number, number][] = [];
  let transparency = new Uint8Array();
  const idat: Uint8Array[] = [];

  while (offset < bytes.length) {
    const length = readU32(view, offset);
    const type = new TextDecoder().decode(bytes.slice(offset + 4, offset + 8));
    const data = bytes.slice(offset + 8, offset + 8 + length);
    offset += length + 12;

    if (type === "IHDR") {
      const header = new DataView(data.buffer, data.byteOffset, data.byteLength);
      width = header.getUint32(0, false);
      height = header.getUint32(4, false);
      bitDepth = header.getUint8(8) as 4 | 8;
      colorType = header.getUint8(9);
    } else if (type === "PLTE") {
      palette = [];
      for (let index = 0; index < data.length; index += 3) {
        palette.push([data[index], data[index + 1], data[index + 2]]);
      }
    } else if (type === "tRNS") {
      transparency = data;
    } else if (type === "IDAT") {
      idat.push(data);
    } else if (type === "IEND") {
      break;
    }
  }

  if (colorType !== 3 || (bitDepth !== 4 && bitDepth !== 8)) {
    throw new Error("FE8 Studio supports indexed 4-bit and 8-bit PNG sheets.");
  }

  const compressedLength = idat.reduce((total, part) => total + part.length, 0);
  const compressed = new Uint8Array(compressedLength);
  let cursor = 0;
  for (const part of idat) {
    compressed.set(part, cursor);
    cursor += part.length;
  }

  const raw = await inflate(compressed);
  const rowBytes = Math.ceil((width * bitDepth) / 8);
  const scanlines = new Uint8Array(rowBytes * height);
  let rawOffset = 0;

  for (let y = 0; y < height; y += 1) {
    const filter = raw[rawOffset];
    rawOffset += 1;
    const rowOffset = y * rowBytes;
    const previousOffset = rowOffset - rowBytes;

    for (let x = 0; x < rowBytes; x += 1) {
      const encoded = raw[rawOffset + x];
      const left = x > 0 ? scanlines[rowOffset + x - 1] : 0;
      const up = y > 0 ? scanlines[previousOffset + x] : 0;
      const upLeft = y > 0 && x > 0 ? scanlines[previousOffset + x - 1] : 0;
      let value = encoded;

      if (filter === 1) value = (encoded + left) & 0xff;
      else if (filter === 2) value = (encoded + up) & 0xff;
      else if (filter === 3) value = (encoded + Math.floor((left + up) / 2)) & 0xff;
      else if (filter === 4) value = (encoded + paeth(left, up, upLeft)) & 0xff;
      else if (filter !== 0) throw new Error(`Unsupported PNG filter ${filter}.`);

      scanlines[rowOffset + x] = value;
    }
    rawOffset += rowBytes;
  }

  const pixels = new Uint8Array(width * height);
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const source = scanlines[y * rowBytes + (bitDepth === 4 ? x >> 1 : x)];
      pixels[y * width + x] =
        bitDepth === 4 ? (x & 1 ? source & 0x0f : source >> 4) : source;
    }
  }

  return { width, height, bitDepth, pixels, palette, transparency };
}

let crcTable: Uint32Array | null = null;

function crc32(bytes: Uint8Array) {
  if (!crcTable) {
    crcTable = new Uint32Array(256);
    for (let n = 0; n < 256; n += 1) {
      let c = n;
      for (let k = 0; k < 8; k += 1) {
        c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      }
      crcTable[n] = c >>> 0;
    }
  }

  let crc = 0xffffffff;
  for (const byte of bytes) crc = crcTable[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

function chunk(type: string, data: Uint8Array) {
  const typeBytes = new TextEncoder().encode(type);
  const output = new Uint8Array(data.length + 12);
  const view = new DataView(output.buffer);
  view.setUint32(0, data.length, false);
  output.set(typeBytes, 4);
  output.set(data, 8);
  const crcInput = new Uint8Array(typeBytes.length + data.length);
  crcInput.set(typeBytes);
  crcInput.set(data, typeBytes.length);
  view.setUint32(output.length - 4, crc32(crcInput), false);
  return output;
}

export async function encodeIndexedPng(image: IndexedPng, pixels: Uint8Array) {
  const bitDepth = image.palette.length <= 16 ? 4 : 8;
  const rowBytes = Math.ceil((image.width * bitDepth) / 8);
  const raw = new Uint8Array((rowBytes + 1) * image.height);

  for (let y = 0; y < image.height; y += 1) {
    const rowOffset = y * (rowBytes + 1);
    raw[rowOffset] = 0;
    for (let x = 0; x < image.width; x += 1) {
      const value = pixels[y * image.width + x];
      const target = rowOffset + 1 + (bitDepth === 4 ? x >> 1 : x);
      if (bitDepth === 4) {
        if (x & 1) raw[target] |= value & 0x0f;
        else raw[target] = (value & 0x0f) << 4;
      } else {
        raw[target] = value;
      }
    }
  }

  const header = new Uint8Array(13);
  const headerView = new DataView(header.buffer);
  headerView.setUint32(0, image.width, false);
  headerView.setUint32(4, image.height, false);
  header[8] = bitDepth;
  header[9] = 3;
  header[10] = 0;
  header[11] = 0;
  header[12] = 0;

  const palette = new Uint8Array(image.palette.length * 3);
  image.palette.forEach((color, index) => palette.set(color, index * 3));

  const parts = [
    PNG_SIGNATURE,
    chunk("IHDR", header),
    chunk("PLTE", palette),
    ...(image.transparency.length ? [chunk("tRNS", image.transparency)] : []),
    chunk("IDAT", await deflate(raw)),
    chunk("IEND", new Uint8Array()),
  ];
  return new Blob(parts as BlobPart[], { type: "image/png" });
}

export function decodeGbaPalette(bytes: Uint8Array, bank = 0) {
  const colors: [number, number, number][] = [];
  const offset = bank * 32;
  for (let index = 0; index < 16; index += 1) {
    const value = bytes[offset + index * 2] | (bytes[offset + index * 2 + 1] << 8);
    colors.push([
      (value & 0x1f) * 8,
      ((value >> 5) & 0x1f) * 8,
      ((value >> 10) & 0x1f) * 8,
    ]);
  }
  return colors;
}

export function writeGbaColor(
  bytes: Uint8Array,
  bank: number,
  index: number,
  color: [number, number, number],
) {
  const value =
    Math.floor(color[0] / 8) |
    (Math.floor(color[1] / 8) << 5) |
    (Math.floor(color[2] / 8) << 10);
  const offset = bank * 32 + index * 2;
  bytes[offset] = value & 0xff;
  bytes[offset + 1] = value >> 8;
}

export function rgbToHex([red, green, blue]: [number, number, number]) {
  return `#${[red, green, blue]
    .map((value) => value.toString(16).padStart(2, "0"))
    .join("")}`;
}

export function hexToRgb(hex: string): [number, number, number] {
  return [
    Number.parseInt(hex.slice(1, 3), 16),
    Number.parseInt(hex.slice(3, 5), 16),
    Number.parseInt(hex.slice(5, 7), 16),
  ];
}
