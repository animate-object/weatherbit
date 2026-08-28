import { useEffect, useRef } from "react";

interface EinkScreenProps {
  imageData: ImageData | null;
  width: number;
  height: number;
  scale: number | "actual";
  sizeMm: { width: number; height: number };
  /** CSS px per physical millimetre on the host display (see calibration.ts). */
  pxPerMm: number;
  /** Snap to an integer device-pixel multiple instead of the exact (usually
   *  fractional) physical scale, so every source pixel lands as a whole
   *  square block with no uneven nearest-neighbour duplication. */
  pixelPerfect: boolean;
  /** Fixed device-pixel multiple to use in pixel-perfect mode, or "auto" to
   *  derive it from the current mm/zoom target (see EinkScreen). */
  pixelPerfectScale: number | "auto";
  loading: boolean;
  error: string | null;
}

export default function EinkScreen({
  imageData,
  width,
  height,
  scale,
  sizeMm,
  pxPerMm,
  pixelPerfect,
  pixelPerfectScale,
  loading,
  error,
}: EinkScreenProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  const actual = scale === "actual";
  const targetCssWidth = actual ? sizeMm.width * pxPerMm : width * scale;
  const targetCssHeight = actual ? sizeMm.height * pxPerMm : height * scale;

  const dpr = window.devicePixelRatio || 1;

  // In pixel-perfect mode, either use a fixed dev multiple (2x/4x) or round
  // the device-pixel scale to the nearest whole number so the canvas backing
  // store is an exact integer multiple of the source bitmap in both
  // dimensions -- every source pixel then blits to a uniform square block,
  // regardless of what that costs mm accuracy.
  const devicePxPerSourcePx = pixelPerfect
    ? pixelPerfectScale === "auto"
      ? Math.max(1, Math.round((targetCssWidth / width) * dpr))
      : pixelPerfectScale
    : null;

  const cssWidth = devicePxPerSourcePx !== null ? (width * devicePxPerSourcePx) / dpr : targetCssWidth;
  const cssHeight = devicePxPerSourcePx !== null ? (height * devicePxPerSourcePx) / dpr : targetCssHeight;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !imageData) return;

    // Back the canvas with the host's real device pixels rather than CSS px, so
    // an "actual size" (usually fractional) downscale resolves at full panel
    // resolution instead of being quantised to CSS pixels first.
    canvas.width = Math.round(cssWidth * dpr);
    canvas.height = Math.round(cssHeight * dpr);

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.imageSmoothingEnabled = false;

    // putImageData ignores transforms and scaling, so stage the panel bitmap on
    // an offscreen canvas and blit it scaled.
    const source = document.createElement("canvas");
    source.width = imageData.width;
    source.height = imageData.height;
    source.getContext("2d")?.putImageData(imageData, 0, 0);

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
  }, [imageData, cssWidth, cssHeight, dpr]);

  return (
    <div className="device">
      <div className="device__led" data-state={error ? "error" : loading ? "busy" : "ok"} />
      <div className="device__bezel">
        <div className="device__screen" style={{ width: cssWidth, height: cssHeight }}>
          <canvas
            ref={canvasRef}
            style={{ width: cssWidth, height: cssHeight }}
            className="device__canvas"
          />
          {!imageData && (
            <div className="device__placeholder">{loading ? "ACQUIRING SIGNAL…" : error ? "NO SIGNAL" : "NO DATA"}</div>
          )}
          <div className="device__glass" />
        </div>
      </div>
      <div className="device__plate">
        <span>E-INK SIM</span>
        <span className="device__plate-sub">
          {width} &times; {height} · MONO
          {devicePxPerSourcePx !== null
            ? ` · ${devicePxPerSourcePx}× px`
            : actual
              ? ` · ${sizeMm.width}×${sizeMm.height}mm`
              : ` · ${scale}×`}
        </span>
      </div>
    </div>
  );
}
