/**
 * Packed monochrome bitmap format:
 *
 * Header (8 bytes):
 *   offset 0    - version (uint8)
 *   offset 1-2  - width   (uint16, little-endian)
 *   offset 3-4  - height  (uint16, little-endian)
 *   offset 5-7  - reserved (3 bytes)
 *
 * Body: 1 bit per pixel, MSB-first, rows padded to a byte boundary.
 * Bit = 1 -> black ink, bit = 0 -> paper (blank).
 */

export const HEADER_SIZE = 8;

export interface BitmapHeader {
  version: number;
  width: number;
  height: number;
  reserved: Uint8Array;
}

export interface DecodedBitmap {
  header: BitmapHeader;
  imageData: ImageData;
}

export function parseHeader(buffer: ArrayBuffer): BitmapHeader {
  if (buffer.byteLength < HEADER_SIZE) {
    throw new Error(
      `Response too short for header: got ${buffer.byteLength} byte(s), need at least ${HEADER_SIZE}`,
    );
  }
  const view = new DataView(buffer);
  const version = view.getUint8(0);
  const width = view.getUint16(1, true);
  const height = view.getUint16(3, true);
  const reserved = new Uint8Array(buffer.slice(5, 8));
  return { version, width, height, reserved };
}

// Near-black ink / warm off-white paper, closer to real e-ink than pure B&W.
const INK: [number, number, number, number] = [26, 24, 22, 255];
const PAPER: [number, number, number, number] = [223, 219, 206, 255];

export function decodeBitmap(buffer: ArrayBuffer): DecodedBitmap {
  const header = parseHeader(buffer);
  const { width, height } = header;

  if (width <= 0 || height <= 0) {
    throw new Error(`Invalid bitmap dimensions: ${width}x${height}`);
  }

  const rowBytes = Math.ceil(width / 8);
  const expectedBytes = HEADER_SIZE + rowBytes * height;
  if (buffer.byteLength < expectedBytes) {
    throw new Error(
      `Bitmap body truncated: expected ${expectedBytes} byte(s) total (${width}x${height}), got ${buffer.byteLength}`,
    );
  }

  const body = new Uint8Array(buffer, HEADER_SIZE);
  const pixels = new Uint8ClampedArray(width * height * 4);

  for (let y = 0; y < height; y++) {
    const rowStart = y * rowBytes;
    for (let x = 0; x < width; x++) {
      const byte = body[rowStart + (x >> 3)];
      const bit = (byte >> (7 - (x & 7))) & 1;
      const [r, g, b, a] = bit ? INK : PAPER;
      const i = (y * width + x) * 4;
      pixels[i] = r;
      pixels[i + 1] = g;
      pixels[i + 2] = b;
      pixels[i + 3] = a;
    }
  }

  return { header, imageData: new ImageData(pixels, width, height) };
}

export function formatReserved(reserved: Uint8Array): string {
  return Array.from(reserved)
    .map((b) => b.toString(16).padStart(2, "0"))
    .join(" ");
}
